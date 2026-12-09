from collections.abc import Mapping, Sequence
from typing import Any, TypeVar

from langchain.agents import create_agent
from pydantic import BaseModel

from klaude_assistant.config import config
from klaude_assistant.llm.factory import get_llm

ModelT = TypeVar("ModelT", bound=BaseModel)


def build_judge(system_prompt: str, response_format: type[ModelT]) -> Any:
    judge_model = config.get("llm", {}).get("judge_model")
    return create_agent(
        get_llm(model=judge_model, temperature=0),
        tools=[],
        system_prompt=system_prompt,
        response_format=response_format,
    )


def invoke_judge(
    judge: Any,
    user_prompt: str,
    response_format: type[ModelT],
) -> ModelT:
    result = judge.invoke({"messages": [{"role": "user", "content": user_prompt}]})
    verdict = result.get("structured_response")
    if not isinstance(verdict, response_format):
        raise TypeError(
            f"Judge returned {type(verdict).__name__}, "
            f"expected {response_format.__name__}"
        )
    return verdict


def format_context(context: str | Mapping[str, Any], index: int) -> str:
    if isinstance(context, str):
        content = context.strip()
        metadata: list[str] = []
    elif isinstance(context, Mapping):
        raw_content = context.get("content")
        if not isinstance(raw_content, str):
            raise TypeError(f"Context {index} must contain string content")
        content = raw_content.strip()
        metadata = [
            f"{key}: {context[key]}"
            for key in ("source", "name", "type", "start_line", "end_line")
            if context.get(key) is not None
        ]
    else:
        raise TypeError(f"Context {index} must be a string or mapping")

    if not content:
        raise ValueError(f"Context {index} is empty")

    details = "\n".join(metadata)
    if details:
        details += "\n"
    return f"[Context {index}]\n{details}Content:\n{content}"


def format_contexts(contexts: Sequence[str | Mapping[str, Any]]) -> str:
    if not contexts:
        return "(No context was retrieved.)"
    return "\n\n---\n\n".join(
        format_context(context, index)
        for index, context in enumerate(contexts, start=1)
    )


def mean_score(scores: Sequence[int | float]) -> float:
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 2)
