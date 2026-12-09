from klaude_assistant.evals.retriever_evals import evaluate_retrieval
from dotenv import load_dotenv
load_dotenv()


def main() -> None:
    query = input("Enter a codebase question: ").strip()
    if not query:
        raise ValueError("Question must not be empty")
    k_text = input("Number of chunks to retrieve [5]: ").strip()
    k = int(k_text) if k_text else 5
    if k <= 0:
        raise ValueError("k must be a positive integer")

    result = evaluate_retrieval(query, k)
    print(f"\nRAG mode: {result['rag_mode']}")
    for retriever_type, evaluation in result["retrievers"].items():
        print(f"\n{retriever_type.title()} retrieval:")
        for item in evaluation["items"]:
            context = item["context"]
            source = context.get("source", "unknown source")
            start_line = context.get("start_line", "?")
            end_line = context.get("end_line", "?")
            print(
                f"\n[{item['rank']}] score={item['score']}/10 "
                f"source={source}:{start_line}-{end_line}"
            )
            print(f"Reason: {item['reason']}")
            print(context.get("content", ""))
        print(f"{retriever_type.title()} mean score: {evaluation['mean_score']}/10")
    print(f"\nOverall retrieval mean score: {result['mean_score']}/10")


if __name__ == "__main__":
    main()