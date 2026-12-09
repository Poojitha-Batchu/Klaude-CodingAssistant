from typing import Any

from pydantic import BaseModel, Field

from klaude_assistant.config import config
from klaude_assistant.context.retrievers.factory import get_retriever
from klaude_assistant.evals._eval_utils import (
    build_judge,
    format_context,
    invoke_judge,
    mean_score,
)


class _ContextVerdict(BaseModel):
    score: int = Field(ge=0, le=10)
    reason: str


_RETRIEVER_JUDGE_PROMPT = """\
You evaluate one context chunk retrieved for a codebase question.
Score its relevance to the question from 0 to 10:
0 means unrelated; 10 means directly useful evidence for answering the question.
Judge the chunk itself, not the quality of a generated answer. Use the source
metadata as context, but do not assume a chunk is relevant merely because its
file name looks related. Give a brief reason."""


def retrieve_contexts(query: str, k: int = 5) -> dict[str, list[dict]]:
    """Retrieve contexts according to rag.mode.

    Semantic mode evaluates the configured semantic retriever. Hybrid mode
    independently evaluates dense semantic and sparse lexical Qdrant results.
    """
    if not query.strip():
        raise ValueError("Query must not be empty")
    if k <= 0:
        raise ValueError("k must be a positive integer")

    mode = config.get("rag", {}).get("mode", "semantic")
    if mode == "semantic":
        return {"semantic": get_retriever()(query, k=k)}
    if mode == "hybrid":
        provider = config.get("vector_store", {}).get("provider")
        if provider != "qdrant":
            raise ValueError(
                "Hybrid retrieval evaluation requires vector_store.provider "
                "to be 'qdrant' so dense and sparse searches are available."
            )
        from klaude_assistant.context.retrievers.hybrid_qdrant import retrieve

        return {
            "semantic": retrieve(query, k=k, mode="dense"),
            "lexical": retrieve(query, k=k, mode="sparse"),
        }
    raise ValueError(f"Unsupported rag.mode: {mode}")


def evaluate_contexts(
    query: str,
    contexts: list[dict],
    retriever_type: str,
) -> dict[str, Any]:
    """Score each retrieved context for relevance and return its mean score."""
    if not query.strip():
        raise ValueError("Query must not be empty")

    judge = build_judge(_RETRIEVER_JUDGE_PROMPT, _ContextVerdict)
    items = []
    for rank, context in enumerate(contexts, start=1):
        formatted_context = format_context(context, rank)
        verdict = invoke_judge(
            judge,
            f"Question:\n{query.strip()}\n\nRetrieved context:\n{formatted_context}",
            _ContextVerdict,
        )
        items.append(
            {
                "rank": rank,
                "score": verdict.score,
                "reason": verdict.reason,
                "context": context,
            }
        )

    return {
        "retriever_type": retriever_type,
        "items": items,
        "mean_score": mean_score([item["score"] for item in items]),
    }


def evaluate_retrieval(query: str, k: int = 5) -> dict[str, Any]:
    """Retrieve and score contexts for the semantic or hybrid RAG mode."""
    retrieved = retrieve_contexts(query, k)
    evaluations = {
        retriever_type: evaluate_contexts(query, contexts, retriever_type)
        for retriever_type, contexts in retrieved.items()
    }
    scores = [
        item["score"]
        for evaluation in evaluations.values()
        for item in evaluation["items"]
    ]
    return {
        "rag_mode": config.get("rag", {}).get("mode", "semantic"),
        "retrievers": evaluations,
        "mean_score": mean_score(scores),
    }