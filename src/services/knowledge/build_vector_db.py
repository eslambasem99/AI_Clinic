from pathlib import Path
from dotenv import load_dotenv
import os

from langchain_community.document_loaders import TextLoader
from langchain_community.document_loaders import TextLoader

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
MD_FILE = BASE_DIR / "data" / "dr-elsenity-knowledge-base.md"   
FAISS_PATH = BASE_DIR / "faiss_index"
loader = TextLoader(str(MD_FILE), encoding="utf-8")

def build_vector_store():
    print(f"Loading Markdown file: {MD_FILE}")

    loader = TextLoader(str(MD_FILE), encoding="utf-8")
    documents = loader.load()
    print(f"Loaded {len(documents)} document")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
        separators=[
            "\n---\n",   
            "\n## ",
            "\n\n",
            "\n",
            " ", ""
        ]
    )

    chunks = splitter.split_documents(documents)
    print(f"Created {len(chunks)} chunks")

    embeddings = GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")

    vector_store = FAISS.from_documents(chunks, embeddings)
    vector_store.save_local(str(FAISS_PATH))
    print(f"FAISS saved at: {FAISS_PATH}")


if __name__ == "__main__":
    build_vector_store()