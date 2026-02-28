"""
fs_tools.py - Core File System Tools for LLM Tool Use Assignment

Provides read_file, list_files, write_file, and search_in_file functions
that can be used as tools by an LLM assistant.
"""

import os
import json
import datetime
from pathlib import Path
from typing import Optional


# ─────────────────────────────────────────────
# Helper: extract text from various file types
# ─────────────────────────────────────────────

def _extract_text(filepath: str) -> str:
    """Extract raw text from PDF, DOCX, or TXT files."""
    ext = Path(filepath).suffix.lower()

    if ext == ".txt":
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    elif ext == ".pdf":
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(filepath)
            return "\n".join(page.get_text() for page in doc)
        except ImportError:
            # Fallback: try reading raw bytes for simple PDFs
            with open(filepath, "rb") as f:
                raw = f.read().decode("latin-1", errors="replace")
            # Very naive extraction of readable strings
            import re
            strings = re.findall(r"[\x20-\x7e]{4,}", raw)
            return " ".join(strings)

    elif ext == ".docx":
        try:
            from docx import Document
            doc = Document(filepath)
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception as e:
            raise ValueError(f"Failed to parse DOCX: {e}")

    else:
        raise ValueError(f"Unsupported file type: '{ext}'. Supported: .pdf, .txt, .docx")


# ─────────────────────────────────────────────
# Tool 1: read_file
# ─────────────────────────────────────────────

def read_file(filepath: str) -> dict:
    """
    Read a resume file (PDF, TXT, DOCX) and return its text content + metadata.

    Args:
        filepath: Absolute or relative path to the file.

    Returns:
        {
            "success": bool,
            "filepath": str,
            "filename": str,
            "extension": str,
            "size_bytes": int,
            "modified": str (ISO datetime),
            "content": str,
            "content_length": int,
            "error": str | None
        }
    """
    result = {
        "success": False,
        "filepath": filepath,
        "filename": None,
        "extension": None,
        "size_bytes": None,
        "modified": None,
        "content": None,
        "content_length": None,
        "error": None,
    }

    try:
        p = Path(filepath)
        if not p.exists():
            raise FileNotFoundError(f"File not found: '{filepath}'")
        if not p.is_file():
            raise IsADirectoryError(f"Path is a directory, not a file: '{filepath}'")

        stat = p.stat()
        result["filename"] = p.name
        result["extension"] = p.suffix.lower()
        result["size_bytes"] = stat.st_size
        result["modified"] = datetime.datetime.fromtimestamp(stat.st_mtime).isoformat()

        content = _extract_text(filepath)
        result["content"] = content
        result["content_length"] = len(content)
        result["success"] = True

    except Exception as e:
        result["error"] = str(e)

    return result


# ─────────────────────────────────────────────
# Tool 2: list_files
# ─────────────────────────────────────────────

def list_files(directory: str, extension: Optional[str] = None) -> list:
    """
    List files in a directory, optionally filtered by extension.

    Args:
        directory: Path to the directory.
        extension: Optional filter like '.pdf', '.txt', '.docx'
                   (case-insensitive, leading dot optional).

    Returns:
        List of dicts:
        [
            {
                "name": str,
                "filepath": str,
                "extension": str,
                "size_bytes": int,
                "modified": str (ISO datetime)
            },
            ...
        ]
        Returns [{"error": str}] on failure.
    """
    try:
        d = Path(directory)
        if not d.exists():
            return [{"error": f"Directory not found: '{directory}'"}]
        if not d.is_dir():
            return [{"error": f"Path is not a directory: '{directory}'"}]

        # Normalise the extension filter
        ext_filter = None
        if extension:
            ext_filter = extension if extension.startswith(".") else f".{extension}"
            ext_filter = ext_filter.lower()

        files = []
        for item in sorted(d.iterdir()):
            if not item.is_file():
                continue
            if ext_filter and item.suffix.lower() != ext_filter:
                continue
            stat = item.stat()
            files.append({
                "name": item.name,
                "filepath": str(item.resolve()),
                "extension": item.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified": datetime.datetime.fromtimestamp(stat.st_mtime).isoformat(),
            })

        return files

    except Exception as e:
        return [{"error": str(e)}]


# ─────────────────────────────────────────────
# Tool 3: write_file
# ─────────────────────────────────────────────

def write_file(filepath: str, content: str) -> dict:
    """
    Write text content to a file, creating parent directories as needed.

    Args:
        filepath: Destination file path.
        content:  Text content to write.

    Returns:
        {
            "success": bool,
            "filepath": str,
            "bytes_written": int | None,
            "error": str | None
        }
    """
    result = {
        "success": False,
        "filepath": filepath,
        "bytes_written": None,
        "error": None,
    }

    try:
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        encoded = content.encode("utf-8")
        p.write_bytes(encoded)
        result["bytes_written"] = len(encoded)
        result["success"] = True

    except Exception as e:
        result["error"] = str(e)

    return result


# ─────────────────────────────────────────────
# Tool 4: search_in_file
# ─────────────────────────────────────────────

def search_in_file(filepath: str, keyword: str) -> dict:
    """
    Search for a keyword inside a file and return matching lines with context.

    Args:
        filepath: Path to the file to search.
        keyword:  Case-insensitive search term.

    Returns:
        {
            "success": bool,
            "filepath": str,
            "keyword": str,
            "total_matches": int,
            "matches": [
                {
                    "line_number": int,
                    "line": str,
                    "context_before": str,
                    "context_after": str
                },
                ...
            ],
            "error": str | None
        }
    """
    result = {
        "success": False,
        "filepath": filepath,
        "keyword": keyword,
        "total_matches": 0,
        "matches": [],
        "error": None,
    }

    CONTEXT_LINES = 1  # lines of context before/after each match

    try:
        read_result = read_file(filepath)
        if not read_result["success"]:
            raise ValueError(read_result["error"])

        lines = read_result["content"].splitlines()
        kw_lower = keyword.lower()

        for i, line in enumerate(lines):
            if kw_lower in line.lower():
                before = lines[max(0, i - CONTEXT_LINES):i]
                after  = lines[i + 1: i + 1 + CONTEXT_LINES]
                result["matches"].append({
                    "line_number": i + 1,
                    "line": line.strip(),
                    "context_before": " | ".join(l.strip() for l in before),
                    "context_after":  " | ".join(l.strip() for l in after),
                })

        result["total_matches"] = len(result["matches"])
        result["success"] = True

    except Exception as e:
        result["error"] = str(e)

    return result


# ─────────────────────────────────────────────
# Schema definitions for LLM tool-calling
# ─────────────────────────────────────────────

TOOL_SCHEMAS = [
    {
        "name": "read_file",
        "description": (
            "Read a resume or document file (PDF, TXT, DOCX). "
            "Extracts and returns the full text content along with file metadata."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Absolute or relative path to the file to read."
                }
            },
            "required": ["filepath"]
        }
    },
    {
        "name": "list_files",
        "description": (
            "List all files in a directory. "
            "Optionally filter by extension (e.g. '.pdf', '.txt', '.docx')."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Path to the directory to list."
                },
                "extension": {
                    "type": "string",
                    "description": "Optional file extension filter, e.g. '.pdf' or 'txt'."
                }
            },
            "required": ["directory"]
        }
    },
    {
        "name": "write_file",
        "description": (
            "Write text content to a file. "
            "Creates any missing parent directories automatically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Destination file path (e.g. 'output/summary.txt')."
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write into the file."
                }
            },
            "required": ["filepath", "content"]
        }
    },
    {
        "name": "search_in_file",
        "description": (
            "Search for a keyword inside a file. "
            "Returns matching lines with one line of surrounding context. "
            "Case-insensitive."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filepath": {
                    "type": "string",
                    "description": "Path to the file to search."
                },
                "keyword": {
                    "type": "string",
                    "description": "Keyword or phrase to search for (case-insensitive)."
                }
            },
            "required": ["filepath", "keyword"]
        }
    }
]


# ─────────────────────────────────────────────
# Tool dispatcher (used by llm_file_assistant)
# ─────────────────────────────────────────────

def dispatch_tool(tool_name: str, tool_input: dict):
    """Execute a tool by name with the given inputs."""
    tools = {
        "read_file":       lambda i: read_file(**i),
        "list_files":      lambda i: list_files(**i),
        "write_file":      lambda i: write_file(**i),
        "search_in_file":  lambda i: search_in_file(**i),
    }
    if tool_name not in tools:
        return {"error": f"Unknown tool: '{tool_name}'"}
    return tools[tool_name](tool_input)
