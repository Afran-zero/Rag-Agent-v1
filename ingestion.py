import os
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from database import get_vectorstore


def process_pdfs(file_path: str, session_id: str) -> int:
    loader = PyPDFLoader(file_path)
    docs = loader.load()

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=int(os.getenv("CHUNK_SIZE", 1000)),
        chunk_overlap=int(os.getenv("CHUNK_OVERLAP", 200)),
    )
    splits = text_splitter.split_documents(docs)

    for split in splits:
        split.metadata["session_id"] = session_id

    vectorstore = get_vectorstore()
    vectorstore.add_documents(splits)
    return len(splits)
