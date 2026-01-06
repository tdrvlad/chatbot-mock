"""
Chat display UI components.

Handles the main chat interface including message display and input.
Implements streaming responses like the Claude web app.
"""

from pathlib import Path
from typing import Any

import streamlit as st

from core.anthropic_client import AnthropicChat
from core.state import ConversationState, ImageAttachment, TextAttachment
from core.tool_loop import ToolLoopError, run_conversation_turn_streaming


def render_message(msg: dict[str, Any]) -> None:
    """
    Render a single message with appropriate styling.

    Args:
        msg: Message dict with 'role' and 'content' keys
    """
    role = msg["role"]
    content = msg["content"]

    if role == "user":
        with st.chat_message("user"):
            if isinstance(content, str):
                st.markdown(content)
            else:
                # Multi-part content (text + attachments)
                for block in content:
                    block_type = block.get("type")

                    if block_type == "text":
                        text = block.get("text", "")
                        # Check if it's a document wrapper
                        if text.startswith("<document"):
                            with st.expander("📄 Attached Document", expanded=False):
                                st.text(text)
                        else:
                            st.markdown(text)

                    elif block_type == "image":
                        source = block.get("source", {})
                        if source.get("type") == "base64":
                            media_type = source.get("media_type", "image/png")
                            data = source.get("data", "")
                            st.image(f"data:{media_type};base64,{data}", caption="Attached Image")

                    elif block_type == "tool_result":
                        tool_id = block.get("tool_use_id", "unknown")
                        result_content = block.get("content", "")
                        with st.expander(f"🔧 Tool Result", expanded=False):
                            st.code(result_content, language="json")

    elif role == "assistant":
        with st.chat_message("assistant"):
            if isinstance(content, str):
                st.markdown(content)
            else:
                # Multi-part content (may include tool_use blocks)
                for block in content:
                    # Handle both dict and object-like access
                    if isinstance(block, dict):
                        block_type = block.get("type")
                        if block_type == "text":
                            st.markdown(block.get("text", ""))
                        elif block_type == "tool_use":
                            tool_name = block.get("name", "unknown")
                            tool_input = block.get("input", {})
                            with st.expander(f"🔧 Used tool: {tool_name}", expanded=False):
                                st.json(tool_input)
                    elif hasattr(block, "type"):
                        if block.type == "text":
                            st.markdown(block.text)
                        elif block.type == "tool_use":
                            with st.expander(f"🔧 Used tool: {block.name}", expanded=False):
                                st.json(block.input)


def render_chat(state: ConversationState, client: AnthropicChat) -> None:
    """
    Render the main chat interface with streaming responses.

    Args:
        state: The conversation state
        client: The Anthropic API client
    """
    st.title("🤖 ChatBot Mock")

    # Show attachment indicator if there are pending attachments
    if state.pending_attachments:
        attachment_names = [att.source_filename for att in state.pending_attachments]
        st.info(f"📎 Attachments ready: {', '.join(attachment_names)}")

    # Chat history display
    for msg in state.messages:
        render_message(msg)

    # Check for generated files in session state
    if "generated_files" in st.session_state and st.session_state.generated_files:
        st.divider()
        st.subheader("📥 Generated Files")
        for file_info in st.session_state.generated_files:
            filepath = Path(file_info["filepath"])
            if filepath.exists():
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.text(f"📄 {file_info['filename']}")
                with col2:
                    with open(filepath, "rb") as f:
                        st.download_button(
                            "⬇️ Download",
                            data=f.read(),
                            file_name=file_info["filename"],
                            key=f"download_{file_info['filename']}",
                        )

    # Chat input
    user_input = st.chat_input("Type your message...")

    if user_input:
        # Display user message immediately
        with st.chat_message("user"):
            if state.pending_attachments:
                for att in state.pending_attachments:
                    if isinstance(att, ImageAttachment):
                        st.image(
                            f"data:{att.media_type};base64,{att.base64_data}",
                            caption=att.source_filename,
                            width=300,
                        )
                    elif isinstance(att, TextAttachment):
                        with st.expander(f"📄 {att.source_filename}", expanded=False):
                            preview = att.content[:500] + "..." if len(att.content) > 500 else att.content
                            st.text(preview)
            st.markdown(user_input)

        # Stream the response (like the Claude web app)
        with st.chat_message("assistant"):
            response_placeholder = st.empty()

            try:
                response_text, generated_files = run_conversation_turn_streaming(
                    client=client,
                    state=state,
                    user_input=user_input,
                    response_placeholder=response_placeholder,
                )

                # Store generated files in session state
                if generated_files:
                    st.session_state.generated_files = generated_files

            except ToolLoopError as e:
                response_placeholder.error(f"⚠️ Tool execution error: {e}")

            except Exception as e:
                response_placeholder.error(f"❌ Error: {e}")
                import traceback
                with st.expander("Error details"):
                    st.code(traceback.format_exc())

        # Rerun to update the UI properly
        st.rerun()
