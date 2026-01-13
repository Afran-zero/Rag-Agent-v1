import os
import uuid
import shutil
from typing import List, Any
import chainlit as cl
from langchain_core.messages import HumanMessage
from ingestion import process_pdfs
from agent_graph import graph


@cl.password_auth_callback
def auth(username: str, password: str):
    if username == os.getenv("CHAINLIT_USERNAME", "admin") and password == os.getenv(
        "CHAINLIT_PASSWORD", "password123"
    ):
        # identifier is required by Chainlit's User model
        return cl.User(identifier=username, name="Admin")
    return None


async def _ingest_files(files: List[Any], session_id: str) -> List[str]:
    if not os.path.exists("temp"):
        os.makedirs("temp")

    uploaded_names: List[str] = []
    for file in files:
        source_path = file.path
        dest_path = f"temp/{file.name}"
        shutil.copy(source_path, dest_path)
        process_pdfs(dest_path, session_id)
        uploaded_names.append(file.name)
    return uploaded_names


async def _prompt_for_files(content: str = "Please upload one or more PDFs to begin!"):
    return await cl.AskFileMessage(
        content=content,
        accept=["application/pdf"],
        max_size_mb=20,
        max_files=5,
    ).send()


def _uploaded_list_text(uploaded: List[str]) -> str:
    if not uploaded:
        return "No PDFs uploaded yet."
    bullet_list = "\n".join([f"- {name}" for name in uploaded])
    return f"Uploaded PDFs:\n{bullet_list}"


@cl.on_chat_start
async def start():
    if cl.user_session.get("ingested"):
        uploaded = cl.user_session.get("uploaded_files") or []
        await cl.Message(
            content=(
                "Files already embedded for this session. You can ask questions now.\n\n"
                f"{_uploaded_list_text(uploaded)}"
            ),
            actions=[cl.Action(name="upload_more", label="Upload more PDFs", payload={"action": "upload_more"})],
        ).send()
        return

    session_id = str(uuid.uuid4())
    cl.user_session.set("session_id", session_id)

    files = None
    while files is None:
        files = await _prompt_for_files()

    msg = cl.Message(content=f"Processing {len(files)} files...")
    await msg.send()

    uploaded = await _ingest_files(files, session_id)

    cl.user_session.set("ingested", True)
    cl.user_session.set("uploaded_files", uploaded)

    await cl.Message(
        content=(
            "Files embedded! You can now ask questions about your documents.\n\n"
            f"{_uploaded_list_text(uploaded)}\n\n"
            "💡 Type `/upload` or click 📎 below to add more documents anytime."
        ),
        actions=[cl.Action(name="upload_more", label="📎 Upload PDFs", payload={"action": "upload_more"})],
    ).send()


@cl.on_message
async def main(message: cl.Message):
    session_id = cl.user_session.get("session_id")
    if not session_id:
        await cl.Message(content="Session not initialized. Please refresh and upload PDFs.").send()
        return

    if message.content.strip().lower() in {"/upload", "upload more", "upload"}:
        files = await _prompt_for_files("Upload additional PDFs (optional):")
        if files:
            uploaded = cl.user_session.get("uploaded_files") or []
            new_files = await _ingest_files(files, session_id)
            uploaded.extend(new_files)
            cl.user_session.set("uploaded_files", uploaded)
            await cl.Message(
                content=(
                    "Additional PDFs embedded.\n\n"
                    f"{_uploaded_list_text(uploaded)}\n\n"
                    "💡 Type `/upload` anytime to add more documents."
                ),
                actions=[cl.Action(name="upload_more", label="📎 Upload PDFs", payload={"action": "upload_more"})],
            ).send()
        return
    
    # Handle regenerate command
    if message.content.strip().lower() in {"/regenerate", "regenerate", "/redo"}:
        last_query = cl.user_session.get("last_query")
        if not last_query:
            await cl.Message(content="No previous query to regenerate.").send()
            return
        query = last_query
    else:
        query = message.content
        # Store the query for potential regeneration
        cl.user_session.set("last_query", query)
    
    inputs = {
        "messages": [HumanMessage(content=query)],
        "session_id": session_id,
        "context": "",
    }
    res = await cl.make_async(graph.invoke)(inputs)
    
    # Always show upload and regenerate actions with every response
    uploaded = cl.user_session.get("uploaded_files") or []
    await cl.Message(
        content=res["messages"][-1].content,
        actions=[
            cl.Action(name="regenerate", label="🔄 Regenerate", payload={"action": "regenerate"}),
            cl.Action(name="upload_more", label="📎 Upload PDFs", payload={"action": "upload_more"}),
        ],
    ).send()
    
    # Show files in a separate message if there are any
    if uploaded:
        await cl.Message(
            content=f"📚 {_uploaded_list_text(uploaded)}\n\n💡 `/upload` to add more | `/regenerate` to redo",
            author="System",
        ).send()


@cl.action_callback("upload_more")
async def on_upload_more(action: cl.Action):
    session_id = cl.user_session.get("session_id")
    if not session_id:
        await cl.Message(content="Session not initialized. Please refresh and upload PDFs.").send()
        return

    files = await _prompt_for_files("Upload additional PDFs:")
    if files:
        uploaded = cl.user_session.get("uploaded_files") or []
        new_files = await _ingest_files(files, session_id)
        uploaded.extend(new_files)
        cl.user_session.set("uploaded_files", uploaded)
        await cl.Message(
            content=(
                "Additional PDFs embedded.\n\n"
                f"{_uploaded_list_text(uploaded)}\n\n"
                "💡 Type `/upload` or click 📎 to add more documents."
            ),
            actions=[cl.Action(name="upload_more", label="📎 Upload PDFs", payload={"action": "upload_more"})],
        ).send()


@cl.action_callback("regenerate")
async def on_regenerate(action: cl.Action):
    session_id = cl.user_session.get("session_id")
    last_query = cl.user_session.get("last_query")
    
    if not session_id or not last_query:
        await cl.Message(content="Cannot regenerate: no previous query found.").send()
        return
    
    await cl.Message(content=f"🔄 Regenerating response for: \"{last_query}\"").send()
    
    inputs = {
        "messages": [HumanMessage(content=last_query)],
        "session_id": session_id,
        "context": "",
    }
    res = await cl.make_async(graph.invoke)(inputs)
    
    uploaded = cl.user_session.get("uploaded_files") or []
    await cl.Message(
        content=res["messages"][-1].content,
        actions=[
            cl.Action(name="regenerate", label="🔄 Regenerate", payload={"action": "regenerate"}),
            cl.Action(name="upload_more", label="📎 Upload PDFs", payload={"action": "upload_more"}),
        ],
    ).send()
    
    if uploaded:
        await cl.Message(
            content=f"📚 {_uploaded_list_text(uploaded)}\n\n💡 `/upload` to add more | `/regenerate` to redo",
            author="System",
        ).send() 
