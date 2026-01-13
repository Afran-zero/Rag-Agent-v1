# Agentic RAG with Chainlit, LangGraph & Supabase

A production-ready Retrieval-Augmented Generation (RAG) chatbot built with **Chainlit**, **LangGraph**, **Supabase (pgvector)**, and **Google Gemini**.

## Features

- **Multi-PDF Upload** – Upload multiple PDFs in one session; retrieve and query them together
- **Vector Search** – Semantic similarity search using Hugging Face embeddings (nomic-embed-text-v1.5)
- **Agentic Workflow** – LangGraph-powered agent for retrieval → generation pipeline
- **Session Management** – Each session isolates documents via `session_id` in metadata
- **Regenerate & Upload** – Re-query without re-uploading; add more PDFs mid-conversation
- **LangSmith Integration** – Optional observability and tracing
- **Secure Authentication** – Chainlit password auth (username/password)

---

## Prerequisites

- **Python 3.12+** (venv recommended)
- **Supabase Project** with pgvector extension enabled
- **Google API Key** for Gemini 2.5 Flash
- **Hugging Face Account** (free; for model caching)
- **Git** (optional; for cloning)

---

## Setup

### 1. Clone & Install

```bash
git clone <your-repo-url>
cd Rag
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env-example` to `.env` and fill in all required keys:

```bash
cp .env-example .env
```

Edit `.env`:

```dotenv
# === Required - Core Services ===
GOOGLE_API_KEY=AIzaSyACmiWUIN0IN0NLoQeF7AMv9yuicc5hjeA
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_DB_URL=postgresql://postgres:password@db.your-project.supabase.co:5432/postgres

# === Embeddings ===
HF_EMBED_MODEL=nomic-ai/nomic-embed-text-v1.5

# === LangSmith (optional; for tracing) ===
LANGSMITH_API_KEY=lsv2_pt_...
LANGCHAIN_TRACING_V2=true
LANGCHAIN_PROJECT=agentic-rag-project-2026

# === Application Tuning ===
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
RETRIEVAL_K=5
DEFAULT_EMBEDDING_DIMENSION=768

# === Server ===
ENVIRONMENT=development
HOST=0.0.0.0
PORT=8000
RELOAD=true

# === Chainlit Auth (optional overrides) ===
CHAINLIT_USERNAME=admin
CHAINLIT_PASSWORD=password123
CHAINLIT_AUTH_SECRET=your-secret-here

# === Supabase ===
SUPABASE_DOCUMENTS_TABLE=documents
```

### 3. Setup Supabase

**Create the schema** in Supabase SQL Editor:

```sql
-- Enable pgvector
create extension if not exists vector;

-- Create documents table
create table documents (
  id text primary key,
  content text not null,
  embedding vector(768),
  metadata jsonb,
  created_at timestamp with time zone default now()
);

-- Create vector index
create index on documents using ivfflat (embedding vector_cosine_ops) with (lists = 100);

-- Create match_documents function
create or replace function match_documents (
  query_embedding vector(768),
  match_threshold float default 0.0,
  match_count int default 10,
  filter jsonb default '{}'::jsonb
)
returns table (
  id text,
  content text,
  metadata jsonb,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    documents.id,
    documents.content,
    documents.metadata,
    1 - (documents.embedding <=> query_embedding) as similarity
  from documents
  where 
    (1 - (documents.embedding <=> query_embedding) > match_threshold)
    and (
      filter = '{}'::jsonb 
      or documents.metadata @> filter
    )
  order by documents.embedding <=> query_embedding
  limit match_count;
end;
$$;
```

---

## Run

### Test Embedding

```bash
python test_hf_embed.py
```

Expected output:
```
Testing HuggingFaceEmbeddings model=nomic-ai/nomic-embed-text-v1.5
✅ Embed call succeeded. Vector dim: 768
```

### Test LLM

```bash
python test_llm.py
```

Expected output:
```
Testing Gemini model: gemini-2.5-flash
✅ Gemini call succeeded!
Response: pong
```

### Start Chainlit App

```bash
chainlit run app.py
```

Open http://localhost:8000 in your browser.

---

## Usage

### 1. Login
- **Username:** `admin` (or `CHAINLIT_USERNAME` from `.env`)
- **Password:** `password123` (or `CHAINLIT_PASSWORD` from `.env`)

### 2. Upload PDFs
- Click **"Browse Files"** or drag & drop PDFs.
- App extracts text, chunks it, embeds it, and stores in Supabase.
- Message shows: "✅ Files embedded! X chunks added."

### 3. Query
- Type a question in the chat box.
- Agent retrieves relevant chunks and uses Gemini to generate an answer.

### 4. Upload More PDFs
- Click the **📎 Upload** button on any response, or type `/upload`.
- New PDFs are added to the same session without re-uploading old ones.

### 5. Regenerate Response
- Click the **🔄 Regenerate** button on any response, or type `/regenerate` / `/redo`.
- Re-queries the last prompt with fresh retrieval.

---

## Project Structure

```
Rag/
├── app.py                 # Chainlit app (login, file upload, chat)
├── agent_graph.py         # LangGraph workflow (retrieve → generate)
├── database.py            # Supabase + vectorstore setup
├── ingestion.py           # PDF processing & chunking
├── test_hf_embed.py       # Test embedding model
├── test_llm.py            # Test Gemini LLM
├── requirements.txt       # Dependencies
├── .env                   # Config (secrets; don't commit)
├── .env-example           # Example config
├── .gitignore             # Git ignore rules
├── schema.sql             # Supabase schema
└── README.md              # This file
```

---

## Troubleshooting

### "API key not valid"
- Regenerate key at https://aistudio.google.com/app/apikey
- Update `GOOGLE_API_KEY` in `.env`

### "Could not find function match_documents"
- Re-run schema.sql in Supabase SQL Editor
- Or drop & recreate the function

### "SyncRPCFilterRequestBuilder has no attribute params"
- Ensure `supabase==1.0.3` and `postgrest==0.10.6` are installed
- Run `pip install -U -r requirements.txt`

### Model not found / Quota exceeded
- Check https://ai.dev/rate-limit for quota usage
- Wait ~42 seconds or upgrade plan
- Switch model in `agent_graph.py`: `gemini-2.5-flash` → `gemini-1.5-pro` (requires paid plan)

### Symlink warning on Windows
- Harmless; Hugging Face cache still works (just slower)
- No action needed

### Hot-reload resets session
- Run without `-w` flag: `chainlit run app.py` (no watch mode)
- Avoids reloads during model downloads/caching

---

## Configuration

| Env Var | Default | Notes |
|---------|---------|-------|
| `GOOGLE_API_KEY` | _(required)_ | Gemini API key from aistudio.google.com |
| `SUPABASE_URL` | _(required)_ | Supabase project URL |
| `SUPABASE_KEY` | _(required)_ | Supabase anon key |
| `HF_EMBED_MODEL` | `nomic-ai/nomic-embed-text-v1.5` | Hugging Face model ID |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `RETRIEVAL_K` | `5` | Top-K docs to retrieve |
| `ENVIRONMENT` | `development` | `development` \| `staging` \| `production` |

---

## Security Notes

- **Never commit `.env`** with real keys; use `.env-example` as template
- Rotate `GOOGLE_API_KEY` regularly
- Use strong `CHAINLIT_PASSWORD`
- Set `CHAINLIT_AUTH_SECRET` to a random 32+ char string
- In production, use environment variables instead of `.env` files

---

## Performance Tips

- **Chunk size:** Larger chunks = faster retrieval but less precise context
- **Overlap:** Higher overlap = slower ingestion but better context continuity
- **K:** More docs = slower but more comprehensive answers
- **Model:** `gemini-2.5-flash` is fast & cheap; use for prototyping

---

## License

MIT (or your choice)

---

## Support

For issues, check:
1. `.env` values are set correctly
2. Supabase schema matches `schema.sql`
3. API keys are not expired
4. `requirements.txt` matches your Python version
