from klaude_assistant.evals.rag_pipeline_evals import evaluate_rag_pipeline
from dotenv import load_dotenv
load_dotenv()


def main() -> None:
    query = input("Enter a codebase question: ").strip()
    if not query:
        raise ValueError("Question must not be empty")
    k_text = input("Number of chunks to retrieve per retriever [5]: ").strip()
    k = int(k_text) if k_text else 5
    if k <= 0:
        raise ValueError("k must be a positive integer")

    result = evaluate_rag_pipeline(query, k)
    print(f"\nRAG mode: {result['rag_mode']}")
    print("\nRetrieval evaluation:")
    for retriever_type, evaluation in result["retrieval"]["retrievers"].items():
        print(f"\n{retriever_type.title()} retrieval:")
        for item in evaluation["items"]:
            context = item["context"]
            print(
                f"  [{item['rank']}] score={item['score']}/10 "
                f"source={context.get('source', 'unknown source')}"
            )
            print(f"      Reason: {item['reason']}")
        print(f"  Mean score: {evaluation['mean_score']}/10")
    print(f"\nGenerated answer:\n{result['answer']}")
    print("\nGeneration scores:")
    for name, score in result["generation"]["scores"].items():
        print(f"  {name}: {score}/10")
    print(f"  Mean score: {result['generation']['mean_score']}/10")
    print(f"\nOverall RAG pipeline mean score: {result['mean_score']}/10")


if __name__ == "__main__":
    main()