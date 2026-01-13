import os
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import SupabaseVectorStore
from supabase import create_client

load_dotenv()

supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_KEY")
if not supabase_url or not supabase_key:
    raise ValueError("SUPABASE_URL and SUPABASE_KEY must be set in the environment.")

supabase = create_client(supabase_url, supabase_key)

# Hugging Face text embeddings (default to Nomic text model)
hf_model = os.getenv("HF_EMBED_MODEL", "nomic-ai/nomic-embed-text-v1.5")
# nomic-ai models require trust_remote_code
embeddings = HuggingFaceEmbeddings(
    model_name=hf_model,
    model_kwargs={"trust_remote_code": True},
)

def get_vectorstore() -> SupabaseVectorStore:
    return SupabaseVectorStore(
        client=supabase,
        embedding=embeddings,
        table_name="documents",
        query_name="match_documents",
    )
