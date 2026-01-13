-- Enable the pgvector extension to work with embeddings
create extension if not exists vector;

create table documents (
  id text primary key,
  content text,
  metadata jsonb,
  embedding vector(768)
);

-- Create a function to search for documents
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
