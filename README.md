# Klaude Assistant — Agentic AI Code Assistant

Klaude Assistant is a command-line AI assistant for exploring and working with a
codebase. It combines an LLM agent, code search over a persistent vector index,
tools for interacting with the project, session checkpoints, and an optional
multi-step task-planning workflow.

The application is launched from a project directory. That working directory
is used as the codebase to index and as the base for runtime data such as
`.klaude/`.

## What it can do

- Answer questions about indexed source code using semantic code search.
- Keep separate conversation threads and resume them using SQLite-backed
  LangGraph checkpoints.
- Re-index files changed while the application is running.
- Cache semantically similar `/ask` questions in Redis to reduce repeated
  LLM/tool calls.
- Load task-specific instructions from optional skill packages.
- Connect to configured GitHub and filesystem MCP servers.
- Plan a larger software goal, request human approval, execute dependent tasks,
  judge their results, and recover interrupted work.

## Architecture at a glance

```text
CLI (main.py)
  ├─ build LLM, embedder, code index, cache, watcher, MCP tools, and agent
  ├─ /ask
  │    ├─ semantic-cache lookup (if enabled)
  │    └─ agent → search_codebase → retriever → vector store
  ├─ /plan
  │    └─ planner → human approval → task store → task agents → judge
  └─ session commands → thread IDs → SQLite checkpointer

Project files ── parser/chunker ── embeddings ── ChromaDB or Qdrant
     └──────────── filesystem watcher re-indexes supported file changes
```

## Repository layout

| Path | Responsibility |
| --- | --- |
| `klaude_assistant/main.py` | CLI startup, initialization, command loop, shutdown. |
| `klaude_assistant/agent/` | Main agent construction, query handling, and code-search tool. |
| `klaude_assistant/context/indexers/` | Source parsing, vector indexing, index selection, and filesystem watcher. |
| `klaude_assistant/context/retrievers/` | Vector-store retrieval implementations and selection. |
| `klaude_assistant/llm/` | LLM and embedding-provider construction. |
| `klaude_assistant/memory/` | SQLite checkpointer path and current session ID management. |
| `klaude_assistant/cache/` | Redis-backed semantic response cache. |
| `klaude_assistant/skills/` | Skill discovery, prompt catalog, and `load_skill` tool. |
| `klaude_assistant/tasks/` | Planning, approval, task execution, persistence, status, and recovery. |
| `klaude_assistant/tools/` | Local filesystem and terminal tools used by task agents. |
| `klaude_assistant/mcp/` | MCP server configuration and tool loading. |
| `klaude_assistant/config.yaml` | LLM, embedding, memory, cache, vector-store, and task settings. |
| `klaude_assistant/klaude_mcp_servers.json` | GitHub and filesystem MCP server definitions. |
| `view_memory_db.py` | Read-only SQLite checkpoint viewer; writes a text report. |

## Requirements

- Python 3.12 or newer (the project declares `>=3.12,<4.0`).
- Poetry.
- Provider credentials for the configured LLM and embedding services.
- Redis at the configured URL if semantic caching is desired.
- Node.js/npm with `npx` available to launch the configured MCP servers.
- A GitHub token if GitHub MCP operations are needed.

## Installation and configuration

From the project directory:

```powershell
poetry install
```

Create a `.env` file in the project root. Do not commit credentials:

```dotenv
GOOGLE_API_KEY=your-google-generative-ai-key
GITHUB_TOKEN=your-github-token
```

`GITHUB_TOKEN` is needed for the configured GitHub MCP server. The filesystem
MCP server is configured to operate on the process working directory.

Semantic caching is enabled in the supplied configuration and points to
`redis://localhost:6379`. Start Redis to use it. If cache initialization fails,
the app logs a warning and continues without the cache.

## Running

Run the application from the directory you want it to analyze. To analyze this
capstone project, run from the capstone project folder:

```powershell
poetry run klaude_assistant
```

The equivalent Python module entry point is:

```powershell
poetry run python -m klaude_assistant.main
```

The current working directory matters: it determines which files are indexed,
where relative `.klaude/` paths are created, and which directory the
filesystem MCP server can access.

Application logs and terminal output are saved under `logs/` in the current
working directory. Each run creates a file named
`klaude_YYYY-MM-DD_HH-MM-SS-microseconds.log`.

## Interactive commands

| Command | Description |
| --- | --- |
| `/ask <question>` | Ask a question about the indexed codebase. |
| `/reindex` | Incrementally rescan and update the code index. |
| `/show_index` | Display indexed chunks and their source locations. |
| `/new_session` | Start a conversation with a new session/thread ID. |
| `/switch <session_id>` | Select an existing conversation thread. |
| `/session` | Display the current session ID. |
| `/plan <goal>` | Create or resume a multi-task project plan. |
| `/task_status` | Show task progress for the latest approved project. |
| `/exit` or `/quit` | Stop the application. |

## `/ask` request flow

1. The CLI passes the question, current session ID, and optional cache settings
   to the query handler.
2. If semantic caching is available, the question is embedded and compared
   against cached questions for the same repository domain and LLM model.
3. A sufficiently similar cache hit returns its stored answer immediately. In
   that case the agent and its tools, including code search, are skipped.
4. On a cache miss, the LangChain agent is invoked with the session ID as its
   LangGraph `thread_id`.
5. The agent's system prompt asks it to use `search_codebase` before answering.
   The search tool embeds the query and retrieves up to five relevant chunks.
6. The retrieved code and the conversation context are used to produce an
   answer. The fresh question/answer may then be written to Redis with the
   configured TTL.

The semantic cache is an answer cache, not the conversation store. Cache
entries are scoped by a hash of the repository path and by the configured
model to avoid serving results across different repositories or models.

## Code indexing and retrieval

The indexer scans the current working directory for supported source and text
files. It skips common generated/environment directories such as `.git`,
`node_modules`, `dist`, `build`, and Python virtual environments.

- Tree-sitter extracts named functions, classes, and similar blocks from
  supported programming languages.
- Markdown, text, YAML, JSON, and TOML files are divided into overlapping
  line-based chunks (50 lines with a 10-line overlap).
- Files without extractable syntax blocks fall back to line-based chunks.
- Each chunk stores its source path, name/type, line range, and file modification
  time alongside its embedding.
- The Chroma indexer compares file modification times to skip unchanged files,
  re-embeds changed files, and removes chunks for deleted files.

The supplied configuration selects semantic retrieval with ChromaDB. The
indexer's factory also has Qdrant implementations, including a hybrid mode.
Index data is persisted under `.klaude/chromadb/` by default.

A watchdog observer monitors the project during a run. Supported file changes
are debounced and indexed; deletions remove stale chunks. The watcher also
invalidates semantic-cache entries for the repository so later questions do
not reuse answers based on an outdated codebase.

## RAG evaluations

The evaluation runners use the configured LLM judge to score without requiring
reference answers:

```powershell
poetry run python -m klaude_assistant.evals.run_retriever_evals
poetry run python -m klaude_assistant.evals.run_generation_evals
poetry run python -m klaude_assistant.evals.run_rag_pipeline_evals
```

Retriever evaluation scores each returned chunk for relevance and reports mean
scores. Semantic mode evaluates semantic retrieval; hybrid mode separately
evaluates dense semantic and sparse lexical Qdrant retrieval. Generation
evaluation accepts a question and retrieved context chunks, generates an
answer, then scores relevance, groundedness, and completeness. The pipeline
runner performs retrieval, generation, and both evaluations in one run.
Scores are LLM-judge estimates on a 0–10 scale, not objective benchmark
measurements.

## Conversation memory and persistence

- LangGraph's `AsyncSqliteSaver` stores agent checkpoints in
  `.klaude/memory/memory.db` by default.
- The session ID is passed as `thread_id`; each ID identifies a separate
  conversation thread.
- A small `current_session` file stores which session ID to use on the next
  startup. It does not contain the conversation itself.
- The checkpoint tables and serialized format are managed by the
  `langgraph-checkpoint-sqlite` dependency, not by application-defined
  conversation tables.
- `/new_session` creates a new UUID; `/switch` changes the selected thread.

`SummarizationMiddleware` and its token/message thresholds are defined in the
memory module and configuration, but the current agent factory does not attach
that middleware. Therefore, the configured summarization/retention policy is
not currently active.

### Inspecting the memory database

The helper script opens the database read-only, prints its tables/checkpoints,
and attempts to decode serialized values. It writes the report to
`memory_db_dump.txt` in the project directory by default:

```powershell
poetry run python .\view_memory_db.py
```

To select a session or output path:

```powershell
poetry run python .\view_memory_db.py --thread-id YOUR_SESSION_ID
poetry run python .\view_memory_db.py --output .\my_memory_report.txt
```

An empty or not-yet-initialized database will have no checkpoint records to
display.

## Skills

Skills are optional instruction packages loaded from `.klaude/skills/`.
Each skill lives in its own folder and must include a `SKILL.md`, for example:

```text
.klaude/
  skills/
    python_debug/
      SKILL.md
      resources/
        common_errors.md
```

At agent startup, the registry reads the skill frontmatter and adds a compact
catalog (name, description, and optional `when_to_use`) to the system prompt.
When the model decides a skill applies, it calls `load_skill`; the tool returns
the full `SKILL.md` body and lists additional support-file paths. Support files
are not automatically loaded.

## Multi-step task planning

`/plan <goal>` invokes a separate planning/execution workflow:

1. The planner asks the configured LLM for a structured plan of 5–20 tasks,
   including task types, dependencies, output files, and acceptance criteria.
2. The plan is shown for approval. The user can approve it, edit a task
   description, or reject it and provide feedback for replanning.
3. An approved plan and its task states are stored in `.klaude/tasks.db`.
4. The orchestrator executes dependency-ready tasks serially by default. Each
   task gets a fresh agent with tools selected for its task type. Completed
   dependency results are passed as context.
5. An LLM judge checks the agent's output against the task's acceptance
   criteria. A rejected result is treated as a task failure and uses the
   task-store retry policy.
6. If execution was interrupted, the workflow can recover tasks left
   `in_progress` and retry them when retries remain.
7. After execution, the project is re-indexed so generated files can be found
   through `/ask`.

If an approved project already exists, `/plan` resumes that latest approved
project rather than creating a new one. Use `/task_status` to inspect its state.

## Configuration reference

The supplied `klaude_assistant/config.yaml` currently selects:

| Setting | Default | Purpose |
| --- | --- | --- |
| `llm.provider` | `gemini` | LLM provider selection. The factory has an explicit Anthropic branch and otherwise uses Google Generative AI. |
| `llm.model` | `gemini-3.5-flash-lite` | Main agent and planner model. |
| `llm.judge_model` | `gemini-3-flash-preview` | Model used by the task-result judge. |
| `embeddings.provider` | `gemini` | Embedding provider; the factory also supports Hugging Face embeddings. |
| `embeddings.model` | `gemini-embedding-001` | Embedding model. |
| `semantic_cache.enabled` | `true` | Enables the Redis response cache when initialization succeeds. |
| `semantic_cache.threshold` | `0.85` | Minimum similarity for a cache hit. |
| `semantic_cache.ttl` | `86400` seconds | Cache-entry lifetime. |
| `tasks.db_path` | `.klaude/tasks.db` | SQLite database for task plans and states. |
| `memory.db_path` | `.klaude/memory/memory.db` | SQLite LangGraph checkpoint database. |
| `chromadb.persist_dir` | `.klaude/chromadb/` | Persistent ChromaDB directory. |
| `rag.mode` | `semantic` | Retrieval mode selected by the indexer/retriever factories. |
| `vector_store.provider` | `chroma` | Vector-store implementation. |

## MCP integrations

`klaude_assistant/klaude_mcp_servers.json` configures:

- **GitHub MCP server** — started with `npx`; uses `GITHUB_TOKEN` from the
  environment.
- **Filesystem MCP server** — started with `npx` and scoped to the current
  working directory.

The MCP client loads tools from configured servers and adds them to the main
agent. MCP tools may be unavailable if Node.js/npm, credentials, or server
startup requirements are not met.

## Current implementation notes

- The skill registry loads no skills if `.klaude/skills/` is missing or has
  no valid skill folders.
- Semantic-cache startup failures are logged and cause the app to continue
  without caching.
- Cache hits skip the agent, so they do not perform code search or update that
  thread through an agent invocation.
- The configured memory summarization thresholds currently have no effect
  until the middleware is passed to the agent during construction.
