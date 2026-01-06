"""
ChatBot Mock - Main Streamlit Application

A ChatGPT-style chatbot powered by Anthropic Claude API.
"""

import streamlit as st

from core.anthropic_client import AnthropicChat
from core.config import Config
from core.state import ConversationState
from ui.chat import render_chat
from ui.sidebar import render_sidebar


def init_session_state() -> None:
    """Initialize Streamlit session state variables."""
    # Initialize conversation state
    if "state" not in st.session_state:
        st.session_state.state = ConversationState()

    # Initialize generated files tracker
    if "generated_files" not in st.session_state:
        st.session_state.generated_files = []


def init_client() -> AnthropicChat | None:
    """
    Initialize the Anthropic client.

    Returns:
        AnthropicChat client or None if initialization fails
    """
    if "client" not in st.session_state:
        try:
            config = Config.from_env()
            st.session_state.client = AnthropicChat(api_key=config.anthropic_api_key)
        except ValueError as e:
            return None

    return st.session_state.client


def main() -> None:
    """Main application entry point."""
    # Page configuration
    st.set_page_config(
        page_title="ChatBot Mock",
        page_icon="🤖",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # Custom CSS for better appearance
    st.markdown("""
        <style>
        .stChatMessage {
            padding: 1rem;
        }
        .stChatInput {
            padding-top: 1rem;
        }
        </style>
    """, unsafe_allow_html=True)

    # Initialize session state
    init_session_state()

    # Initialize client
    client = init_client()

    if client is None:
        st.error("⚠️ **API Key Required**")
        st.markdown("""
        To use this application, you need to set up your Anthropic API key:

        1. Copy `env.template` to `.env`
        2. Add your API key to the `.env` file
        3. Restart the application

        ```bash
        cp env.template .env
        # Edit .env and add your API key
        streamlit run app.py
        ```

        Get your API key at [console.anthropic.com](https://console.anthropic.com/)
        """)
        return

    # Render UI components
    render_sidebar(st.session_state.state)
    render_chat(st.session_state.state, client)


if __name__ == "__main__":
    main()
