# ChatBot Mock - Implementation Plan

## Executive Summary

This document outlines the complete implementation plan for a ChatGPT-style chatbot powered by the Anthropic Claude API. The application will support multi-turn conversations, document/image uploads, web search, custom tools, and document generation.

---

## 1. Tech Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **Backend Runtime** | Python 3.11+ | Core application logic |
| **AI Provider** | Anthropic Claude API | LLM reasoning, vision, web search |
| **UI Framework** | Streamlit | Rapid prototyping, no auth required |
| **PDF Extraction** | pypdf | Extract text from uploaded PDFs |
| **DOCX Extraction** | python-docx | Extract text from uploaded DOCX files |
| **PDF Generation** | reportlab | Create PDF documents as tool output |
| **DOCX Generation** | python-docx | Create DOCX documents as tool output |
| **Image Processing** | Pillow | Resize, convert images to base64 |
| **Math Evaluation** | sympy | Safe mathematical expression parsing |
| **State Management** | Streamlit session_state | In-memory conversation state |

### Target Model
- **Primary**: `claude-sonnet-4-20250514` (vision-capable, tool-use, fast)
- **Alternative**: `claude-opus-4-20250514` (higher quality, slower, more expensive)

---

## 2. Project Structure

```
anthropic_chat_mock/
│
├── pyproject.toml              # Project metadata + dependencies (uv/poetry)
├── requirements.txt            # Alternative: pip dependencies
├── .env.example                # Environment variable template
├── .gitignore
│
├── app.py                      # Streamlit entry point
│
├── core/
│   ├── __init__.py
│   ├── config.py               # Configuration constants
│   ├── anthropic_client.py     # Anthropic API wrapper
│   ├── state.py                # Conversation state management
│   ├── ingest.py               # Document/image extraction utilities
│   ├── tools.py                # Tool definitions + implementations
│   └── tool_loop.py            # Tool execution loop
│
├── ui/
│   ├── __init__.py
│   ├── sidebar.py              # Sidebar components (uploads, settings)
│   ├── chat.py                 # Chat display components
│   └── styles.py               # Custom CSS
│
└── outputs/                    # Generated documents directory
    └── .gitkeep
```

---

## 3. Core Data Models

### 3.1 Message Format (Anthropic API Compatible)

```python
# User message (simple text)
{
    "role": "user",
    "content": "What is the capital of France?"
}

# User message (with attachments)
{
    "role": "user",
    "content": [
        {"type": "text", "text": "Analyze this document:"},
        {"type": "text", "text": "<document>\n...extracted text...\n</document>"},
        {"type": "image", "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": "iVBORw0KGgo..."
        }}
    ]
}

# Assistant message (text response)
{
    "role": "assistant",
    "content": "The capital of France is Paris."
}

# Assistant message (tool use)
{
    "role": "assistant",
    "content": [
        {"type": "text", "text": "Let me calculate that for you."},
        {"type": "tool_use", "id": "toolu_01...", "name": "calculate", "input": {"expression": "2+2"}}
    ]
}

# User message (tool result)
{
    "role": "user",
    "content": [
        {"type": "tool_result", "tool_use_id": "toolu_01...", "content": "4"}
    ]
}
```

### 3.2 Conversation State Object

```python
@dataclass
class ConversationState:
    """Manages the state of a single conversation."""
    
    messages: list[dict]              # Anthropic-format message history
    pending_attachments: list[dict]   # Content blocks to add to next user message
    system_prompt: str                # System message (configurable)
    model: str                        # Selected Claude model
    web_search_enabled: bool          # Toggle for web search tool
    
    def add_user_message(self, text: str) -> None:
        """Add user message with any pending attachments."""
        ...
    
    def add_assistant_message(self, content: list | str) -> None:
        """Add assistant response to history."""
        ...
    
    def add_tool_results(self, results: list[dict]) -> None:
        """Add tool results as user message."""
        ...
    
    def clear_attachments(self) -> None:
        """Clear pending attachments."""
        ...
    
    def reset(self) -> None:
        """Reset conversation to initial state."""
        ...
```

### 3.3 Attachment Types

```python
@dataclass
class TextAttachment:
    """Extracted text from PDF/DOCX."""
    source_filename: str
    content: str
    truncated: bool = False
    
    def to_content_block(self) -> dict:
        return {
            "type": "text",
            "text": f"<document filename=\"{self.source_filename}\">\n{self.content}\n</document>"
        }

@dataclass
class ImageAttachment:
    """Base64-encoded image."""
    source_filename: str
    media_type: str  # "image/png", "image/jpeg", "image/webp", "image/gif"
    base64_data: str
    
    def to_content_block(self) -> dict:
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": self.media_type,
                "data": self.base64_data
            }
        }
```

---

## 4. Component Specifications

### 4.1 `core/config.py` - Configuration

```python
# Constants
MAX_DOCUMENT_CHARS = 100_000      # Truncate docs beyond this
MAX_IMAGE_DIMENSION = 1568        # Resize images larger than this
SUPPORTED_DOC_TYPES = [".pdf", ".docx"]
SUPPORTED_IMAGE_TYPES = [".png", ".jpg", ".jpeg", ".webp", ".gif"]
OUTPUT_DIR = "outputs"

# Default system prompt
DEFAULT_SYSTEM_PROMPT = """You are a helpful AI assistant. You can:
- Answer questions and have conversations
- Search the web for current information (when enabled)
- Analyze documents and images
- Perform calculations
- Generate PDF and DOCX documents

Be concise, accurate, and helpful."""

# Available models
MODELS = {
    "claude-sonnet-4-20250514": "Claude Sonnet 4 (Recommended)",
    "claude-opus-4-20250514": "Claude Opus 4 (Most Capable)",
}
```

### 4.2 `core/anthropic_client.py` - API Wrapper

**Responsibilities:**
- Initialize Anthropic client with API key
- Build API request with messages, tools, system prompt
- Handle API errors gracefully
- Stream responses (optional enhancement)

```python
class AnthropicChat:
    """Wrapper for Anthropic Messages API."""
    
    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key)
    
    def create_message(
        self,
        messages: list[dict],
        model: str,
        system: str,
        tools: list[dict] | None = None,
        max_tokens: int = 4096
    ) -> anthropic.types.Message:
        """Send a message to Claude and get response."""
        ...
    
    def create_message_stream(
        self,
        messages: list[dict],
        model: str,
        system: str,
        tools: list[dict] | None = None,
        max_tokens: int = 4096
    ) -> Generator:
        """Stream a message response (for better UX)."""
        ...
```

### 4.3 `core/ingest.py` - Document & Image Processing

**Responsibilities:**
- Extract text from PDF files
- Extract text from DOCX files
- Truncate text if too long
- Convert images to base64
- Resize large images
- Validate file types

```python
def extract_pdf_text(file_bytes: bytes, max_chars: int = MAX_DOCUMENT_CHARS) -> TextAttachment:
    """Extract text from PDF, truncate if needed."""
    ...

def extract_docx_text(file_bytes: bytes, max_chars: int = MAX_DOCUMENT_CHARS) -> TextAttachment:
    """Extract text from DOCX, truncate if needed."""
    ...

def process_image(file_bytes: bytes, filename: str) -> ImageAttachment:
    """Convert image to base64, resize if needed."""
    ...

def get_media_type(filename: str) -> str:
    """Get MIME type from filename extension."""
    ...
```

### 4.4 `core/tools.py` - Tool Definitions & Implementations

**Tool Schema Format (JSON Schema):**

```python
# Web Search Tool (Anthropic built-in)
WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 5
}

# Calculator Tool (Custom)
CALCULATOR_TOOL = {
    "name": "calculate",
    "description": "Evaluate a mathematical expression. Supports arithmetic, algebra, trigonometry, and common math functions. Use this for any calculation the user needs.",
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "The mathematical expression to evaluate (e.g., '2+2', 'sqrt(16)', 'sin(pi/2)')"
            }
        },
        "required": ["expression"]
    }
}

# PDF Generation Tool (Custom)
CREATE_PDF_TOOL = {
    "name": "create_pdf",
    "description": "Generate a PDF document with the given title and content. Use this when the user asks you to create, export, or save content as a PDF.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "The title of the document"
            },
            "content": {
                "type": "string",
                "description": "The content of the document in plain text or markdown format"
            },
            "filename": {
                "type": "string",
                "description": "The output filename (without extension)"
            }
        },
        "required": ["title", "content", "filename"]
    }
}

# DOCX Generation Tool (Custom)
CREATE_DOCX_TOOL = {
    "name": "create_docx",
    "description": "Generate a Word document (.docx) with the given title and sections. Use this when the user asks you to create, export, or save content as a Word document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "The title of the document"
            },
            "sections": {
                "type": "array",
                "description": "List of sections in the document",
                "items": {
                    "type": "object",
                    "properties": {
                        "heading": {
                            "type": "string",
                            "description": "Section heading (optional)"
                        },
                        "content": {
                            "type": "string",
                            "description": "Section content as plain text"
                        }
                    },
                    "required": ["content"]
                }
            },
            "filename": {
                "type": "string",
                "description": "The output filename (without extension)"
            }
        },
        "required": ["title", "sections", "filename"]
    }
}
```

**Tool Implementations:**

```python
def execute_calculate(expression: str) -> str:
    """Safely evaluate a mathematical expression using sympy."""
    from sympy import sympify, N
    from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication
    
    try:
        # Parse and evaluate expression
        transformations = standard_transformations + (implicit_multiplication,)
        expr = parse_expr(expression, transformations=transformations)
        result = N(expr)  # Numerical evaluation
        return str(result)
    except Exception as e:
        return f"Error: {str(e)}"

def execute_create_pdf(title: str, content: str, filename: str) -> dict:
    """Generate a PDF file and return the path."""
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    
    filepath = f"outputs/{filename}.pdf"
    # ... implementation ...
    return {"success": True, "filepath": filepath}

def execute_create_docx(title: str, sections: list[dict], filename: str) -> dict:
    """Generate a DOCX file and return the path."""
    from docx import Document
    
    filepath = f"outputs/{filename}.docx"
    # ... implementation ...
    return {"success": True, "filepath": filepath}
```

### 4.5 `core/tool_loop.py` - Tool Execution Loop

**The Core Algorithm:**

```python
def run_conversation_turn(
    client: AnthropicChat,
    state: ConversationState,
    user_input: str,
    tools_enabled: list[str]
) -> str:
    """
    Execute a complete conversation turn, handling any tool calls.
    
    Flow:
    1. Add user message (with attachments) to state
    2. Build tool list based on enabled tools
    3. Call Claude API
    4. If response contains tool_use blocks:
       a. Execute each tool
       b. Add tool results to messages
       c. Call Claude API again
       d. Repeat until no more tool_use blocks
    5. Return final assistant text response
    """
    
    # Step 1: Add user message with attachments
    state.add_user_message(user_input)
    
    # Step 2: Build active tools list
    tools = build_tools_list(tools_enabled, state.web_search_enabled)
    
    # Step 3-4: Tool loop
    max_iterations = 10  # Safety limit
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        
        response = client.create_message(
            messages=state.messages,
            model=state.model,
            system=state.system_prompt,
            tools=tools
        )
        
        # Check stop reason
        if response.stop_reason == "end_turn":
            # Final response - extract and return text
            assistant_text = extract_text_from_response(response)
            state.add_assistant_message(response.content)
            return assistant_text
        
        elif response.stop_reason == "tool_use":
            # Execute tools
            state.add_assistant_message(response.content)
            tool_results = execute_tool_calls(response.content)
            state.add_tool_results(tool_results)
            # Continue loop
        
        else:
            # Unexpected stop reason
            raise ValueError(f"Unexpected stop_reason: {response.stop_reason}")
    
    raise RuntimeError("Tool loop exceeded maximum iterations")


def execute_tool_calls(content_blocks: list) -> list[dict]:
    """Execute all tool_use blocks and return tool_result blocks."""
    results = []
    
    for block in content_blocks:
        if block.type != "tool_use":
            continue
        
        tool_name = block.name
        tool_input = block.input
        tool_id = block.id
        
        # Route to appropriate handler
        if tool_name == "calculate":
            result = execute_calculate(tool_input["expression"])
        elif tool_name == "create_pdf":
            result = execute_create_pdf(**tool_input)
        elif tool_name == "create_docx":
            result = execute_create_docx(**tool_input)
        else:
            result = f"Unknown tool: {tool_name}"
        
        results.append({
            "type": "tool_result",
            "tool_use_id": tool_id,
            "content": json.dumps(result) if isinstance(result, dict) else str(result)
        })
    
    return results
```

---

## 5. UI Components (Streamlit)

### 5.1 `app.py` - Main Entry Point

```python
import streamlit as st
from core.state import ConversationState
from core.anthropic_client import AnthropicChat
from core.tool_loop import run_conversation_turn
from ui.sidebar import render_sidebar
from ui.chat import render_chat

def main():
    st.set_page_config(
        page_title="ChatBot Mock",
        page_icon="🤖",
        layout="wide"
    )
    
    # Initialize session state
    if "state" not in st.session_state:
        st.session_state.state = ConversationState()
    
    if "client" not in st.session_state:
        api_key = st.secrets.get("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        st.session_state.client = AnthropicChat(api_key)
    
    # Render UI
    render_sidebar()
    render_chat()

if __name__ == "__main__":
    main()
```

### 5.2 `ui/sidebar.py` - Sidebar Components

**Features:**
- Model selector dropdown
- Web search toggle
- PDF/DOCX upload with "Attach" button
- Image upload with "Attach" button
- Current attachments display
- "Clear Attachments" button
- "Reset Chat" button
- System prompt editor (collapsible)

```python
def render_sidebar():
    with st.sidebar:
        st.title("⚙️ Settings")
        
        # Model selection
        state = st.session_state.state
        state.model = st.selectbox("Model", list(MODELS.keys()), format_func=lambda x: MODELS[x])
        
        # Web search toggle
        state.web_search_enabled = st.toggle("🔍 Enable Web Search", value=True)
        
        st.divider()
        
        # Document upload
        st.subheader("📄 Upload Document")
        doc_file = st.file_uploader("PDF or DOCX", type=["pdf", "docx"], key="doc_upload")
        if doc_file and st.button("Attach Document"):
            attachment = process_document(doc_file)
            state.pending_attachments.append(attachment)
            st.success(f"Attached: {doc_file.name}")
        
        # Image upload
        st.subheader("🖼️ Upload Image")
        img_file = st.file_uploader("PNG, JPG, WebP", type=["png", "jpg", "jpeg", "webp"], key="img_upload")
        if img_file and st.button("Attach Image"):
            attachment = process_image(img_file.read(), img_file.name)
            state.pending_attachments.append(attachment)
            st.success(f"Attached: {img_file.name}")
        
        # Show current attachments
        if state.pending_attachments:
            st.subheader("📎 Pending Attachments")
            for att in state.pending_attachments:
                st.text(f"• {att.source_filename}")
            if st.button("Clear Attachments"):
                state.clear_attachments()
        
        st.divider()
        
        # Reset button
        if st.button("🔄 Reset Chat", type="secondary"):
            state.reset()
            st.rerun()
        
        # System prompt (collapsible)
        with st.expander("System Prompt"):
            state.system_prompt = st.text_area("Edit prompt", value=state.system_prompt, height=200)
```

### 5.3 `ui/chat.py` - Chat Display

**Features:**
- Display message history with role-based styling
- Show tool calls inline (collapsible)
- Display generated documents with download buttons
- Input box + send button
- Loading spinner during API calls

```python
def render_chat():
    st.title("🤖 ChatBot Mock")
    
    state = st.session_state.state
    client = st.session_state.client
    
    # Chat history container
    chat_container = st.container()
    
    with chat_container:
        for msg in state.messages:
            render_message(msg)
    
    # Input area
    st.divider()
    
    col1, col2 = st.columns([6, 1])
    with col1:
        user_input = st.text_input("Message", key="user_input", label_visibility="collapsed", placeholder="Type your message...")
    with col2:
        send_clicked = st.button("Send", type="primary", use_container_width=True)
    
    if send_clicked and user_input:
        # Show pending attachments indicator
        if state.pending_attachments:
            st.info(f"Sending with {len(state.pending_attachments)} attachment(s)")
        
        with st.spinner("Thinking..."):
            response = run_conversation_turn(
                client=client,
                state=state,
                user_input=user_input,
                tools_enabled=["calculate", "create_pdf", "create_docx"]
            )
        
        st.rerun()


def render_message(msg: dict):
    """Render a single message with appropriate styling."""
    role = msg["role"]
    content = msg["content"]
    
    if role == "user":
        with st.chat_message("user"):
            if isinstance(content, str):
                st.markdown(content)
            else:
                # Multi-part content (text + attachments)
                for block in content:
                    if block.get("type") == "text":
                        st.markdown(block["text"])
                    elif block.get("type") == "image":
                        st.image(f"data:{block['source']['media_type']};base64,{block['source']['data']}")
                    elif block.get("type") == "tool_result":
                        with st.expander(f"Tool Result: {block['tool_use_id'][:20]}..."):
                            st.code(block["content"])
    
    elif role == "assistant":
        with st.chat_message("assistant"):
            if isinstance(content, str):
                st.markdown(content)
            else:
                for block in content:
                    if hasattr(block, "type"):
                        if block.type == "text":
                            st.markdown(block.text)
                        elif block.type == "tool_use":
                            with st.expander(f"🔧 Tool: {block.name}"):
                                st.json(block.input)
                    elif isinstance(block, dict):
                        if block.get("type") == "text":
                            st.markdown(block["text"])
```

---

## 6. API Integration Details

### 6.1 Anthropic Messages API Request Format

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=4096,
    system="You are a helpful assistant...",
    messages=[
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
        {"role": "user", "content": [
            {"type": "text", "text": "What's in this image?"},
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "..."}}
        ]}
    ],
    tools=[
        {"type": "web_search_20250305", "name": "web_search", "max_uses": 5},
        {"name": "calculate", "description": "...", "input_schema": {...}}
    ]
)
```

### 6.2 Response Handling

```python
# Response object structure
response.id           # "msg_..."
response.type         # "message"
response.role         # "assistant"
response.content      # List of content blocks
response.model        # "claude-sonnet-4-20250514"
response.stop_reason  # "end_turn" | "tool_use" | "max_tokens"
response.usage        # {"input_tokens": ..., "output_tokens": ...}

# Content block types
# TextBlock: {"type": "text", "text": "..."}
# ToolUseBlock: {"type": "tool_use", "id": "toolu_...", "name": "calculate", "input": {...}}
```

### 6.3 Web Search Response Handling

When Claude uses the web search tool, the response includes special blocks:

```python
# Web search is handled automatically by Anthropic
# Results appear as content blocks in the response
# No tool_result needed from our side - it's a "server tool"
```

---

## 7. Implementation Phases

### Phase 1: Foundation (Day 1)
**Goal:** Basic chat working with message history

- [ ] Create project structure
- [ ] Set up `pyproject.toml` with dependencies
- [ ] Implement `core/config.py`
- [ ] Implement `core/anthropic_client.py` (basic version)
- [ ] Implement `core/state.py`
- [ ] Create minimal `app.py` with text-only chat
- [ ] Test: Send messages, see responses, history persists

### Phase 2: Document Ingestion (Day 2)
**Goal:** Upload and analyze PDF/DOCX files

- [ ] Implement `core/ingest.py` - PDF extraction
- [ ] Implement `core/ingest.py` - DOCX extraction
- [ ] Add document truncation logic
- [ ] Integrate with sidebar UI
- [ ] Implement attachment flow (pending → sent)
- [ ] Test: Upload PDF, ask questions about it

### Phase 3: Image Support (Day 2-3)
**Goal:** Upload and analyze images

- [ ] Implement image processing in `core/ingest.py`
- [ ] Add image resizing for large files
- [ ] Integrate with sidebar UI
- [ ] Display images in chat history
- [ ] Test: Upload image, ask "What's in this image?"

### Phase 4: Web Search (Day 3)
**Goal:** Enable web search capability

- [ ] Add web search tool to tools list
- [ ] Add UI toggle for enabling/disabling
- [ ] Handle web search in response display
- [ ] Test: Ask "What's the latest news about X?"

### Phase 5: Custom Tools (Day 4)
**Goal:** Calculator + document generation

- [ ] Implement `core/tools.py` - tool definitions
- [ ] Implement calculator using sympy
- [ ] Implement PDF generation using reportlab
- [ ] Implement DOCX generation using python-docx
- [ ] Implement `core/tool_loop.py`
- [ ] Add download buttons for generated files
- [ ] Test: "Calculate sqrt(144)", "Create a PDF summary of our chat"

### Phase 6: Polish (Day 5)
**Goal:** Production-ready UI and error handling

- [ ] Add streaming responses (better UX)
- [ ] Improve error handling and user feedback
- [ ] Add loading states and progress indicators
- [ ] Style improvements (custom CSS)
- [ ] Add token usage display
- [ ] Comprehensive testing
- [ ] Documentation

---

## 8. Error Handling Strategy

```python
class ChatError(Exception):
    """Base exception for chat errors."""
    pass

class APIError(ChatError):
    """Anthropic API error."""
    pass

class ToolError(ChatError):
    """Tool execution error."""
    pass

class IngestError(ChatError):
    """Document/image processing error."""
    pass

# In tool_loop.py
def run_conversation_turn(...):
    try:
        # ... main logic ...
    except anthropic.APIError as e:
        if e.status_code == 429:
            raise APIError("Rate limited. Please wait and try again.")
        elif e.status_code == 401:
            raise APIError("Invalid API key. Check your configuration.")
        else:
            raise APIError(f"API error: {e.message}")
    except Exception as e:
        raise ChatError(f"Unexpected error: {str(e)}")
```

---

## 9. Security Considerations

1. **API Key Management**
   - Store in environment variable or Streamlit secrets
   - Never commit to version control
   - Use `.env.example` as template

2. **File Upload Safety**
   - Validate file types by extension AND magic bytes
   - Limit file sizes (e.g., 10MB for docs, 5MB for images)
   - Sanitize filenames

3. **Calculator Safety**
   - Use sympy's safe parsing (no `eval()`)
   - Limit expression complexity
   - Timeout long calculations

4. **Output Directory**
   - Sanitize output filenames
   - Prevent path traversal attacks
   - Clean up old files periodically

---

## 10. Testing Checklist

### Functional Tests
- [ ] Send text message, receive response
- [ ] Multi-turn conversation maintains context
- [ ] Upload PDF, extract text correctly
- [ ] Upload DOCX, extract text correctly
- [ ] Upload image, Claude describes it
- [ ] Web search returns relevant results
- [ ] Calculator handles basic math
- [ ] Calculator handles complex expressions
- [ ] PDF generation creates valid file
- [ ] DOCX generation creates valid file
- [ ] Generated files downloadable
- [ ] Reset chat clears everything
- [ ] Clear attachments works

### Edge Cases
- [ ] Empty message handling
- [ ] Very long document (truncation)
- [ ] Very large image (resizing)
- [ ] Invalid file type rejection
- [ ] API rate limiting
- [ ] Network timeout handling
- [ ] Tool loop safety limit

---

## 11. Future Enhancements (Out of Scope for v1)

1. **Persistent Storage**: Replace in-memory state with database
2. **Authentication**: Add user accounts
3. **Conversation Management**: Save/load multiple conversations
4. **File Management**: Browse and re-attach previous uploads
5. **Streaming**: Real-time token streaming for better UX
6. **Cost Tracking**: Display token usage and estimated costs
7. **Prompt Templates**: Pre-built system prompts for different use cases
8. **Export Chat**: Export conversation as PDF/Markdown

---

## 12. Quick Start Commands

```bash
# Clone and setup
cd anthropic_chat_mock

# Install dependencies (using uv - recommended)
uv sync

# Or using pip
pip install -r requirements.txt

# Set API key
export ANTHROPIC_API_KEY="sk-ant-..."

# Run the app
streamlit run app.py

# Access at http://localhost:8501
```

---

## Appendix A: Full Tool Definitions (Copy-Paste Ready)

```python
# core/tools.py

WEB_SEARCH_TOOL = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": 5
}

CALCULATOR_TOOL = {
    "name": "calculate",
    "description": "Evaluate a mathematical expression. Supports basic arithmetic (+, -, *, /, **), functions (sqrt, sin, cos, tan, log, exp), and constants (pi, e). Examples: '2+2', 'sqrt(16)', 'sin(pi/2)', '2**10'.",
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "The mathematical expression to evaluate"
            }
        },
        "required": ["expression"]
    }
}

CREATE_PDF_TOOL = {
    "name": "create_pdf",
    "description": "Generate a PDF document. Use when user asks to create, save, or export content as PDF.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Document title (appears at top)"
            },
            "content": {
                "type": "string",
                "description": "Document body content (plain text, paragraphs separated by newlines)"
            },
            "filename": {
                "type": "string",
                "description": "Output filename without extension (e.g., 'report' becomes 'report.pdf')"
            }
        },
        "required": ["title", "content", "filename"]
    }
}

CREATE_DOCX_TOOL = {
    "name": "create_docx",
    "description": "Generate a Word document (.docx). Use when user asks to create, save, or export content as Word/DOCX.",
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Document title"
            },
            "sections": {
                "type": "array",
                "description": "Document sections",
                "items": {
                    "type": "object",
                    "properties": {
                        "heading": {"type": "string", "description": "Section heading (optional)"},
                        "content": {"type": "string", "description": "Section body text"}
                    },
                    "required": ["content"]
                }
            },
            "filename": {
                "type": "string",
                "description": "Output filename without extension"
            }
        },
        "required": ["title", "sections", "filename"]
    }
}

ALL_CUSTOM_TOOLS = [CALCULATOR_TOOL, CREATE_PDF_TOOL, CREATE_DOCX_TOOL]

def get_tools_list(web_search_enabled: bool = True) -> list[dict]:
    """Build the tools list for API request."""
    tools = ALL_CUSTOM_TOOLS.copy()
    if web_search_enabled:
        tools.insert(0, WEB_SEARCH_TOOL)
    return tools
```

---

## Appendix B: Environment Variables

```bash
# .env.example
ANTHROPIC_API_KEY=sk-ant-api03-xxxxx
```

```toml
# .streamlit/secrets.toml (alternative for Streamlit Cloud)
ANTHROPIC_API_KEY = "sk-ant-api03-xxxxx"
```

---

*Document Version: 1.0*
*Last Updated: January 2025*
*Author: System Architect*
