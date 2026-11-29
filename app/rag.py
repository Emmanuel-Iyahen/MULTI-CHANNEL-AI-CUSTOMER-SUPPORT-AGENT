import os
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from pathlib import Path
from app import config 

from dotenv import load_dotenv

# Find the .env file in the project root
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables, replacing existing values
load_dotenv(BASE_DIR / ".env", override=True)


def get_vector_store():
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small", api_key=os.getenv("OPENAI_API_KEY"))

    vector_store = Chroma(
        collection_name=os.getenv("CHROMA_COLLECTION", "techsolutions_knowledge"),

        embedding_function=embeddings, persist_directory=os.getenv("CHROMA_DB_PATH", "./chroma_db")
    )

    return vector_store


def retrieve_business_knowledge(question: str) -> str:
    vector_store = get_vector_store()
    documents = vector_store.similarity_search(question, k=3)

    if not documents:
        return "No relevant business information found."

    context = "\n\n---\n\n".join([document.page_content for document in documents])

    return context