"""
Sidebar UI components.

Handles settings, file uploads, and attachment management.
"""

import streamlit as st

from core.config import MODELS, SUPPORTED_DOC_TYPES, SUPPORTED_IMAGE_TYPES
from core.ingest import process_document, process_image
from core.state import ConversationState


def render_sidebar(state: ConversationState) -> None:
    """
    Render the sidebar with all controls.

    Args:
        state: The conversation state to modify
    """
    with st.sidebar:
        st.title("⚙️ Settings")

        # Model selection
        current_model_idx = list(MODELS.keys()).index(state.model) if state.model in MODELS else 0
        selected_model = st.selectbox(
            "Model",
            options=list(MODELS.keys()),
            index=current_model_idx,
            format_func=lambda x: MODELS[x],
        )
        state.model = selected_model

        # Web search toggle
        state.web_search_enabled = st.toggle(
            "🔍 Enable Web Search",
            value=state.web_search_enabled,
            help="Allow Claude to search the web for current information",
        )

        st.divider()

        # Document upload section
        st.subheader("📄 Upload Document")
        doc_extensions = [ext.lstrip(".") for ext in SUPPORTED_DOC_TYPES]
        doc_file = st.file_uploader(
            "PDF or DOCX",
            type=doc_extensions,
            key="doc_upload",
            help="Upload a document to analyze",
        )

        if doc_file is not None:
            if st.button("📎 Attach Document", key="attach_doc"):
                with st.spinner("Processing document..."):
                    try:
                        attachment = process_document(
                            file_bytes=doc_file.read(),
                            filename=doc_file.name,
                        )
                        state.add_attachment(attachment)
                        st.success(f"✅ Attached: {doc_file.name}")
                        if attachment.truncated:
                            st.warning("⚠️ Document was truncated due to size")
                    except Exception as e:
                        st.error(f"❌ Error processing document: {e}")

        st.divider()

        # Image upload section
        st.subheader("🖼️ Upload Image")
        img_extensions = [ext.lstrip(".") for ext in SUPPORTED_IMAGE_TYPES]
        img_file = st.file_uploader(
            "PNG, JPG, WebP, GIF",
            type=img_extensions,
            key="img_upload",
            help="Upload an image for Claude to analyze",
        )

        if img_file is not None:
            # Show preview
            st.image(img_file, caption="Preview", use_container_width=True)

            if st.button("📎 Attach Image", key="attach_img"):
                with st.spinner("Processing image..."):
                    try:
                        attachment = process_image(
                            file_bytes=img_file.read(),
                            filename=img_file.name,
                        )
                        state.add_attachment(attachment)
                        st.success(f"✅ Attached: {img_file.name}")
                    except Exception as e:
                        st.error(f"❌ Error processing image: {e}")

        st.divider()

        # Pending attachments display
        if state.pending_attachments:
            st.subheader("📎 Pending Attachments")
            for i, att in enumerate(state.pending_attachments):
                col1, col2 = st.columns([3, 1])
                with col1:
                    st.text(f"• {att.source_filename}")
                with col2:
                    if st.button("❌", key=f"remove_att_{i}", help="Remove"):
                        state.pending_attachments.pop(i)
                        st.rerun()

            if st.button("🗑️ Clear All Attachments", type="secondary"):
                state.clear_attachments()
                st.rerun()

            st.info("💡 Attachments will be included with your next message")

        st.divider()

        # System prompt editor
        with st.expander("📝 System Prompt", expanded=False):
            new_prompt = st.text_area(
                "Edit system prompt",
                value=state.system_prompt,
                height=200,
                label_visibility="collapsed",
            )
            if new_prompt != state.system_prompt:
                state.system_prompt = new_prompt

        # Reset chat button
        st.divider()
        if st.button("🔄 Reset Chat", type="secondary", use_container_width=True):
            state.reset()
            # Clear file uploaders by incrementing a key counter
            if "upload_key" not in st.session_state:
                st.session_state.upload_key = 0
            st.session_state.upload_key += 1
            st.rerun()
