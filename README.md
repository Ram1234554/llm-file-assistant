# 📄 LLM File Assistant — Resume Analysis with Tool Use

A demonstration of **LLM function calling / tool use** using the Anthropic Claude API.
The assistant can read, list, search, and write files autonomously in response to natural-language queries.

---

## Project Structure

```
.
├── fs_tools.py              # Part A — Core file-system tool implementations
├── llm_file_assistant.py    # Part B — LLM integration & agentic loop
├── requirements.txt         # Python dependencies
├── resumes/                 # Sample resume files (10 × .txt)
│   ├── resume_alice_johnson.txt
│   ├── resume_bob_smith.txt
│   └── ...
└── output/                  # Created automatically for generated files
```

---

## Setup

### 1 — Prerequisites

- Python 3.9 or newer
- An [Anthropic API key](https://console.anthropic.com/)

### 2 — Install dependencies

```bash
pip install -r requirements.txt
```

### 3 — Set your API key

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Or create a `.env` file:

```
ANTHROPIC_API_KEY=sk-ant-...
```

Then load it before running:

```bash
python -c "from dotenv import load_dotenv; load_dotenv()"
```

---

## Usage

### Interactive mode (recommended for demos)

```bash
python llm_file_assistant.py
```

Type any natural-language command:

```
You: Read all resumes in the resumes folder
You: Find resumes mentioning Python experience
You: Create a summary file for resume_alice_johnson.txt
You: demo          ← runs all three built-in demo queries
You: quit
```

### Single query (CLI)

```bash
python llm_file_assistant.py --query "Find resumes mentioning Python"
python llm_file_assistant.py --query "Create a summary file called output/report.txt"
```

### Run all demo queries

```bash
python llm_file_assistant.py --demo
```

---

## Tool Reference (fs_tools.py)

### `read_file(filepath: str) → dict`

Reads a PDF, TXT, or DOCX file and returns extracted text + metadata.

```python
from fs_tools import read_file
result = read_file("resumes/resume_alice_johnson.txt")
print(result["content"])
print(result["size_bytes"])
```

**Returns:**

| Field | Type | Description |
|-------|------|-------------|
| `success` | bool | Whether the read succeeded |
| `content` | str | Full extracted text |
| `filename` | str | Bare filename |
| `extension` | str | `.txt` / `.pdf` / `.docx` |
| `size_bytes` | int | File size |
| `modified` | str | ISO-format last-modified timestamp |
| `error` | str\|None | Error message on failure |

---

### `list_files(directory: str, extension: str = None) → list`

Lists files in a directory with optional extension filtering.

```python
from fs_tools import list_files
pdfs = list_files("resumes", extension=".txt")
for f in pdfs:
    print(f["name"], f["size_bytes"])
```

**Each item contains:** `name`, `filepath`, `extension`, `size_bytes`, `modified`

---

### `write_file(filepath: str, content: str) → dict`

Writes text to a file, creating parent directories automatically.

```python
from fs_tools import write_file
result = write_file("output/summary.txt", "Candidate summary here...")
print(result["bytes_written"])
```

---

### `search_in_file(filepath: str, keyword: str) → dict`

Case-insensitive keyword search that returns matching lines with context.

```python
from fs_tools import search_in_file
result = search_in_file("resumes/resume_alice_johnson.txt", "Python")
for match in result["matches"]:
    print(f"Line {match['line_number']}: {match['line']}")
```

---

## How Tool Calling Works

```
User query
    │
    ▼
Claude (sees query + tool schemas)
    │
    ├─ Decides which tool(s) to call
    │
    ▼
Tool execution (fs_tools.dispatch_tool)
    │
    ▼
Tool result sent back to Claude
    │
    ├─ Claude may call more tools (loop continues)
    │
    ▼
Claude produces final text answer
```

The agentic loop in `llm_file_assistant.py` handles:
- Sending the conversation + tool schemas to the API
- Detecting `"tool_use"` stop reason
- Executing each requested tool locally
- Feeding results back as `"tool_result"` messages
- Repeating until `"end_turn"` is reached (or safety cap hit)

---

## Example Queries

| Query | Tools Used |
|-------|-----------|
| *"Read all resumes in the resumes folder"* | `list_files` → `read_file` × N |
| *"Find resumes mentioning Python"* | `list_files` → `search_in_file` × N |
| *"Create a summary for resume_john_doe.txt"* | `read_file` → `write_file` |
| *"Which candidate has the most experience?"* | `list_files` → `read_file` × N |

---

## Learning Objectives Covered

| Objective | Where |
|-----------|-------|
| Understand LLM function calling / tool use | `llm_file_assistant.py` agentic loop |
| Implement structured tool interfaces | `TOOL_SCHEMAS` in `fs_tools.py` |
| Handle file I/O programmatically | `read_file`, `write_file`, `list_files` |
| Parse and validate documents | `_extract_text()` — PDF/DOCX/TXT support |
