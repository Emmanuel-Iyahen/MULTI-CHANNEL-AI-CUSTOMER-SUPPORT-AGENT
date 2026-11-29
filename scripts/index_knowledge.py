from pathlib import Path
from pydoc import doc
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag import get_vector_store


def main():
    text = Path("data/business.txt").read_text(encoding="utf-8")
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    documents = splitter.create_documents([text])

    vector_store = get_vector_store()
    existing = vector_store.get()

    if existing["ids"]:
        vector_store.delete(ids=existing["ids"])

    vector_store.add_documents(documents)

    print(f"Indexed {len(documents)} Knowledge chunks")



if __name__ == "__main__":
    main()



