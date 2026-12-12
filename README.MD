# GhousiaWomenPower-GPT

A beginner-friendly Streamlit chat application styled like a modern chat client.

## Features

- New chat and recent-chat sidebar
- Selectable and deletable saved chats with confirmation
- Editable system prompt and streaming toggle
- OpenRouter API credentials through Streamlit secrets or `OPENROUTER_API_KEY`
- Streamlit light/dark appearance menu
- Local JSON chat history

## Setup

1. Create and activate an environment, then install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and set
   `OPENROUTER_API_KEY`. The key is not included in this repository.

3. Start the app:

   ```powershell
   streamlit run app.py
   ```

Local chats are stored in `chats/` and excluded from Git.
