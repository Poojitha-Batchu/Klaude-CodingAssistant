from klaude_assistant.evals.generation_evals import (
    evaluate_generation,
    generate_answer,
)


def _read_context(index: int, total: int) -> str:
    print(
        f"\nPaste context {index} of {total}. "
        "Enter END on a line by itself when finished:"
    )
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    context = "\n".join(lines).strip()
    if not context:
        raise ValueError(f"Context {index} must not be empty")
    return context


def main() -> None:
    question = input("Enter the question: ").strip()
    if not question:
        raise ValueError("Question must not be empty")
    k_text = input("Number of context chunks to enter [1]: ").strip()
    k = int(k_text) if k_text else 1
    if k <= 0:
        raise ValueError("The number of context chunks must be positive")

    contexts = [_read_context(index, k) for index in range(1, k + 1)]
    answer = generate_answer(question, contexts)
    evaluation = evaluate_generation(question, contexts, answer)

    print("\nGenerated answer:\n")
    print(answer)
    print("\nGeneration evaluation:")
    for name, score in evaluation["scores"].items():
        print(f"  {name}: {score}/10")
    print(f"  Mean score: {evaluation['mean_score']}/10")
    print(f"  Reason: {evaluation['reason']}")


if __name__ == "__main__":
    main()