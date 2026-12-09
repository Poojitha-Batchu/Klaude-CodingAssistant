from klaude_assistant.config import config
from klaude_assistant.observability.logger import get_logger

logger = get_logger(__name__)

def get_llm(
    model: str | None = None,
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
):
  """Return the right LangChain LLM based on config."""
  provider = config["llm"]["provider"]
  model = model or config["llm"]["model"]
  logger.info(f"Using LLM provider: {provider}, model: {model}")

  model_options = {}
  if temperature is not None:
      model_options["temperature"] = temperature
  if max_tokens is not None:
      model_options["max_tokens"] = max_tokens

  if provider == "anthropic":
      from langchain_anthropic import ChatAnthropic
      return ChatAnthropic(model=model, **model_options)
 
  from langchain_google_genai import ChatGoogleGenerativeAI
  return ChatGoogleGenerativeAI(model=model, **model_options)


def get_embedder():
  """Return the right LangChain embedder based on config."""
  provider = config["embeddings"]["provider"]
  model = config["embeddings"]["model"]
  logger.info(f"Using embeddings provider: {provider}, model: {model}")
  if provider == "huggingface":
      from langchain_huggingface import HuggingFaceEmbeddings
      return HuggingFaceEmbeddings(model_name=model)
  from langchain_google_genai import GoogleGenerativeAIEmbeddings
  return GoogleGenerativeAIEmbeddings(model=model)
