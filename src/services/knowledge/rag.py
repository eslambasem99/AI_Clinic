from pathlib import Path
from langchain_community.vectorstores import FAISS
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os
from dotenv import load_dotenv
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

FAISS_PATH = BASE_DIR / "faiss_index"


class KnowledgeBase:

    def __init__(self):

        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001"
        )

        self.vector_store = FAISS.load_local(
            str(FAISS_PATH),
            embeddings,
            allow_dangerous_deserialization=True
        )


    def search(self, query: str, k: int = 4):

        docs = self.vector_store.similarity_search(
            query,
            k=k
        )

        if not docs:
            return "No information found."


        results = []

        for doc in docs:
            results.append(doc.page_content)


        return "\n\n".join(results)



# singleton
def get_knowledge_base():
    return KnowledgeBase()