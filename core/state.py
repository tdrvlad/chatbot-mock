"""
Conversation state management.

Maintains the state of a conversation including message history and pending attachments.
"""

from dataclasses import dataclass, field
from typing import Any

from core.config import DEFAULT_MODEL, DEFAULT_SYSTEM_PROMPT


@dataclass
class Attachment:
    """Base class for attachments."""

    source_filename: str

    def to_content_block(self) -> dict[str, Any]:
        """Convert attachment to Anthropic content block format."""
        raise NotImplementedError


@dataclass
class TextAttachment(Attachment):
    """Extracted text from a document (PDF/DOCX)."""

    content: str
    truncated: bool = False

    def to_content_block(self) -> dict[str, Any]:
        """Convert to text content block with document wrapper."""
        truncation_note = " [TRUNCATED]" if self.truncated else ""
        return {
            "type": "text",
            "text": f'<document filename="{self.source_filename}"{truncation_note}>\n{self.content}\n</document>',
        }


@dataclass
class ImageAttachment(Attachment):
    """Base64-encoded image attachment."""

    media_type: str  # e.g., "image/png", "image/jpeg"
    base64_data: str

    def to_content_block(self) -> dict[str, Any]:
        """Convert to image content block."""
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": self.media_type,
                "data": self.base64_data,
            },
        }


@dataclass
class ConversationState:
    """
    Manages the state of a single conversation.

    Attributes:
        messages: List of messages in Anthropic format
        pending_attachments: Attachments to include in the next user message
        system_prompt: The system prompt for this conversation
        model: The Claude model to use
        web_search_enabled: Whether web search tool is enabled
    """

    messages: list[dict[str, Any]] = field(default_factory=list)
    pending_attachments: list[Attachment] = field(default_factory=list)
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    model: str = DEFAULT_MODEL
    web_search_enabled: bool = True

    def add_user_message(self, text: str) -> None:
        """
        Add a user message, including any pending attachments.

        The attachments are converted to content blocks and prepended to the message.
        After adding, pending attachments are cleared.
        """
        if not self.pending_attachments:
            # Simple text-only message
            self.messages.append({"role": "user", "content": text})
        else:
            # Multi-part message with attachments
            content_blocks: list[dict[str, Any]] = []

            # Add attachment blocks first
            for attachment in self.pending_attachments:
                content_blocks.append(attachment.to_content_block())

            # Add the user's text message
            content_blocks.append({"type": "text", "text": text})

            self.messages.append({"role": "user", "content": content_blocks})

            # Clear attachments after use
            self.pending_attachments = []

    def add_assistant_message(self, content: Any) -> None:
        """
        Add an assistant message to history.

        Args:
            content: Either a string or list of content blocks from the API response
        """
        # Convert API response content blocks to serializable format
        if isinstance(content, str):
            self.messages.append({"role": "assistant", "content": content})
        else:
            # Content is a list of block objects from the API
            serialized_blocks = []
            for block in content:
                if hasattr(block, "type"):
                    if block.type == "text":
                        serialized_blocks.append({"type": "text", "text": block.text})
                    elif block.type == "tool_use":
                        serialized_blocks.append({
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        })
                    else:
                        # Handle other block types as-is
                        serialized_blocks.append({"type": block.type})
                elif isinstance(block, dict):
                    serialized_blocks.append(block)

            self.messages.append({"role": "assistant", "content": serialized_blocks})

    def add_tool_results(self, results: list[dict[str, Any]]) -> None:
        """
        Add tool results as a user message.

        Args:
            results: List of tool_result content blocks
        """
        self.messages.append({"role": "user", "content": results})

    def add_attachment(self, attachment: Attachment) -> None:
        """Add an attachment to be included in the next message."""
        self.pending_attachments.append(attachment)

    def clear_attachments(self) -> None:
        """Clear all pending attachments."""
        self.pending_attachments = []

    def reset(self) -> None:
        """Reset conversation to initial state."""
        self.messages = []
        self.pending_attachments = []
        # Keep system_prompt, model, and web_search_enabled as configured

    def get_messages_for_api(self) -> list[dict[str, Any]]:
        """Get messages in format ready for Anthropic API."""
        return self.messages.copy()
