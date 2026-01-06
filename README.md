# 🤖 ChatBot Mock

A full-featured ChatGPT-style conversational AI application powered by the **Anthropic Claude API**. This project demonstrates how to build a complete chatbot with document processing, image analysis, web search, and custom tools.

## 🎯 Objectives

This project serves as a **reference implementation** for building AI chat applications with Claude, showcasing:

1. **Multi-turn Conversations** — Maintain context across messages using your own storage
2. **Document Understanding** — Upload and analyze PDF/DOCX files
3. **Vision Capabilities** — Analyze images using Claude's vision models
4. **Real-time Web Search** — Access current information via Anthropic's built-in search
5. **Custom Tool Integration** — Extend Claude with your own tools (calculator, document generation)
6. **Stateless Architecture** — No server-side data retention (ZDR-compliant)

## ✨ Features

### 💬 Conversational AI
- Natural multi-turn conversations with Claude
- Full message history management
- Configurable system prompts
- Model selection (Sonnet, Opus)

### 📄 Document Processing
- **Upload**: PDF and DOCX files
- **Extract**: Automatic text extraction
- **Analyze**: Ask questions about document contents
- **Privacy**: Documents processed locally, text sent to API (not raw files)

### 🖼️ Image Analysis
- Upload PNG, JPG, JPEG, WebP, GIF images
- Claude analyzes and describes image contents
- Automatic resizing for large images
- Base64 encoding for API transmission

### 🔍 Web Search
- Anthropic's native web search tool
- Toggle on/off from the UI
- Returns current, real-time information
- No external API keys required

### 🛠️ Custom Tools
| Tool | Description |
|------|-------------|
| **Calculator** | Evaluate mathematical expressions (arithmetic, algebra, trig, etc.) |
| **Create PDF** | Generate PDF documents from conversation content |
| **Create DOCX** | Generate Word documents with sections and headings |

### 🎨 User Interface
- Clean Streamlit-based UI
- Sidebar controls for settings and uploads
- Real-time chat display
- Download buttons for generated files
- No authentication required (for testing/development)

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Streamlit UI                            │
│  ┌─────────────┐  ┌──────────────────────────────────────┐  │
│  │  Sidebar    │  │           Chat Interface             │  │
│  │  - Settings │  │  - Message history                   │  │
│  │  - Uploads  │  │  - Input box                         │  │
│  │  - Toggles  │  │  - Tool call display                 │  │
│  └─────────────┘  └──────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Python Backend                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │ State Mgmt   │  │   Ingestion  │  │   Tool Loop      │   │
│  │ - Messages   │  │   - PDF      │  │   - Execute      │   │
│  │ - Attachments│  │   - DOCX     │  │   - Route        │   │
│  │              │  │   - Images   │  │   - Iterate      │   │
│  └──────────────┘  └──────────────┘  └──────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Anthropic Claude API                      │
│  - Messages API (stateless, full context each call)         │
│  - Vision models (image understanding)                      │
│  - Web search tool (built-in)                               │
│  - Custom tools (function calling)                          │
└─────────────────────────────────────────────────────────────┘
```

## 📋 Requirements

- Python 3.11+
- Anthropic API key
- Dependencies: `anthropic`, `streamlit`, `pypdf`, `python-docx`, `reportlab`, `Pillow`, `sympy`

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone <repo-url>
cd chat-mock

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set your API key
export ANTHROPIC_API_KEY="sk-ant-..."

# 4. Run the app
streamlit run app.py

# 5. Open http://localhost:8501
```

## 🔑 API Key Setup

Set your Anthropic API key using one of these methods:

```bash
# Environment variable
export ANTHROPIC_API_KEY="sk-ant-api03-xxxxx"

# Or create .streamlit/secrets.toml
ANTHROPIC_API_KEY = "sk-ant-api03-xxxxx"
```

Get your API key at [console.anthropic.com](https://console.anthropic.com/)

## 📖 How It Works

### Message Flow
1. User types a message (optionally with attachments)
2. App builds the full message history + new message
3. Sends to Claude API with enabled tools
4. If Claude requests a tool → execute locally → send result → repeat
5. Final response displayed to user

### Document Handling
- **PDF/DOCX**: Extracted to text locally, inserted as content blocks
- **Images**: Converted to base64, sent as image blocks
- **Why?**: Anthropic API doesn't accept raw files; this approach is also ZDR-compliant

### Tool Execution
Claude can request tools during conversation. The app:
1. Detects `tool_use` blocks in response
2. Executes the corresponding Python function
3. Returns `tool_result` to Claude
4. Continues until Claude provides a final answer

## 🗂️ Project Structure

```
chat-mock/
├── README.md           # This file - project overview
├── plan.md             # Detailed implementation plan
├── pyproject.toml      # Dependencies (uv/poetry)
├── requirements.txt    # Dependencies (pip)
├── app.py              # Streamlit entry point
├── core/
│   ├── config.py       # Configuration constants
│   ├── anthropic_client.py  # API wrapper
│   ├── state.py        # Conversation state
│   ├── ingest.py       # Document/image processing
│   ├── tools.py        # Tool definitions
│   └── tool_loop.py    # Tool execution loop
├── ui/
│   ├── sidebar.py      # Sidebar components
│   └── chat.py         # Chat display
└── outputs/            # Generated documents
```

## 🔒 Privacy & Data Handling

This application follows a **Zero Data Retention (ZDR)** approach:

- ✅ Documents processed locally (text extraction)
- ✅ Only extracted text sent to API (not raw files)
- ✅ Images sent as base64 (no server storage)
- ✅ In-memory state (cleared on app restart)
- ✅ No persistent storage on Anthropic's servers

## 🎯 Use Cases

- **Document Q&A**: Upload a PDF and ask questions about its contents
- **Image Analysis**: "What's in this image?" / "Extract text from this screenshot"
- **Research Assistant**: Web search + document analysis combined
- **Report Generation**: "Summarize our conversation as a PDF"
- **Calculations**: "What's the compound interest on $10,000 at 5% for 10 years?"

## 📚 Documentation

- **[plan.md](./plan.md)** — Detailed implementation plan, data models, API specs
- **[Anthropic API Docs](https://docs.anthropic.com/)** — Official Claude documentation

## 🤝 Contributing

This is a reference implementation for learning purposes. Feel free to fork and adapt for your own projects.

## 📄 License

MIT License - Use freely for personal and commercial projects.

---

Built with ❤️ using [Claude](https://anthropic.com) and [Streamlit](https://streamlit.io)
