import os
from typing import List, TypedDict
from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, END
from database import get_vectorstore


class AgentState(TypedDict):
    messages: List[BaseMessage]
    context: str
    session_id: str


llm = ChatGoogleGenerativeAI(
    model=os.getenv("GOOGLE_MODEL", "gemini-2.5-flash").strip(),
    google_api_key=os.getenv("GOOGLE_API_KEY"),
)


def retrieve(state: AgentState):
    query = state["messages"][-1].content
    vectorstore = get_vectorstore()
    docs = vectorstore.similarity_search(
        query,
        k=int(os.getenv("RETRIEVAL_K", 5)),
        filter={"session_id": state["session_id"]},
    )
    context = "\n\n".join([d.page_content for d in docs])
    return {"context": context}


def generate(state: AgentState):
    prompt = (
        "You are a helpful RAG Assistant. Use the context below to answer:\n"
        f"Context: {state['context']}\n"
        f"Question: {state['messages'][-1].content}"
    )
    response = llm.invoke(prompt)
    return {"messages": [response]}


workflow = StateGraph(AgentState)
workflow.add_node("retrieve", retrieve)
workflow.add_node("generate", generate)
workflow.set_entry_point("retrieve")
workflow.add_edge("retrieve", "generate")
workflow.add_edge("generate", END)

graph = workflow.compile()
