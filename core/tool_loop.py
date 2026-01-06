"""
Tool execution loop.

Handles the iterative process of calling Claude, executing tools,
and continuing until a final response is reached.
"""

from typing import Any

from anthropic.types import Message

from core.anthropic_client import AnthropicChat
from core.config import MAX_TOOL_LOOP_ITERATIONS
from core.state import ConversationState
from core.tools import execute_tool, get_tools_list


class ToolLoopError(Exception):
    """Raised when the tool loop encounters an error."""

    pass


def extract_text_from_response(response: Message) -> str:
    """
    Extract the text content from an API response.

    Args:
        response: The API response message

    Returns:
        Combined text from all text blocks
    """
    text_parts = []
    for block in response.content:
        if hasattr(block, "type") and block.type == "text":
            text_parts.append(block.text)
    return "\n".join(text_parts)


def get_tool_use_blocks(response: Message) -> list[Any]:
    """
    Extract tool_use blocks from an API response.

    Args:
        response: The API response message

    Returns:
        List of tool_use blocks
    """
    return [block for block in response.content if hasattr(block, "type") and block.type == "tool_use"]


def execute_tool_calls(tool_use_blocks: list[Any]) -> list[dict[str, Any]]:
    """
    Execute all tool calls and return tool_result blocks.

    Args:
        tool_use_blocks: List of tool_use blocks from the API response

    Returns:
        List of tool_result content blocks
    """
    results = []

    for block in tool_use_blocks:
        tool_name = block.name
        tool_input = block.input
        tool_id = block.id

        # Execute the tool
        result = execute_tool(tool_name, tool_input)

        # Build the tool_result block
        results.append({
            "type": "tool_result",
            "tool_use_id": tool_id,
            "content": result,
        })

    return results


def run_conversation_turn_streaming(
    client: AnthropicChat,
    state: ConversationState,
    user_input: str,
    response_placeholder,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Execute a conversation turn with streaming output (like the Claude web app).

    This streams the response text in real-time, providing the "typing" effect.
    When tools are used, it shows the tool calls and continues until final response.

    Args:
        client: The Anthropic API client
        state: The conversation state
        user_input: The user's message text
        response_placeholder: Streamlit placeholder for streaming text

    Returns:
        Tuple of (final_response_text, list_of_generated_files)
    """
    # Add user message with any pending attachments
    state.add_user_message(user_input)

    # Build the tools list
    tools = get_tools_list(web_search_enabled=state.web_search_enabled)

    # Track generated files for download
    generated_files: list[dict[str, Any]] = []

    # Tool execution loop
    iteration = 0
    full_response_text = ""

    while iteration < MAX_TOOL_LOOP_ITERATIONS:
        iteration += 1

        # Stream the response
        streamed_text = ""
        final_message = None

        kwargs = {
            "model": state.model,
            "max_tokens": 4096,
            "system": state.system_prompt,
            "messages": state.get_messages_for_api(),
        }
        if tools:
            kwargs["tools"] = tools

        with client.client.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                streamed_text += text
                # Update the placeholder with streaming text (like web app)
                response_placeholder.markdown(streamed_text + "▌")

            final_message = stream.get_final_message()

        # Remove cursor and show final text
        response_placeholder.markdown(streamed_text)

        # Check the stop reason
        if final_message.stop_reason == "end_turn":
            # Final response - save to state and return
            state.add_assistant_message(final_message.content)
            return streamed_text, generated_files

        elif final_message.stop_reason == "tool_use":
            # Tool calls needed - add assistant message to state
            state.add_assistant_message(final_message.content)

            # Get tool calls
            tool_use_blocks = get_tool_use_blocks(final_message)

            # Show tool usage in the response
            for block in tool_use_blocks:
                tool_info = f"\n\n🔧 *Using {block.name}...*\n"
                streamed_text += tool_info
                response_placeholder.markdown(streamed_text)

            # Execute tools
            tool_results = execute_tool_calls(tool_use_blocks)

            # Track any generated files
            for block in tool_use_blocks:
                if block.name in ("create_pdf", "create_docx"):
                    for result in tool_results:
                        if result["tool_use_id"] == block.id:
                            import json
                            result_data = json.loads(result["content"])
                            if result_data.get("success"):
                                generated_files.append({
                                    "filename": result_data["filename"],
                                    "filepath": result_data["filepath"],
                                    "tool": block.name,
                                })

            # Add tool results to state
            state.add_tool_results(tool_results)

            # Show that we're continuing
            streamed_text += "\n"
            response_placeholder.markdown(streamed_text + "▌")

            # Continue the loop to get Claude's response to the tool results

        elif final_message.stop_reason == "max_tokens":
            # Response was truncated
            state.add_assistant_message(final_message.content)
            return streamed_text + "\n\n*[Response truncated due to length]*", generated_files

        else:
            # Unexpected stop reason
            raise ToolLoopError(f"Unexpected stop_reason: {final_message.stop_reason}")

    # Exceeded maximum iterations
    raise ToolLoopError(
        f"Tool loop exceeded {MAX_TOOL_LOOP_ITERATIONS} iterations. "
        "The conversation may be stuck in a loop."
    )


def run_conversation_turn(
    client: AnthropicChat,
    state: ConversationState,
    user_input: str,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Execute a complete conversation turn (non-streaming fallback).

    Args:
        client: The Anthropic API client
        state: The conversation state
        user_input: The user's message text

    Returns:
        Tuple of (final_response_text, list_of_generated_files)

    Raises:
        ToolLoopError: If the loop exceeds maximum iterations
    """
    # Add user message with any pending attachments
    state.add_user_message(user_input)

    # Build the tools list
    tools = get_tools_list(web_search_enabled=state.web_search_enabled)

    # Track generated files for download
    generated_files: list[dict[str, Any]] = []

    # Tool execution loop
    iteration = 0

    while iteration < MAX_TOOL_LOOP_ITERATIONS:
        iteration += 1

        # Call the API
        response = client.create_message(
            messages=state.get_messages_for_api(),
            model=state.model,
            system=state.system_prompt,
            tools=tools,
        )

        # Check the stop reason
        if response.stop_reason == "end_turn":
            # Final response - save to state and return
            state.add_assistant_message(response.content)
            return extract_text_from_response(response), generated_files

        elif response.stop_reason == "tool_use":
            # Tool calls needed - add assistant message to state
            state.add_assistant_message(response.content)

            # Get and execute tool calls
            tool_use_blocks = get_tool_use_blocks(response)
            tool_results = execute_tool_calls(tool_use_blocks)

            # Track any generated files
            for block in tool_use_blocks:
                if block.name in ("create_pdf", "create_docx"):
                    # Find the corresponding result
                    for result in tool_results:
                        if result["tool_use_id"] == block.id:
                            import json
                            result_data = json.loads(result["content"])
                            if result_data.get("success"):
                                generated_files.append({
                                    "filename": result_data["filename"],
                                    "filepath": result_data["filepath"],
                                    "tool": block.name,
                                })

            # Add tool results to state
            state.add_tool_results(tool_results)

        elif response.stop_reason == "max_tokens":
            # Response was truncated
            state.add_assistant_message(response.content)
            text = extract_text_from_response(response)
            return text + "\n\n[Response truncated due to length]", generated_files

        else:
            # Unexpected stop reason
            raise ToolLoopError(f"Unexpected stop_reason: {response.stop_reason}")

    # Exceeded maximum iterations
    raise ToolLoopError(
        f"Tool loop exceeded {MAX_TOOL_LOOP_ITERATIONS} iterations. "
        "The conversation may be stuck in a loop."
    )
