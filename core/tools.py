"""
Tool definitions and implementations.

Defines the tools available to Claude and their execution logic.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from sympy import N, sympify
from sympy.parsing.sympy_parser import (
    implicit_multiplication,
    parse_expr,
    standard_transformations,
)

from core.config import OUTPUT_DIR, WEB_SEARCH_MAX_USES


# =============================================================================
# Tool Definitions (JSON Schema format for Anthropic API)
# =============================================================================

WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20250305",
    "name": "web_search",
    "max_uses": WEB_SEARCH_MAX_USES,
}

CALCULATOR_TOOL: dict[str, Any] = {
    "name": "calculate",
    "description": (
        "Evaluate a mathematical expression. Supports basic arithmetic (+, -, *, /, **), "
        "functions (sqrt, sin, cos, tan, log, ln, exp, abs, factorial), "
        "and constants (pi, e, E). "
        "Examples: '2+2', 'sqrt(16)', 'sin(pi/2)', '2**10', 'log(100, 10)', 'factorial(5)'."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "The mathematical expression to evaluate",
            }
        },
        "required": ["expression"],
    },
}

CREATE_PDF_TOOL: dict[str, Any] = {
    "name": "create_pdf",
    "description": (
        "Generate a PDF document with the given title and content. "
        "Use this when the user asks to create, save, export, or download content as a PDF. "
        "The content can be plain text with paragraphs separated by newlines."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "The title of the document (appears at the top)",
            },
            "content": {
                "type": "string",
                "description": "The document body content (plain text, paragraphs separated by newlines)",
            },
            "filename": {
                "type": "string",
                "description": "Output filename without extension (e.g., 'report' becomes 'report.pdf')",
            },
        },
        "required": ["title", "content", "filename"],
    },
}

CREATE_DOCX_TOOL: dict[str, Any] = {
    "name": "create_docx",
    "description": (
        "Generate a Word document (.docx) with the given title and sections. "
        "Use this when the user asks to create, save, export, or download content as a Word document. "
        "Each section can have an optional heading and body content."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "The title of the document",
            },
            "sections": {
                "type": "array",
                "description": "List of document sections",
                "items": {
                    "type": "object",
                    "properties": {
                        "heading": {
                            "type": "string",
                            "description": "Section heading (optional)",
                        },
                        "content": {
                            "type": "string",
                            "description": "Section body text",
                        },
                    },
                    "required": ["content"],
                },
            },
            "filename": {
                "type": "string",
                "description": "Output filename without extension (e.g., 'report' becomes 'report.docx')",
            },
        },
        "required": ["title", "sections", "filename"],
    },
}

# All custom tools (excluding web_search which is a server tool)
ALL_CUSTOM_TOOLS = [CALCULATOR_TOOL, CREATE_PDF_TOOL, CREATE_DOCX_TOOL]


def get_tools_list(web_search_enabled: bool = True) -> list[dict[str, Any]]:
    """
    Build the complete tools list for the API request.

    Args:
        web_search_enabled: Whether to include web search tool

    Returns:
        List of tool definitions
    """
    tools = ALL_CUSTOM_TOOLS.copy()
    if web_search_enabled:
        tools.insert(0, WEB_SEARCH_TOOL)
    return tools


# =============================================================================
# Tool Implementations
# =============================================================================


def execute_calculate(expression: str) -> dict[str, Any]:
    """
    Safely evaluate a mathematical expression using sympy.

    Args:
        expression: The math expression to evaluate

    Returns:
        Dict with 'result' or 'error' key
    """
    try:
        # Set up transformations for more natural parsing
        transformations = standard_transformations + (implicit_multiplication,)

        # Parse the expression
        expr = parse_expr(expression, transformations=transformations)

        # Evaluate numerically
        result = N(expr)

        # Format the result nicely
        result_str = str(result)

        # If it's a simple integer, show it without decimal
        if result == int(result):
            result_str = str(int(result))

        return {"result": result_str, "expression": expression}

    except Exception as e:
        return {"error": f"Could not evaluate expression: {str(e)}"}


def execute_create_pdf(title: str, content: str, filename: str) -> dict[str, Any]:
    """
    Generate a PDF document.

    Args:
        title: Document title
        content: Document body content
        filename: Output filename (without extension)

    Returns:
        Dict with 'filepath' and 'success' or 'error'
    """
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        # Ensure output directory exists
        OUTPUT_DIR.mkdir(exist_ok=True)

        # Sanitize filename
        safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
        if not safe_filename:
            safe_filename = f"document_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        filepath = OUTPUT_DIR / f"{safe_filename}.pdf"

        # Create the PDF
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=letter,
            rightMargin=inch,
            leftMargin=inch,
            topMargin=inch,
            bottomMargin=inch,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=18,
            spaceAfter=20,
        )
        body_style = ParagraphStyle(
            "CustomBody",
            parent=styles["Normal"],
            fontSize=11,
            leading=14,
            spaceAfter=12,
        )

        # Build content
        story = []

        # Add title
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 12))

        # Add paragraphs
        for paragraph in content.split("\n\n"):
            if paragraph.strip():
                # Escape special characters for reportlab
                escaped = (
                    paragraph.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )
                story.append(Paragraph(escaped, body_style))

        doc.build(story)

        return {
            "success": True,
            "filepath": str(filepath),
            "filename": f"{safe_filename}.pdf",
        }

    except Exception as e:
        return {"error": f"Failed to create PDF: {str(e)}"}


def execute_create_docx(
    title: str, sections: list[dict[str, str]], filename: str
) -> dict[str, Any]:
    """
    Generate a DOCX document.

    Args:
        title: Document title
        sections: List of dicts with 'heading' (optional) and 'content' keys
        filename: Output filename (without extension)

    Returns:
        Dict with 'filepath' and 'success' or 'error'
    """
    try:
        from docx import Document
        from docx.shared import Inches, Pt

        # Ensure output directory exists
        OUTPUT_DIR.mkdir(exist_ok=True)

        # Sanitize filename
        safe_filename = "".join(c for c in filename if c.isalnum() or c in "._- ")
        if not safe_filename:
            safe_filename = f"document_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        filepath = OUTPUT_DIR / f"{safe_filename}.docx"

        # Create the document
        doc = Document()

        # Add title
        doc.add_heading(title, level=0)

        # Add sections
        for section in sections:
            # Add section heading if present
            heading = section.get("heading")
            if heading:
                doc.add_heading(heading, level=1)

            # Add section content
            content = section.get("content", "")
            for paragraph in content.split("\n\n"):
                if paragraph.strip():
                    doc.add_paragraph(paragraph.strip())

        doc.save(str(filepath))

        return {
            "success": True,
            "filepath": str(filepath),
            "filename": f"{safe_filename}.docx",
        }

    except Exception as e:
        return {"error": f"Failed to create DOCX: {str(e)}"}


def execute_tool(tool_name: str, tool_input: dict[str, Any]) -> str:
    """
    Execute a tool and return the result as a string.

    Args:
        tool_name: Name of the tool to execute
        tool_input: Input parameters for the tool

    Returns:
        JSON string with the tool result
    """
    if tool_name == "calculate":
        result = execute_calculate(tool_input["expression"])
    elif tool_name == "create_pdf":
        result = execute_create_pdf(
            title=tool_input["title"],
            content=tool_input["content"],
            filename=tool_input["filename"],
        )
    elif tool_name == "create_docx":
        result = execute_create_docx(
            title=tool_input["title"],
            sections=tool_input["sections"],
            filename=tool_input["filename"],
        )
    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    return json.dumps(result)
