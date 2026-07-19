from src.services.knowledge.rag import get_knowledge_base


def search_knowledge_base(query: str) -> str:
    """Search the clinic knowledge base for relevant information."""
    return get_knowledge_base().search(query=query, k=4)


