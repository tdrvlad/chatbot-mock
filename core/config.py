"""
Configuration management for ChatBot Mock.

Loads settings from environment variables and provides application constants.
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass(frozen=True)
class Config:
    """Application configuration loaded from environment."""

    anthropic_api_key: str

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY environment variable is required. "
                "Copy env.template to .env and add your API key."
            )
        return cls(anthropic_api_key=api_key)


# Application constants
PROJECT_ROOT = Path(__file__).parent.parent
OUTPUT_DIR = PROJECT_ROOT / "outputs"

# Document processing limits
MAX_DOCUMENT_CHARS = 100_000  # Truncate documents beyond this length
MAX_IMAGE_DIMENSION = 1568  # Resize images larger than this (Anthropic recommendation)
MAX_IMAGE_SIZE_MB = 5  # Maximum image file size

# Supported file types
SUPPORTED_DOC_TYPES = {".pdf", ".docx"}
SUPPORTED_IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# Available models
MODELS = {
    "claude-sonnet-4-20250514": "Claude Sonnet 4 (Recommended)",
    "claude-opus-4-20250514": "Claude Opus 4 (Most Capable)",
}

DEFAULT_MODEL = "claude-sonnet-4-20250514"

# Default system prompt
DEFAULT_SYSTEM_PROMPT = """You are a helpful AI assistant. You can:
- Answer questions and have conversations
- Search the web for current information (when enabled)
- Analyze documents and images that users upload
- Perform calculations using the calculator tool
- Generate PDF and DOCX documents when requested

Be concise, accurate, and helpful. When users upload documents or images, analyze them thoroughly before responding."""

# Tool configuration
MAX_TOOL_LOOP_ITERATIONS = 10  # Safety limit for tool execution loop
WEB_SEARCH_MAX_USES = 5  # Maximum web searches per turn
