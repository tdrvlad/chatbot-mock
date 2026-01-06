"""
Anthropic API client wrapper.

Provides a clean interface for interacting with the Claude API.
"""

from typing import Any, Generator

import anthropic
from anthropic.types import Message


class AnthropicChat:
    """
    Wrapper for the Anthropic Messages API.

    Handles API initialization and provides methods for creating messages
    with support for tools and streaming.
    """

    def __init__(self, api_key: str):
        """
        Initialize the Anthropic client.

        Args:
            api_key: Your Anthropic API key
        """
        self.client = anthropic.Anthropic(api_key=api_key)

    def create_message(
        self,
        messages: list[dict[str, Any]],
        model: str,
        system: str,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 4096,
    ) -> Message:
        """
        Send a message to Claude and get a response.

        Args:
            messages: Conversation history in Anthropic format
            model: The model ID to use (e.g., "claude-sonnet-4-20250514")
            system: The system prompt
            tools: Optional list of tool definitions
            max_tokens: Maximum tokens in the response

        Returns:
            The API response message
        """
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }

        if tools:
            kwargs["tools"] = tools

        return self.client.messages.create(**kwargs)

    def create_message_stream(
        self,
        messages: list[dict[str, Any]],
        model: str,
        system: str,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 4096,
    ) -> Generator[str, None, Message]:
        """
        Stream a message response from Claude (text deltas only).

        This provides the "typing" effect like the Claude web app.
        Yields text chunks as they arrive, and returns the final Message.

        Args:
            messages: Conversation history in Anthropic format
            model: The model ID to use
            system: The system prompt
            tools: Optional list of tool definitions
            max_tokens: Maximum tokens in the response

        Yields:
            Text chunks as they stream in

        Returns:
            The final complete Message object
        """
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
        }

        if tools:
            kwargs["tools"] = tools

        with self.client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield text

            # Return the final accumulated message
            return stream.get_final_message()
