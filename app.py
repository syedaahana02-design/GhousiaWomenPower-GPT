import json
import os
import secrets
import time
import uuid
from pathlib import Path
from typing import Iterator

import requests
import streamlit as st


CHATS_DIR = Path(__file__).resolve().parent / "chats"
CHATS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_SYSTEM_PROMPT = "You are a helpful assistant."
MODELS = [
    "openai/gpt-4o-mini",
    "anthropic/claude-haiku-5.5",
    "anthropic/claude-haiku-4.5",
]


st.set_page_config(
    page_title="GhousiaWomenPower-GPT",
    page_icon="",
    layout="wide",
)


def load_api_key() -> str:
    try:
        secret_key = st.secrets["OPENROUTER_API_KEY"]
    except (KeyError, FileNotFoundError):
        secret_key = ""
    return secret_key or os.getenv("OPENROUTER_API_KEY", "")


def chat_file(chat_id: str) -> Path:
    return CHATS_DIR / f"{chat_id}.json"


def create_chat() -> dict:
    now = time.time()
    chat = {
        "id": uuid.uuid4().hex,
        "title": "New chat",
        "created_at": now,
        "updated_at": now,
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
        "model": MODELS[0],
        "stream": True,
        "messages": [],
    }
    save_chat(chat)
    return chat


def save_chat(chat: dict) -> None:
    chat["updated_at"] = time.time()
    chat_file(chat["id"]).write_text(
        json.dumps(chat, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_chat(chat_id: str) -> dict | None:
    path = chat_file(chat_id)
    if not path.exists():
        return None
    try:
        chat = json.loads(path.read_text(encoding="utf-8"))
        chat.setdefault("title", "Untitled chat")
        chat.setdefault("system_prompt", DEFAULT_SYSTEM_PROMPT)
        chat.setdefault("model", MODELS[0])
        chat.setdefault("stream", True)
        chat.setdefault("messages", [])
        return chat
    except (json.JSONDecodeError, OSError):
        return None


def list_chats() -> list[dict]:
    chats = []
    for path in CHATS_DIR.glob("*.json"):
        try:
            chat = json.loads(path.read_text(encoding="utf-8"))
            chats.append(chat)
        except (json.JSONDecodeError, OSError):
            continue
    return sorted(chats, key=lambda item: item.get("updated_at", 0), reverse=True)


def update_chat_title(chat: dict) -> None:
    if len(chat["messages"]) == 1:
        user_text = chat["messages"][0]["content"].strip()
        chat["title"] = (user_text[:32] + "...") if len(user_text) > 32 else user_text


def delete_chat(chat_id: str) -> None:
    path = chat_file(chat_id)
    if path.exists():
        path.unlink()


def stream_openrouter(
    api_key: str,
    model: str,
    system_prompt: str,
    messages: list[dict],
) -> Iterator[str]:
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "stream": True,
        },
        stream=True,
        timeout=(15, 120),
    )
    response.raise_for_status()

    for raw_line in response.iter_lines(decode_unicode=True):
        if not raw_line:
            continue
        line = raw_line.strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            payload = json.loads(data)
        except json.JSONDecodeError:
            continue
        if payload.get("error"):
            raise RuntimeError(payload["error"].get("message", "OpenRouter API error"))
        choices = payload.get("choices", [])
        if choices:
            delta = choices[0].get("delta", {})
            content = delta.get("content")
            if content:
                yield content


def complete_openrouter(
    api_key: str,
    model: str,
    system_prompt: str,
    messages: list[dict],
) -> str:
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "stream": False,
        },
        timeout=(15, 120),
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise RuntimeError(payload["error"].get("message", "OpenRouter API error"))
    return payload["choices"][0]["message"]["content"]


st.markdown(
    """
    <style>
    [data-testid="stAppViewContainer"] {
        background: var(--background-color);
    }
    [data-testid="stChatInput"] {
        max-width: 820px;
        margin: 0 auto;
    }
    [data-testid="stChatMessage"] {
        background: transparent;
        border: 0;
        padding: 0.45rem 0;
    }
    [data-testid="stChatMessageAvatarUser"],
    [data-testid="stChatMessageAvatarAssistant"] {
        display: none;
    }
    [data-testid="stChatMessageUser"] {
        flex-direction: row-reverse;
        justify-content: flex-start;
    }
    [data-testid="stChatMessageUser"] [data-testid="stChatMessageContent"] {
        max-width: 72%;
        margin-left: auto;
        background: #2563eb;
        color: white;
        border-radius: 18px 18px 4px 18px;
        padding: 10px 14px;
    }
    [data-testid="stChatMessageAssistant"] [data-testid="stChatMessageContent"] {
        max-width: 72%;
        background: rgba(127, 127, 127, 0.12);
        border-radius: 18px 18px 18px 4px;
        padding: 10px 14px;
    }
    [data-testid="stSidebar"] [data-testid="stButton"] button {
        border-radius: 8px;
    }
    .chat-title {
        font-size: 0.9rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


if "chat_id" not in st.session_state:
    chats = list_chats()
    if chats:
        st.session_state.chat_id = chats[0]["id"]
    else:
        st.session_state.chat_id = create_chat()["id"]


chat = load_chat(st.session_state.chat_id)
if chat is None:
    chat = create_chat()
    st.session_state.chat_id = chat["id"]


with st.sidebar:
    st.title("GhousiaWomenPower-GPT")
    if st.button("New chat", use_container_width=True, type="primary"):
        chat = create_chat()
        st.session_state.chat_id = chat["id"]
        st.rerun()

    st.divider()
    st.subheader("Recents")

    for recent in list_chats():
        col1, col2 = st.columns([5, 1])
        with col1:
            if st.button(
                recent.get("title", "Untitled chat"),
                key=f"open-{recent['id']}",
                use_container_width=True,
                type="tertiary",
            ):
                st.session_state.chat_id = recent["id"]
                st.rerun()
        with col2:
            if st.button("...", key=f"menu-{recent['id']}", help="Delete chat"):
                st.session_state[f"confirm-delete-{recent['id']}"] = True

        if st.session_state.get(f"confirm-delete-{recent['id']}", False):
            st.caption("Delete this chat?")
            confirm_col, cancel_col = st.columns(2)
            with confirm_col:
                if st.button("Delete", key=f"confirm-{recent['id']}", use_container_width=True):
                    delete_chat(recent["id"])
                    st.session_state[f"confirm-delete-{recent['id']}"] = False
                    remaining = list_chats()
                    if remaining:
                        st.session_state.chat_id = remaining[0]["id"]
                    else:
                        st.session_state.chat_id = create_chat()["id"]
                    st.rerun()
            with cancel_col:
                if st.button("Cancel", key=f"cancel-{recent['id']}", use_container_width=True):
                    st.session_state[f"confirm-delete-{recent['id']}"] = False
                    st.rerun()

    st.divider()
    st.subheader("Settings")

    model = st.selectbox(
        "Model",
        MODELS,
        index=MODELS.index(chat["model"]) if chat["model"] in MODELS else 0,
    )
    chat["model"] = model

    stream = st.toggle("Streaming", value=chat["stream"])
    chat["stream"] = stream

    system_prompt = st.text_area(
        "System prompt",
        value=chat["system_prompt"],
        height=120,
    )
    if st.button("Save", use_container_width=True):
        chat["system_prompt"] = system_prompt
        save_chat(chat)
        st.success("System prompt saved")
    else:
        chat["system_prompt"] = system_prompt


st.markdown("## Chat")

for message in chat["messages"]:
    with st.chat_message(message["role"], avatar=None):
        st.markdown(message["content"])


prompt = st.chat_input("Message GhousiaWomenPower-GPT")
if prompt:
    chat["messages"].append({"role": "user", "content": prompt})
    update_chat_title(chat)
    save_chat(chat)

    with st.chat_message("user", avatar=None):
        st.markdown(prompt)

    api_key = load_api_key()
    if not api_key:
        assistant_text = (
            "OpenRouter API key is not configured. Add OPENROUTER_API_KEY to "
            "`.streamlit/secrets.toml` or as a local environment variable."
        )
        with st.chat_message("assistant", avatar=None):
            st.error(assistant_text)
    else:
        try:
            with st.chat_message("assistant", avatar=None):
                if chat["stream"]:
                    assistant_text = st.write_stream(
                        stream_openrouter(
                            api_key,
                            chat["model"],
                            chat["system_prompt"],
                            chat["messages"][:-1],
                        )
                    )
                else:
                    assistant_text = complete_openrouter(
                        api_key,
                        chat["model"],
                        chat["system_prompt"],
                        chat["messages"][:-1],
                    )
                    st.markdown(assistant_text)
        except requests.RequestException as exc:
            assistant_text = f"Request failed: {exc}"
            with st.chat_message("assistant", avatar=None):
                st.error(assistant_text)
        except RuntimeError as exc:
            assistant_text = f"OpenRouter error: {exc}"
            with st.chat_message("assistant", avatar=None):
                st.error(assistant_text)

    chat["messages"].append({"role": "assistant", "content": assistant_text})
    save_chat(chat)
