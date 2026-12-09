from typing import Any

from klaude_assistant.evals._eval_utils import mean_score
from klaude_assistant.evals.generation_evals import (
    evaluate_generation,
    generate_answer,
)
from klaude_assistant.evals.retriever_evals import evaluate_retrieval


def evaluate_rag_pipeline(query: str, k: int = 5) -> dict[str, Any]:
    """Run configured retrieval, generate from its contexts, and score both."""
    retrieval = evaluate_retrieval(query, k)
    contexts = []
    seen_contexts = set()
    for evaluation in retrieval["retrievers"].values():
        for item in evaluation["items"]:
            context = item["context"]
            identity = (
                context.get("source"),
                context.get("start_line"),
                context.get("end_line"),
                context.get("content"),
            )
            if identity not in seen_contexts:
                seen_contexts.add(identity)
                contexts.append(context)

    answer = generate_answer(query, contexts)
    generation = evaluate_generation(query, contexts, answer)
    return {
        "rag_mode": retrieval["rag_mode"],
        "retrieval": retrieval,
        "answer": answer,
        "generation": generation,
        "mean_score": mean_score(
            [retrieval["mean_score"], generation["mean_score"]]
        ),
    }