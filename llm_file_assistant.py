"""
llm_file_assistant.py - LLM File Assistant using Groq (FREE)
Uses context-injection approach — tools run locally, results fed to LLM as text.
This avoids Groq's broken tool-calling API entirely.

Get your FREE API key at: https://console.groq.com

Usage:
    python llm_file_assistant.py
    python llm_file_assistant.py --query "Find resumes mentioning Python"
    python llm_file_assistant.py --demo
"""

import os
import re
import json
import argparse
from groq import Groq
from fs_tools import read_file, list_files, write_file, search_in_file


RESUMES_DIR = "resumes"
MODEL       = "llama-3.3-70b-versatile"


# ─────────────────────────────────────────────────────────────────────────────
# Intent detection — figure out what the user wants without tool calling API
# ─────────────────────────────────────────────────────────────────────────────

def detect_intent(query: str) -> dict:
    """Simple keyword-based intent detection."""
    q = query.lower()

    # Search for keyword across resumes
    if any(w in q for w in ["mention", "mentioning", "find", "search", "contain", "have", "with"]):
        # Extract the keyword they want to search for
        # e.g. "find resumes mentioning Python" → keyword = Python
        words = query.split()
        stopwords = {"find","search","resumes","resume","mentioning","mention",
                     "containing","contain","with","that","have","having","for","all","in","the"}
        keywords = [w for w in words if w.lower() not in stopwords and len(w) > 2]
        keyword = keywords[-1] if keywords else None
        return {"intent": "search", "keyword": keyword}

    # Read / overview all resumes
    if any(w in q for w in ["read", "overview", "summarise", "summarize", "list", "show", "all"]):
        return {"intent": "read_all"}

    # Create summary file for a specific resume
    if any(w in q for w in ["create", "save", "write", "summary file", "output"]):
        # Try to extract a filename
        match = re.search(r'(resume_\S+\.(?:pdf|txt|docx))', query, re.IGNORECASE)
        filename = match.group(1) if match else None
        out_match = re.search(r'(output/\S+)', query, re.IGNORECASE)
        outfile = out_match.group(1) if out_match else "output/summary.txt"
        return {"intent": "create_summary", "filename": filename, "outfile": outfile}

    return {"intent": "general"}


# ─────────────────────────────────────────────────────────────────────────────
# Tool execution — runs tools and builds a context string for the LLM
# ─────────────────────────────────────────────────────────────────────────────

def execute_tools(intent: dict) -> str:
    """Run the appropriate tools and return results as a text context block."""

    files = list_files(RESUMES_DIR)
    if not files or "error" in files[0]:
        return f"Error: Could not list files in '{RESUMES_DIR}/' directory."

    file_paths = [f["filepath"] for f in files]
    context_parts = [f"Available resume files ({len(file_paths)} total):"]
    for fp in file_paths:
        context_parts.append(f"  - {fp}")
    context_parts.append("")

    # ── Search for keyword ───────────────────────────────────────────────────
    if intent["intent"] == "search" and intent.get("keyword"):
        keyword = intent["keyword"]
        context_parts.append(f"Search results for keyword '{keyword}':\n")
        found = []

        for fp in file_paths:
            result = search_in_file(fp, keyword)
            name   = os.path.basename(fp)
            if result["success"] and result["total_matches"] > 0:
                found.append(name)
                context_parts.append(f"✅ {name} — {result['total_matches']} match(es):")
                for m in result["matches"][:3]:  # show up to 3 matches
                    context_parts.append(f"   Line {m['line_number']}: {m['line']}")
                context_parts.append("")
            else:
                context_parts.append(f"❌ {name} — no matches")

        context_parts.append(f"\nSummary: {len(found)} resume(s) mention '{keyword}': {', '.join(found) if found else 'none'}")

    # ── Read all resumes ─────────────────────────────────────────────────────
    elif intent["intent"] == "read_all":
        context_parts.append("Resume contents:\n")
        for fp in file_paths:
            result = read_file(fp)
            name   = os.path.basename(fp)
            if result["success"]:
                # Truncate long resumes
                content = result["content"][:800]
                context_parts.append(f"--- {name} ---")
                context_parts.append(content)
                context_parts.append("")
            else:
                context_parts.append(f"--- {name} --- ERROR: {result['error']}\n")

    # ── Create summary file ──────────────────────────────────────────────────
    elif intent["intent"] == "create_summary":
        outfile  = intent.get("outfile", "output/summary.txt")
        filename = intent.get("filename")

        # Find the target file
        target = None
        if filename:
            for fp in file_paths:
                if filename.lower() in fp.lower():
                    target = fp
                    break

        if target:
            result = read_file(target)
            if result["success"]:
                context_parts.append(f"Content of {os.path.basename(target)}:\n")
                context_parts.append(result["content"])
            else:
                context_parts.append(f"Error reading {target}: {result['error']}")
        else:
            # Summarise all
            context_parts.append("Content of all resumes:\n")
            for fp in file_paths:
                result = read_file(fp)
                if result["success"]:
                    context_parts.append(f"--- {os.path.basename(fp)} ---")
                    context_parts.append(result["content"][:600])
                    context_parts.append("")

        context_parts.append(f"\n[The final summary should be saved to: {outfile}]")

    # ── General query — just provide file list ───────────────────────────────
    else:
        context_parts.append("Resume contents:\n")
        for fp in file_paths[:5]:  # limit to first 5 for general queries
            result = read_file(fp)
            if result["success"]:
                context_parts.append(f"--- {os.path.basename(fp)} ---")
                context_parts.append(result["content"][:500])
                context_parts.append("")

    return "\n".join(context_parts)


# ─────────────────────────────────────────────────────────────────────────────
# Save output if needed
# ─────────────────────────────────────────────────────────────────────────────

def maybe_save_output(intent: dict, llm_answer: str, verbose: bool):
    """If intent was to create a file, save the LLM's answer."""
    if intent["intent"] == "create_summary":
        outfile = intent.get("outfile", "output/summary.txt")
        result  = write_file(outfile, llm_answer)
        if result["success"] and verbose:
            print(f"\n  💾 Saved to: {outfile} ({result['bytes_written']} bytes)\n")


# ─────────────────────────────────────────────────────────────────────────────
# Core assistant function
# ─────────────────────────────────────────────────────────────────────────────

def run_assistant(user_query: str, verbose: bool = True) -> str:
    """
    1. Detect what tools are needed from the user query
    2. Run those tools locally and collect results
    3. Send results + query to Groq as plain text context
    4. Return the LLM's final answer
    """

    client = Groq(api_key=os.environ["GROQ_API_KEY"])

    print(f"\n{'='*60}")
    print(f"User: {user_query}")
    print(f"{'='*60}\n")

    # Step 1 — Detect intent
    intent = detect_intent(user_query)
    if verbose:
        print(f"  🧠 Intent detected: {intent}\n")

    # Step 2 — Run tools and build context
    if verbose:
        print("  🔧 Running tools...\n")
    tool_context = execute_tools(intent)

    if verbose:
        preview = tool_context[:400] + " …" if len(tool_context) > 400 else tool_context
        print(f"  📄 Tool results (preview):\n{preview}\n")

    # Step 3 — Ask Groq to generate a nice answer using the real data
    system_msg = (
        "You are a resume analysis assistant. "
        "The user asked a question and real data has already been retrieved from the files. "
        "Use ONLY the provided data to answer. Do not make anything up. "
        "Be concise, accurate, and well structured."
    )

    user_msg = (
        f"User question: {user_query}\n\n"
        f"Data retrieved from files:\n{tool_context}\n\n"
        f"Please provide a clear, structured answer based on this data."
    )

    response = client.chat.completions.create(
        model      = MODEL,
        messages   = [
            {"role": "system", "content": system_msg},
            {"role": "user",   "content": user_msg},
        ],
        max_tokens = 1024,
    )

    final_text = response.choices[0].message.content or ""
    print(f"\nAssistant: {final_text}\n")

    # Step 4 — Save to file if needed
    maybe_save_output(intent, final_text, verbose)

    return final_text


# ─────────────────────────────────────────────────────────────────────────────
# Demo queries
# ─────────────────────────────────────────────────────────────────────────────

DEMO_QUERIES = [
    "Read all resumes in the resumes folder and give me a brief overview of each candidate.",
    "Find all resumes that mention Python experience.",
    "Create a summary file called output/top_candidates.txt listing candidates with more than 3 years of experience.",
]

def run_demo():
    for query in DEMO_QUERIES:
        run_assistant(query)
        print("\n" + "─" * 60 + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# Interactive REPL
# ─────────────────────────────────────────────────────────────────────────────

def interactive_mode():
    print("Resume Assistant (Groq) — type 'quit' to exit, 'demo' to run demos.\n")
    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break
        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if query.lower() == "demo":
            run_demo()
        else:
            run_assistant(query)


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LLM File Assistant (Groq)")
    parser.add_argument("--query", "-q", type=str, help="Single query to run")
    parser.add_argument("--demo",  "-d", action="store_true", help="Run all demo queries")
    args = parser.parse_args()

    if not os.environ.get("GROQ_API_KEY"):
        print("ERROR: GROQ_API_KEY not set.")
        print()
        print("  1. Get FREE key: https://console.groq.com")
        print("  2. Windows:   set GROQ_API_KEY=your-key-here")
        print("     Mac/Linux: export GROQ_API_KEY=your-key-here")
        raise SystemExit(1)

    if args.query:
        run_assistant(args.query)
    elif args.demo:
        run_demo()
    else:
        interactive_mode()
