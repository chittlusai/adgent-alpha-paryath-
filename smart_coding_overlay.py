"""
Smart Coding Assistant — Persistent AI Overlay for Agent Prayath.

Provides an always-on-top, semi-transparent, draggable, resizable floating AI
assistant with automatic interval screenshot capture, local image fingerprinting,
change detection (Scenarios A/B/C/D), multi-language code generation & review,
and strict privacy / assessment compliance controls.
"""

from __future__ import annotations

import ast
import ctypes
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
import webbrowser
from collections import OrderedDict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Callable

import customtkinter as ctk
import tkinter as tk
from PIL import Image, ImageChops, ImageDraw, ImageGrab
from pynput import keyboard as pynput_keyboard, mouse as pynput_mouse

if os.name == "nt":
    from ctypes import wintypes

# ── Theme Tokens (Aligned with Agent Prayath) ─────────────────────────────────
BG_COLOR = "#040806"
SURFACE_COLOR = "#09110d"
CARD_COLOR = "#0e1a13"
BORDER_COLOR = "#134d25"
BORDER_ACTIVE = "#00ff66"
ACCENT_GREEN = "#00ff66"
ACCENT_DARK = "#0b7a36"
ACCENT_CYAN = "#00e5ff"
ACCENT_WARN = "#ffbb33"
ACCENT_DANGER = "#ff3b5c"
TEXT_PRIMARY = "#e6f4ea"
TEXT_MUTED = "#7fa88e"

SUPPORTED_LANGUAGES = ["Auto-Detect", "Python", "C", "C++", "Java", "JavaScript", "SQL"]
CONCRETE_LANGUAGES = ["Python", "C", "C++", "Java", "JavaScript", "SQL"]
CAPTURE_INTERVAL_OPTIONS = ["3s", "5s", "10s", "15s", "20s", "33s", "45s", "60s"]

DEFAULT_AI_PROVIDER_LINKS: list[tuple[str, str, str]] = [
    ("nvidia", "🟢 NVIDIA (~40 RPM)", "https://build.nvidia.com/explore/discover"),
    ("groq", "⚡ Groq (1k/day)", "https://console.groq.com/keys"),
    ("gemini", "✨ Gemini (AI Studio)", "https://aistudio.google.com/app/apikey"),
    ("openrouter", "🌐 OpenRouter", "https://openrouter.ai/keys"),
]

DEFAULT_AI_MODEL_CHOICES: list[str] = [
    "Auto-Best (Recommended)",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "poolside/laguna-xs-2.1",
    "minimaxai/minimax-m3.1-flash",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "gemini-2.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite-preview",
    "google/gemini-2.5-flash",
    "qwen/qwen-2.5-coder-32b-instruct",
    "deepseek/deepseek-chat",
    "openai/gpt-4o-mini",
    "nvidia/nemotron-3.5-super-vl:free",
]
DEFAULT_CAPTURE_INTERVAL_SECONDS = 33
HOLD_SHORTCUT_SECONDS = 2.0
DEFAULT_SHORTCUT_PRESET = "alt_digits"

SHORTCUT_PRESETS: dict[str, dict[str, Any]] = {
    "alt_digits": {
        "label": "Alt + 1..5, Alt+7 (Code), Alt+8 (MCQ)",
        "reanalyze": (("alt", "1"), 0.0, "Alt+1"),
        "toggle_hide": (("alt", "2"), 0.0, "Alt+2"),
        "toggle_lock": (("alt", "3"), 0.0, "Alt+3"),
        "toggle_ghost": (("alt", "4"), 0.0, "Alt+4"),
        "type_code": (("alt", "5"), 0.0, "Alt+5"),
        "switch_code": (("alt", "7"), 0.0, "Alt+7"),
        "solve_mcq": (("alt", "8"), 0.0, "Alt+8"),
    },
    "alt_letters": {
        "label": "Alt + A/H/L/G/T, Alt+7/8",
        "reanalyze": (("alt", "a"), 0.0, "Alt+A"),
        "toggle_hide": (("alt", "h"), 0.0, "Alt+H"),
        "toggle_lock": (("alt", "l"), 0.0, "Alt+L"),
        "toggle_ghost": (("alt", "g"), 0.0, "Alt+G"),
        "type_code": (("alt", "t"), 0.0, "Alt+T"),
        "switch_code": (("alt", "7"), 0.0, "Alt+7"),
        "solve_mcq": (("alt", "8"), 0.0, "Alt+8"),
    },
    "ctrl_alt_digits": {
        "label": "Ctrl+Alt + 1..5, Alt+7/8",
        "reanalyze": (("ctrl", "alt", "1"), 0.0, "Ctrl+Alt+1"),
        "toggle_hide": (("ctrl", "alt", "2"), 0.0, "Ctrl+Alt+2"),
        "toggle_lock": (("ctrl", "alt", "3"), 0.0, "Ctrl+Alt+3"),
        "toggle_ghost": (("ctrl", "alt", "4"), 0.0, "Ctrl+Alt+4"),
        "type_code": (("ctrl", "alt", "5"), 0.0, "Ctrl+Alt+5"),
        "switch_code": (("alt", "7"), 0.0, "Alt+7"),
        "solve_mcq": (("alt", "8"), 0.0, "Alt+8"),
    },
    "arrows_2s": {
        "label": "Arrows(2s)+Shift+Space, Alt+7/8",
        "reanalyze": (("up", "down"), HOLD_SHORTCUT_SECONDS, "Up+Down 2s"),
        "toggle_hide": (("left", "right"), HOLD_SHORTCUT_SECONDS, "Left+Right 2s"),
        "toggle_lock": (("shift", "space"), 0.0, "Shift+Space"),
        "toggle_ghost": (("alt", "4"), 0.0, "Alt+4"),
        "type_code": (("alt", "5"), 0.0, "Alt+5"),
        "switch_code": (("alt", "7"), 0.0, "Alt+7"),
        "solve_mcq": (("alt", "8"), 0.0, "Alt+8"),
    },
}

GEMINI_QUOTA_PRESETS: dict[str, tuple[str, int | None, int | None]] = {
    "auto": ("Auto-Detect (Headers / 429 / Auth)", None, None),
    "nvidia_free": ("NVIDIA NIM Free (~40/min • Unlimited/day)", 40, None),
    "groq_free": ("GroqCloud Free (1,000/day • 30/min)", 30, 1000),
    "gemini_free_20": ("Gemini Free Lite (20/day • 10/min)", 10, 20),
    "gemini_free_250": ("Gemini Free Standard (250/day • 10/min)", 10, 250),
    "gemini_free_500": ("Gemini Free High (500/day • 15/min)", 15, 500),
    "gemini_tier1": ("Gemini Paid Tier 1 (10,000/day • 1,000/min)", 1000, 10000),
}

WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011
GA_ROOT = 2
GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
HWND_TOPMOST = -1
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SPI_GETWORKAREA = 0x0030
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14


# ── Data Models ───────────────────────────────────────────────────────────────

@dataclass
class ScreenshotFingerprint:
    """Compact in-memory visual signature of a screenshot (no raw image stored)."""
    sha256_thumb: str
    dhash: int
    grid_64: bytes
    cell_means: tuple[float, ...]
    is_uniform: bool
    size: tuple[int, int]
    created_at: float


@dataclass
class VisualDiffResult:
    """Outcome of comparing two local screenshot fingerprints."""
    change_level: str  # "NONE", "MINOR_EDIT", "MAJOR_CHANGE"
    dhash_distance: int
    mean_abs_diff: float
    changed_pixel_ratio: float
    changed_cells: int
    reason: str


@dataclass
class ExtractedQuestionContext:
    """Structured problem and editor context extracted from a screenshot."""
    has_programming_question: bool
    question_title: str = ""
    problem_statement: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: str = ""
    sample_test_cases: list[dict[str, str]] = field(default_factory=list)
    detected_language: str = "Unknown"
    existing_code: str = ""
    visible_errors: str = ""
    io_style: str = "unknown"
    context_summary: str = ""
    expected_time_complexity: str = ""
    edge_cases: list[str] = field(default_factory=list)
    is_complete_question: bool = True
    missing_details: str = ""


@dataclass
class GeneratedSolution:
    """Complete generated solution payload for a coding problem."""
    language: str
    code: str
    io_handling: str = ""
    time_complexity: str = "N/A"
    space_complexity: str = "N/A"
    edge_cases: list[str] = field(default_factory=list)
    explanation: str = ""
    sample_validation: list[dict[str, Any]] = field(default_factory=list)
    syntax_valid: bool = True
    syntax_message: str = "Syntax verified"
    local_test_summary: str = ""


@dataclass
class CodeChangeAnalysis:
    """Targeted analysis of user edits to existing code on the same problem."""
    status: str  # "CORRECT", "BUGS_FOUND", "INCOMPLETE", "SUBOPTIMAL"
    summary: str = ""
    issues: list[str] = field(default_factory=list)
    corrections: str = ""
    corrected_code: str = ""
    sample_validation: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class WindowInfo:
    """Metadata for a selectable desktop application window."""
    hwnd: int
    title: str
    process_name: str
    bbox: tuple[int, int, int, int]

    @property
    def label(self) -> str:
        short_title = self.title if len(self.title) <= 46 else self.title[:43] + "..."
        return f"{short_title} [{self.process_name}]"


@dataclass
class ComplianceStatus:
    """Result of assessment-platform compliance check."""
    allowed: bool
    reason: str = ""
    detected_app: str = ""


@dataclass
class McqAnswerItem:
    """Single solved MCQ item containing both option letter and option name."""
    question_number: str = "1"
    question_text: str = ""
    correct_option_letter: str = ""
    correct_option_name: str = ""
    all_options: list[str] = field(default_factory=list)
    explanation: str = ""

    def formatted_option(self) -> str:
        letter = re.sub(r"[^A-Za-z0-9]", "", str(self.correct_option_letter or "")).upper()[:2]
        name = str(self.correct_option_name or "").strip()
        if name and letter:
            # Strip duplicate leading "B) " / "B. " / "Option B:" before formatting cleanly
            cleaned = re.sub(
                rf"^(?:option\s*)?{re.escape(letter)}[\)\].:\-\s]+",
                "",
                name,
                flags=re.IGNORECASE,
            ).strip()
            if not cleaned:
                return f"{letter})"
            return f"{letter}) {cleaned}"
        if letter and self.all_options:
            for opt in self.all_options:
                opt_s = str(opt or "").strip()
                m = re.match(rf"^(?:option\s*)?{re.escape(letter)}[\)\].:\-\s]+(.+)$", opt_s, flags=re.IGNORECASE)
                if m:
                    return f"{letter}) {m.group(1).strip()}"
            return letter
        return name or letter or "N/A"


@dataclass
class McqAnalysisResult:
    """Structured MCQ analysis output for display in overlay editor & copy/type helpers."""
    has_mcq_question: bool
    items: list[McqAnswerItem] = field(default_factory=list)
    headline_answer: str = ""
    editor_text: str = ""
    timing_summary: str = ""


@dataclass
class AnalysisOutcome:
    """Result produced by one cycle of CodingSessionEngine."""
    scenario: str
    question: ExtractedQuestionContext | None = None
    solution: GeneratedSolution | None = None
    change_analysis: CodeChangeAnalysis | None = None
    effective_language: str = "Python"
    api_calls_made: int = 0
    from_cache: bool = False
    status_message: str = ""
    error_message: str = ""
    timing_summary: str = ""


class SessionCache:
    """Temporary in-memory cache for the active coding session."""

    def __init__(self):
        self.prev_fingerprint: ScreenshotFingerprint | None = None
        self.prev_question: ExtractedQuestionContext | None = None
        self.prev_question_key: str = ""
        self.prev_code: str = ""
        self.prev_code_norm: str = ""
        self.prev_solution: GeneratedSolution | None = None
        self.prev_language: str = ""
        self.last_change_analysis: CodeChangeAnalysis | None = None
        self.last_mcq_result: McqAnalysisResult | None = None

    def reset_question_context(self):
        """Clear current question, code, and solution while leaving fingerprint intact."""
        self.prev_question = None
        self.prev_question_key = ""
        self.prev_code = ""
        self.prev_code_norm = ""
        self.prev_solution = None
        self.prev_language = ""
        self.last_change_analysis = None

    def clear_all(self):
        """Clear all temporary session state from memory."""
        self.prev_fingerprint = None
        self.last_mcq_result = None
        self.reset_question_context()


class AnswerCache:
    """Bounded in-memory LRU cache for previously generated solutions and reviews."""

    def __init__(self, max_entries: int = 32):
        self.max_entries = max_entries
        self._solutions: OrderedDict[tuple[str, str], GeneratedSolution] = OrderedDict()
        self._reviews: OrderedDict[tuple[str, str, str], CodeChangeAnalysis] = OrderedDict()

    def get_solution(self, question_key: str, language: str) -> GeneratedSolution | None:
        key = (question_key, language)
        val = self._solutions.get(key)
        if val is not None:
            self._solutions.move_to_end(key)
        return val

    def put_solution(self, question_key: str, language: str, solution: GeneratedSolution):
        if not question_key:
            return
        key = (question_key, language)
        self._solutions[key] = solution
        self._solutions.move_to_end(key)
        while len(self._solutions) > self.max_entries:
            self._solutions.popitem(last=False)

    def get_review(self, question_key: str, language: str, code_hash: str) -> CodeChangeAnalysis | None:
        key = (question_key, language, code_hash)
        val = self._reviews.get(key)
        if val is not None:
            self._reviews.move_to_end(key)
        return val

    def put_review(self, question_key: str, language: str, code_hash: str, analysis: CodeChangeAnalysis):
        if not question_key:
            return
        key = (question_key, language, code_hash)
        self._reviews[key] = analysis
        self._reviews.move_to_end(key)
        while len(self._reviews) > self.max_entries:
            self._reviews.popitem(last=False)

    def clear(self):
        self._solutions.clear()
        self._reviews.clear()


# ── Local Image Processing & Normalization Utilities ──────────────────────────

def normalize_language(raw_lang: str | None, fallback: str = "Python") -> str:
    """Normalize arbitrary language labels to one of the supported coding languages."""
    val = str(raw_lang or "").strip().lower()
    if not val or val in ("unknown", "auto", "auto-detect"):
        return fallback
    mapping = {
        "python": "Python",
        "python3": "Python",
        "python 3": "Python",
        "py": "Python",
        "py3": "Python",
        "c": "C",
        "c99": "C",
        "c11": "C",
        "gcc": "C",
        "c++": "C++",
        "cpp": "C++",
        "c++17": "C++",
        "c++20": "C++",
        "g++": "C++",
        "java": "Java",
        "java 8": "Java",
        "java 17": "Java",
        "javascript": "JavaScript",
        "js": "JavaScript",
        "node": "JavaScript",
        "nodejs": "JavaScript",
        "node.js": "JavaScript",
        "ecmascript": "JavaScript",
        "sql": "SQL",
        "mysql": "SQL",
        "postgresql": "SQL",
        "postgres": "SQL",
        "sqlite": "SQL",
        "tsql": "SQL",
        "oracle": "SQL",
    }
    if val in mapping:
        return mapping[val]
    for token, canonical in mapping.items():
        if token in val and not (token == "c" and ("c++" in val or "javascript" in val)):
            return canonical
    return fallback


def normalize_code(code: str | None) -> str:
    """Normalize code text for reliable comparison across OCR/extraction runs."""
    if not code:
        return ""
    lines = [line.rstrip() for line in str(code).replace("\r\n", "\n").splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def _strip_python_comments_and_docstrings(code: str) -> str:
    """Remove Python # comments and standalone docstrings while preserving string literals."""
    text = str(code or "").replace("\r\n", "\n")
    if not text.strip():
        return ""

    # Step 1: Strip standalone module/class/function docstrings when safe
    try:
        tree = ast.parse(text)
        lines = text.splitlines(keepends=True)
        doc_ranges: list[tuple[int, int, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                body = getattr(node, "body", None) or []
                if body and isinstance(body[0], ast.Expr):
                    val = body[0].value
                    if isinstance(val, ast.Constant) and isinstance(val.value, str):
                        sline = body[0].lineno
                        eline = getattr(body[0], "end_lineno", sline)
                        # If the docstring is the sole statement inside a block, keep `pass`
                        if len(body) == 1 and not isinstance(node, ast.Module):
                            indent = " " * body[0].col_offset
                            doc_ranges.append((sline, eline, f"{indent}pass\n"))
                        else:
                            doc_ranges.append((sline, eline, ""))
        if doc_ranges:
            for sline, eline, repl in sorted(doc_ranges, key=lambda x: x[0], reverse=True):
                if 1 <= sline <= eline <= len(lines):
                    lines[sline - 1 : eline] = [repl] if repl else []
            text = "".join(lines)
    except Exception:
        pass

    # Step 2: Remove # comments using Python's tokenizer so strings are untouched
    lines_list = text.splitlines(keepends=True)
    comment_spans: list[tuple[int, int, int, int]] = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                comment_spans.append((tok.start[0], tok.start[1], tok.end[0], tok.end[1]))
    except Exception:
        comment_spans = []

    if comment_spans:
        for srow, scol, erow, ecol in reversed(comment_spans):
            if srow == erow and 1 <= srow <= len(lines_list):
                line = lines_list[srow - 1]
                nl = "\n" if line.endswith("\n") else ""
                before = line[:scol].rstrip()
                after = line[ecol:].rstrip("\r\n")
                if not before and not after:
                    lines_list[srow - 1] = ""
                else:
                    lines_list[srow - 1] = f"{before}{after}{nl}"
        text = "".join(lines_list)

    return _clean_code_blank_lines(text)


def _strip_clike_or_sql_comments(code: str, sql_mode: bool = False, js_mode: bool = False) -> str:
    """Strip //, /*...*/, or SQL -- comments outside string/char/template literals."""
    text = str(code or "").replace("\r\n", "\n")
    out: list[str] = []
    n = len(text)
    i = 0
    state = "NORMAL"

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if state == "NORMAL":
            if not sql_mode and ch == '"':
                state = "DOUBLE"
                out.append(ch)
                i += 1
            elif sql_mode and ch == '"':
                state = "DOUBLE_SQL"
                out.append(ch)
                i += 1
            elif ch == "'":
                state = "SINGLE"
                out.append(ch)
                i += 1
            elif js_mode and ch == "`":
                state = "TEMPLATE"
                out.append(ch)
                i += 1
            elif not sql_mode and ch == "/" and nxt == "/":
                i += 2
                while i < n and text[i] != "\n":
                    i += 1
            elif sql_mode and ch == "-" and nxt == "-":
                i += 2
                while i < n and text[i] != "\n":
                    i += 1
            elif ch == "/" and nxt == "*":
                i += 2
                had_nl = False
                while i < n and not (text[i] == "*" and (i + 1 < n and text[i + 1] == "/")):
                    if text[i] == "\n":
                        had_nl = True
                    i += 1
                i += 2  # skip */
                if had_nl:
                    out.append("\n")
                elif out and (out[-1].isalnum() or out[-1] == "_") and i < n and (text[i].isalnum() or text[i] == "_"):
                    out.append(" ")
            else:
                out.append(ch)
                i += 1

        elif state == "DOUBLE":
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
            else:
                if ch == '"':
                    state = "NORMAL"
                i += 1

        elif state == "DOUBLE_SQL":
            out.append(ch)
            if ch == '"' and nxt == '"':
                out.append(nxt)
                i += 2
            else:
                if ch == '"':
                    state = "NORMAL"
                i += 1

        elif state == "SINGLE":
            out.append(ch)
            if sql_mode and ch == "'" and nxt == "'":
                out.append(nxt)
                i += 2
            elif not sql_mode and ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
            else:
                if ch == "'":
                    state = "NORMAL"
                i += 1

        elif state == "TEMPLATE":
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
            else:
                if ch == "`":
                    state = "NORMAL"
                i += 1

    return _clean_code_blank_lines("".join(out))


def _clean_code_blank_lines(text: str) -> str:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").splitlines()]
    cleaned: list[str] = []
    blank_run = 0
    for ln in lines:
        if not ln.strip():
            blank_run += 1
            if blank_run <= 1 and cleaned:
                cleaned.append("")
        else:
            blank_run = 0
            cleaned.append(ln)
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()
    return "\n".join(cleaned)


def strip_comments_and_noncode(code: str, language: str = "Python") -> str:
    """Return strictly executable code with markdown fences, comments, and explanations removed."""
    text = (code or "").strip()
    match = re.search(r"```(?:[a-zA-Z0-9_+\-#]*\n)?([\s\S]*?)```", text)
    if match:
        text = match.group(1).strip()
    if not text:
        return ""
    lang = normalize_language(language, fallback="Python")
    if lang == "Python":
        return _strip_python_comments_and_docstrings(text)
    if lang == "SQL":
        return _strip_clike_or_sql_comments(text, sql_mode=True, js_mode=False)
    if lang == "JavaScript":
        return _strip_clike_or_sql_comments(text, sql_mode=False, js_mode=True)
    return _strip_clike_or_sql_comments(text, sql_mode=False, js_mode=False)


def validate_question_completeness(ctx: ExtractedQuestionContext) -> tuple[bool, str]:
    """
    Verify that problem statement, I/O formats/contracts, constraints or samples are sufficient
    before allowing solution generation. Rejects truncated/incomplete coding questions.
    """
    if not ctx.has_programming_question:
        return False, "No programming question detected on screen."
    if not ctx.is_complete_question:
        return False, ctx.missing_details or "Extracted question is incomplete or cut off."
    stmt = (ctx.problem_statement or "").strip()
    if not stmt:
        return False, "Missing problem statement."
    has_contract = bool(
        (ctx.input_format or "").strip()
        or (ctx.output_format or "").strip()
        or ctx.sample_test_cases
        or (ctx.existing_code or "").strip()
    )
    if len(stmt) < 18 and not ctx.sample_test_cases and not (ctx.input_format or "").strip() and not (ctx.output_format or "").strip():
        return False, "Problem description is too incomplete without I/O specification or test cases."
    if (stmt.endswith("...") or stmt.endswith("…")) and not has_contract:
        return False, "Problem statement is truncated ('...') without I/O details."
    return True, ""


def _clean_question_text(text: str) -> str:
    cleaned = re.sub(r"^\s*(?:q(?:uestion)?\s*\d+|#?\d+)\s*[.):\-]\s*", "", str(text or ""), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned


def build_question_key(title: str, problem_statement: str) -> str:
    """Create a deterministic normalized key representing a programming question."""
    norm_title = _clean_question_text(title)
    norm_stmt = re.sub(r"[^a-z0-9\s]", " ", _clean_question_text(problem_statement))
    norm_stmt = re.sub(r"\s+", " ", norm_stmt).strip()
    seed = f"{norm_title}||{norm_stmt[:600]}"
    if not seed.strip("|"):
        return ""
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]


def is_same_question(prev_q: ExtractedQuestionContext | None, curr_q: ExtractedQuestionContext | None) -> bool:
    """Determine semantically whether two extracted contexts represent the same problem."""
    if not prev_q or not curr_q:
        return False
    if not prev_q.has_programming_question or not curr_q.has_programming_question:
        return False

    t1 = _clean_question_text(prev_q.question_title)
    t2 = _clean_question_text(curr_q.question_title)
    s1 = _clean_question_text(prev_q.problem_statement)
    s2 = _clean_question_text(curr_q.problem_statement)

    if t1 and t2 and len(t1) >= 4:
        titles_close = (t1 == t2) or (len(t1) >= 5 and len(t2) >= 5 and (t1 in t2 or t2 in t1))
        if titles_close:
            if not s1 or not s2:
                return True
            if (s1 in s2 or s2 in s1) and min(len(s1), len(s2)) >= 30:
                return True
            if SequenceMatcher(None, s1[:500], s2[:500]).ratio() >= 0.40:
                return True

    if s1 and s2:
        tokens1 = set(re.findall(r"[a-z0-9_]+", s1))
        tokens2 = set(re.findall(r"[a-z0-9_]+", s2))
        if tokens1 and tokens2:
            jaccard = len(tokens1 & tokens2) / len(tokens1 | tokens2)
            if jaccard >= 0.70:
                return True
        seq_ratio = SequenceMatcher(None, s1[:700], s2[:700]).ratio()
        if seq_ratio >= 0.75:
            return True

    return False


def compute_image_fingerprint(image: Image.Image) -> ScreenshotFingerprint:
    """Compute lightweight grayscale dHash and 96x96 grid signature entirely in RAM."""
    resampling = getattr(Image, "Resampling", Image)
    gray_96 = image.convert("L").resize((96, 96), resampling.BILINEAR)
    raw_96 = gray_96.tobytes()

    extrema = gray_96.getextrema()
    is_uniform = (extrema[1] - extrema[0]) < 8

    # 9x8 horizontal difference hash (64 bits)
    gray_9x8 = image.convert("L").resize((9, 8), resampling.BILINEAR)
    px = gray_9x8.tobytes()
    dhash = 0
    bit_idx = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            if px[base + col] > px[base + col + 1]:
                dhash |= (1 << bit_idx)
            bit_idx += 1

    # 4x4 block means across the 96x96 image (16 cells, each 24x24)
    cell_means = []
    for by in range(4):
        for bx in range(4):
            total = 0
            y0, x0 = by * 24, bx * 24
            for dy in range(24):
                row_off = (y0 + dy) * 96 + x0
                total += sum(raw_96[row_off:row_off + 24])
            cell_means.append(total / 576.0)

    sha256_thumb = hashlib.sha256(raw_96).hexdigest()
    return ScreenshotFingerprint(
        sha256_thumb=sha256_thumb,
        dhash=dhash,
        grid_64=raw_96,
        cell_means=tuple(cell_means),
        is_uniform=is_uniform,
        size=image.size,
        created_at=time.monotonic(),
    )


def compare_fingerprints(prev_fp: ScreenshotFingerprint | None, curr_fp: ScreenshotFingerprint) -> VisualDiffResult:
    """Compare two screenshot fingerprints locally before deciding whether to run AI extraction."""
    if prev_fp is None:
        return VisualDiffResult("MAJOR_CHANGE", 64, 1.0, 1.0, 16, "Initial capture")

    if prev_fp.sha256_thumb == curr_fp.sha256_thumb and prev_fp.size == curr_fp.size:
        return VisualDiffResult("NONE", 0, 0.0, 0.0, 0, "Identical frame hash")

    dhash_dist = (prev_fp.dhash ^ curr_fp.dhash).bit_count()

    img_a = Image.frombytes("L", (96, 96), prev_fp.grid_64)
    img_b = Image.frombytes("L", (96, 96), curr_fp.grid_64)
    diff_img = ImageChops.difference(img_a, img_b)
    hist = diff_img.histogram()

    total_pixels = 9216
    sum_abs = sum(val * count for val, count in enumerate(hist))
    mean_abs_diff = sum_abs / (total_pixels * 255.0)
    changed_pixels = sum(hist[10:])
    changed_ratio = changed_pixels / float(total_pixels)
    changed_cells = sum(1 for a, b in zip(prev_fp.cell_means, curr_fp.cell_means) if abs(a - b) > 2.0)

    # Filter out cursor blink / 1-digit clock tick / compression micro-jitter
    diff_mask = diff_img.point(lambda v: 255 if v >= 10 else 0)
    mask_bbox = diff_mask.getbbox()
    bbox_w = (mask_bbox[2] - mask_bbox[0]) if mask_bbox else 0
    bbox_h = (mask_bbox[3] - mask_bbox[1]) if mask_bbox else 0
    is_tiny_vertical_cursor = (bbox_w <= 2 and bbox_h <= 6 and changed_pixels <= 12)
    is_tiny_noise = (changed_pixels <= 2 and mean_abs_diff <= 0.0005 and changed_cells == 0)
    if dhash_dist <= 1 and mean_abs_diff <= 0.0018 and changed_cells <= 1 and (mask_bbox is None or is_tiny_vertical_cursor or is_tiny_noise):
        return VisualDiffResult(
            "NONE", dhash_dist, mean_abs_diff, changed_ratio, changed_cells,
            "Sub-threshold micro change (cursor/clock ignored)"
        )

    if dhash_dist <= 8 and changed_ratio <= 0.25:
        return VisualDiffResult(
            "MINOR_EDIT", dhash_dist, mean_abs_diff, changed_ratio, changed_cells,
            "Localized visual change detected"
        )

    return VisualDiffResult(
        "MAJOR_CHANGE", dhash_dist, mean_abs_diff, changed_ratio, changed_cells,
        "Significant screen change detected"
    )


def mask_overlay_region(
    image: Image.Image,
    capture_bbox: tuple[int, int, int, int],
    overlay_bbox: tuple[int, int, int, int] | None,
) -> Image.Image:
    """
    Mask out the assistant's own screen rectangle from a captured image when
    OS-level WDA_EXCLUDEFROMCAPTURE is unavailable. Returns an image copy if masked.
    """
    if not overlay_bbox:
        return image
    cx1, cy1, cx2, cy2 = capture_bbox
    ox1, oy1, ox2, oy2 = overlay_bbox

    ix1 = max(cx1, ox1)
    iy1 = max(cy1, oy1)
    ix2 = min(cx2, ox2)
    iy2 = min(cy2, oy2)
    if ix2 <= ix1 or iy2 <= iy1:
        return image

    cap_w = max(1, cx2 - cx1)
    cap_h = max(1, cy2 - cy1)
    img_w, img_h = image.size
    sx = img_w / cap_w
    sy = img_h / cap_h

    masked = image.copy()
    draw = ImageDraw.Draw(masked)
    draw.rectangle(
        (int((ix1 - cx1) * sx), int((iy1 - cy1) * sy), int((ix2 - cx1) * sx), int((iy2 - cy1) * sy)),
        fill=(18, 20, 22) if masked.mode == "RGB" else 20,
    )
    return masked


def verify_code_syntax_locally(code: str, language: str) -> tuple[bool, str]:
    """Perform fast local syntax/structural checks without executing generated code."""
    text = (code or "").strip()
    if not text:
        return False, "Empty code payload"

    lang = normalize_language(language, "Python")
    if lang == "Python":
        try:
            ast.parse(text)
            return True, "Python AST syntax verified"
        except SyntaxError as exc:
            return False, f"Python SyntaxError (line {exc.lineno}): {exc.msg}"

    if lang == "SQL":
        upper = text.upper()
        sql_keywords = ("SELECT", "WITH", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP", "MERGE")
        if not any(re.search(rf"\b{kw}\b", upper) for kw in sql_keywords):
            return False, "SQL statement missing standard query keyword"
        return _check_delimiters_ignoring_strings(text, allow_backticks=True, sql_comments=True)

    return _check_delimiters_ignoring_strings(text, allow_backticks=(lang == "JavaScript"), sql_comments=False)


def _check_delimiters_ignoring_strings(
    code: str, allow_backticks: bool = False, sql_comments: bool = False
) -> tuple[bool, str]:
    stack: list[str] = []
    pairs = {")": "(", "}": "{", "]": "["}
    i, n = 0, len(code)
    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""

        # Line comments
        if (not sql_comments and ch == "/" and nxt == "/") or (sql_comments and ch == "-" and nxt == "-"):
            nl = code.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        # Block comments
        if ch == "/" and nxt == "*":
            end = code.find("*/", i + 2)
            if end == -1:
                return False, "Unclosed block comment /*"
            i = end + 2
            continue
        # Quoted strings
        if ch in ("'", '"') or (allow_backticks and ch == "`"):
            quote = ch
            i += 1
            while i < n:
                if code[i] == "\\" and not sql_comments:
                    i += 2
                    continue
                if code[i] == quote:
                    if sql_comments and i + 1 < n and code[i + 1] == quote:
                        i += 2
                        continue
                    break
                i += 1
            else:
                return False, f"Unclosed string literal ({quote})"
            i += 1
            continue

        if ch in "({[":
            stack.append(ch)
        elif ch in ")}]":
            if not stack or stack[-1] != pairs[ch]:
                return False, f"Mismatched delimiter '{ch}'"
            stack.pop()
        i += 1

    if stack:
        return False, f"Unclosed delimiter '{stack[-1]}'"
    return True, "Balanced syntax & delimiter check passed"


def verify_python_samples_locally(
    code: str,
    sample_test_cases: list[dict[str, str]],
    io_style: str = "stdin_stdout",
) -> tuple[bool, list[dict[str, Any]], str]:
    """
    Safely execute Python stdin/stdout solutions in an isolated temp directory against
    extracted sample test cases to catch runtime errors and wrong outputs before display.
    """
    if io_style != "stdin_stdout" or not sample_test_cases:
        return True, [], ""

    py_bin = sys.executable if not getattr(sys, "frozen", False) else (shutil.which("python") or "")
    if not py_bin or os.path.basename(py_bin).lower().startswith("agentprayath"):
        return True, [], ""

    results: list[dict[str, Any]] = []
    all_passed = True
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    clean_env = {}
    for k in ("SYSTEMROOT", "PATH", "TEMP", "TMP"):
        if os.environ.get(k):
            clean_env[k] = os.environ[k]

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            script_path = os.path.join(tmpdir, "sol.py")
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)

            for idx, tc in enumerate(sample_test_cases[:4], 1):
                raw_in = str(tc.get("input", ""))
                raw_exp = str(tc.get("output", ""))
                if not raw_exp.strip():
                    continue
                try:
                    proc = subprocess.run(
                        [py_bin, "-I", script_path],
                        input=raw_in.rstrip("\n") + "\n",
                        capture_output=True,
                        text=True,
                        timeout=2.0,
                        cwd=tmpdir,
                        env=clean_env,
                        creationflags=creation_flags,
                    )
                    actual_norm = "\n".join(line.rstrip() for line in proc.stdout.strip().splitlines())
                    exp_norm = "\n".join(line.rstrip() for line in raw_exp.strip().splitlines())
                    if proc.returncode != 0:
                        all_passed = False
                        err_txt = (proc.stderr or proc.stdout or f"Exit {proc.returncode}").strip()[:240]
                        results.append({
                            "case": str(idx),
                            "input": raw_in,
                            "expected_output": raw_exp,
                            "traced_output": f"RUNTIME ERROR: {err_txt}",
                            "passed": False,
                        })
                    else:
                        passed = (actual_norm == exp_norm)
                        if not passed:
                            all_passed = False
                        results.append({
                            "case": str(idx),
                            "input": raw_in,
                            "expected_output": raw_exp,
                            "traced_output": proc.stdout.strip(),
                            "passed": passed,
                        })
                except subprocess.TimeoutExpired:
                    all_passed = False
                    results.append({
                        "case": str(idx),
                        "input": raw_in,
                        "expected_output": raw_exp,
                        "traced_output": "TIME LIMIT EXCEEDED (>2s)",
                        "passed": False,
                    })
    except Exception:
        return True, [], ""

    if not results:
        return True, [], ""
    passed_cnt = sum(1 for r in results if r.get("passed"))
    summary = f"Local Python Runner: {passed_cnt}/{len(results)} sample tests passed"
    return all_passed, results, summary


# ── Windows Native Window / Capture / Compliance Utilities ────────────────────

class Win32Helper:
    """Safe ctypes wrappers for Windows overlay affinity, click-through, and window tracking."""

    @staticmethod
    def is_windows() -> bool:
        return os.name == "nt"

    @staticmethod
    def get_root_hwnd(tk_window) -> int:
        if not Win32Helper.is_windows() or tk_window is None:
            return 0
        try:
            tk_window.update_idletasks()
            wid = tk_window.winfo_id()
            root = ctypes.windll.user32.GetAncestor(wid, GA_ROOT)
            return int(root or wid)
        except Exception:
            return 0

    @staticmethod
    def set_exclude_from_capture(tk_window, enabled: bool = True) -> bool:
        if not Win32Helper.is_windows():
            return False
        hwnd = Win32Helper.get_root_hwnd(tk_window)
        if not hwnd:
            return False
        try:
            affinity = WDA_EXCLUDEFROMCAPTURE if enabled else WDA_NONE
            res = ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, affinity)
            return bool(res)
        except Exception:
            return False

    @staticmethod
    def set_click_through(tk_window, enabled: bool, no_activate: bool = True) -> bool:
        if not Win32Helper.is_windows():
            return False
        hwnd = Win32Helper.get_root_hwnd(tk_window)
        if not hwnd:
            return False
        try:
            user32 = ctypes.windll.user32
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if enabled:
                flags = WS_EX_LAYERED | WS_EX_TRANSPARENT | (WS_EX_NOACTIVATE if no_activate else 0)
                new_style = style | flags
            else:
                new_style = style & ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
            user32.SetWindowLongW(wintypes.HWND(hwnd), GWL_EXSTYLE, new_style)
            user32.SetWindowPos(
                wintypes.HWND(hwnd), wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
            )
            return True
        except Exception:
            return False

    @staticmethod
    def _set_window_long_ptr(hwnd: int, index: int, value: int) -> int:
        user32 = ctypes.windll.user32
        setter = getattr(user32, "SetWindowLongPtrW", None)
        if setter is not None:
            setter.restype = ctypes.c_ssize_t
            return int(setter(wintypes.HWND(hwnd), ctypes.c_int(index), ctypes.c_ssize_t(value)))
        return int(user32.SetWindowLongW(wintypes.HWND(hwnd), ctypes.c_int(index), ctypes.c_long(value)))

    @staticmethod
    def _get_window_long_ptr(hwnd: int, index: int) -> int:
        user32 = ctypes.windll.user32
        getter = getattr(user32, "GetWindowLongPtrW", None)
        if getter is not None:
            getter.restype = ctypes.c_ssize_t
            return int(getter(wintypes.HWND(hwnd), ctypes.c_int(index)))
        return int(user32.GetWindowLongW(wintypes.HWND(hwnd), ctypes.c_int(index)))

    @staticmethod
    def detach_window_owner(tk_window) -> bool:
        """Detach Win32 owner (GWLP_HWNDPARENT=0) so overlay lifetime/minimize/focus stays independent."""
        if not Win32Helper.is_windows() or tk_window is None:
            return False
        hwnd = Win32Helper.get_root_hwnd(tk_window)
        if not hwnd:
            return False
        try:
            Win32Helper._set_window_long_ptr(hwnd, GWLP_HWNDPARENT, 0)
            return True
        except Exception:
            return False

    @staticmethod
    def get_window_owner(tk_window) -> int:
        if not Win32Helper.is_windows() or tk_window is None:
            return 0
        hwnd = Win32Helper.get_root_hwnd(tk_window)
        if not hwnd:
            return 0
        try:
            return Win32Helper._get_window_long_ptr(hwnd, GWLP_HWNDPARENT)
        except Exception:
            return 0

    @staticmethod
    def keep_topmost(tk_window) -> bool:
        if not Win32Helper.is_windows() or tk_window is None:
            return False
        hwnd = Win32Helper.get_root_hwnd(tk_window)
        if not hwnd:
            return False
        try:
            res = ctypes.windll.user32.SetWindowPos(
                wintypes.HWND(hwnd), wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
            )
            return bool(res)
        except Exception:
            return False

    @staticmethod
    def get_work_area() -> tuple[int, int, int, int]:
        if not Win32Helper.is_windows():
            return (0, 0, 1280, 800)
        try:
            rect = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            pass
        return (0, 0, 1280, 800)

    @staticmethod
    def get_virtual_screen_bbox() -> tuple[int, int, int, int]:
        if not Win32Helper.is_windows():
            return (0, 0, 1920, 1080)
        try:
            user32 = ctypes.windll.user32
            vx = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
            vy = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
            vw = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
            vh = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
            if vw > 0 and vh > 0:
                return (vx, vy, vx + vw, vy + vh)
        except Exception:
            pass
        return (0, 0, 1920, 1080)

    @staticmethod
    def _query_process_name(hwnd: int) -> str:
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
            if not hproc:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(512)
                sz = wintypes.DWORD(512)
                if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(sz)):
                    return os.path.basename(buf.value)
            finally:
                kernel32.CloseHandle(hproc)
        except Exception:
            pass
        return ""

    @staticmethod
    def get_window_bbox(hwnd: int) -> tuple[int, int, int, int] | None:
        if not Win32Helper.is_windows() or not hwnd:
            return None
        try:
            user32 = ctypes.windll.user32
            if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return None
            rect = wintypes.RECT()
            got = False
            try:
                hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
                    hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)
                )
                got = (hr == 0)
            except Exception:
                got = False
            if not got and not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return None
            vx1, vy1, vx2, vy2 = Win32Helper.get_virtual_screen_bbox()
            x1 = max(vx1, rect.left)
            y1 = max(vy1, rect.top)
            x2 = min(vx2, rect.right)
            y2 = min(vy2, rect.bottom)
            if x2 - x1 < 40 or y2 - y1 < 40:
                return None
            return (x1, y1, x2, y2)
        except Exception:
            return None

    @staticmethod
    def list_visible_windows(exclude_hwnds: set[int] | None = None) -> list[WindowInfo]:
        if not Win32Helper.is_windows():
            return []
        excluded = set(exclude_hwnds or ())
        ignored_titles = {
            "Program Manager",
            "Windows Input Experience",
            "Microsoft Text Input Application",
            "NVIDIA GeForce Overlay",
        }
        results: list[WindowInfo] = []
        user32 = ctypes.windll.user32
        dwmapi = getattr(ctypes.windll, "dwmapi", None)
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _enum_cb(hwnd, _lparam):
            if int(hwnd) in excluded:
                return True
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            if dwmapi is not None:
                cloaked = ctypes.c_int(0)
                try:
                    dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
                    if cloaked.value != 0:
                        return True
                except Exception:
                    pass
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title or title in ignored_titles:
                return True
            bbox = Win32Helper.get_window_bbox(hwnd)
            if not bbox:
                return True
            proc = Win32Helper._query_process_name(hwnd) or "app"
            results.append(WindowInfo(hwnd=int(hwnd), title=title, process_name=proc, bbox=bbox))
            return True

        try:
            user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
        except Exception:
            pass
        return results

    @staticmethod
    def get_foreground_window_info(exclude_hwnds: set[int] | None = None) -> WindowInfo | None:
        if not Win32Helper.is_windows():
            return None
        try:
            user32 = ctypes.windll.user32
            hwnd = int(user32.GetForegroundWindow() or 0)
            if not hwnd or (exclude_hwnds and hwnd in exclude_hwnds):
                return None
            length = user32.GetWindowTextLengthW(hwnd)
            title = ""
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.strip()
            proc = Win32Helper._query_process_name(hwnd) or "app"
            bbox = Win32Helper.get_window_bbox(hwnd) or (0, 0, 0, 0)
            return WindowInfo(hwnd=hwnd, title=title, process_name=proc, bbox=bbox)
        except Exception:
            return None


class AssessmentComplianceGuard:
    """
    Detects lockdown browsers, proctored assessment environments, and system locks,
    and disables automated assistance when restricted/unauthorized assessments are active.
    """

    RESTRICTED_PROCESS_NAMES = {
        "safeexambrowser.exe",
        "seb.exe",
        "lockdownbrowser.exe",
        "respondus.exe",
        "examplify.exe",
        "examsoft.exe",
        "onvue.exe",
        "psisecurebrowser.exe",
        "mettl.exe",
        "mercer.exe",
        "proctoru.exe",
        "honorlock.exe",
        "proctorio.exe",
        "digiproctor.exe",
        "codetantrasea.exe",
        "wheebox.exe",
        "talview.exe",
        "examity.exe",
    }

    RESTRICTED_TITLE_PATTERNS = (
        "safe exam browser",
        "respondus lockdown",
        "lockdown browser",
        "examplify",
        "pearson onvue",
        "psi secure browser",
        "mercer mettl secure",
        "mettl secure browser",
        "codetantra secure exam",
        "proctored assessment",
        "proctored exam",
        "online assessment",
        "coding assessment",
        "technical assessment",
        "timed assessment",
        "certification exam",
        "final exam",
        "midterm exam",
        "hackerrank test",
        "codility test",
        "amcat",
        "cocubes",
        "webcam proctoring active",
        "screen monitoring active",
        "secure exam environment",
        "honorlock proctoring",
        "proctoru session",
    )

    PRACTICE_ALLOWLIST_KEYWORDS = (
        "leetcode",
        "codeforces",
        "codechef",
        "atcoder",
        "geeksforgeeks",
        "neetcode",
        "sqlzoo",
        "stratascratch",
        "hackerrank practice",
        "prepare | hackerrank",
        "visual studio code",
        "pycharm",
        "intellij",
        "sublime text",
        "replit",
        "codepen",
        "jupyter",
        "exercism",
        "cursor",
        "agent prayath",
    )

    def __init__(self, system_lock_checker: Callable[[], bool] | None = None):
        self.system_lock_checker = system_lock_checker
        self._win_scan_cache_ts: float = 0.0
        self._win_scan_cache_res: ComplianceStatus | None = None

    def check_text_restrictions(self, title: str, process_name: str = "") -> ComplianceStatus:
        """Pure-Python restriction check on a window title and process name."""
        proc_lower = (process_name or "").strip().lower()
        title_lower = (title or "").strip().lower()

        if proc_lower in self.RESTRICTED_PROCESS_NAMES:
            return ComplianceStatus(
                allowed=False,
                reason=f"Restricted proctoring/lockdown application detected ({process_name}).",
                detected_app=process_name,
            )

        for kw in self.RESTRICTED_TITLE_PATTERNS:
            if kw in title_lower:
                return ComplianceStatus(
                    allowed=False,
                    reason=f"Restricted assessment window detected ('{title}').",
                    detected_app=title,
                )

        if "proctored" in title_lower or "lockdown" in title_lower:
            if not any(allow in title_lower for allow in self.PRACTICE_ALLOWLIST_KEYWORDS):
                return ComplianceStatus(
                    allowed=False,
                    reason=f"Proctored or locked assessment context detected ('{title}').",
                    detected_app=title,
                )

        return ComplianceStatus(allowed=True)

    def check_environment(
        self,
        target_window_title: str = "",
        exclude_hwnds: set[int] | None = None,
    ) -> ComplianceStatus:
        """Inspect system lock state, active windows, and target window for restrictions."""
        if self.system_lock_checker:
            try:
                if self.system_lock_checker():
                    return ComplianceStatus(
                        allowed=False,
                        reason="Campus administration lock is active.",
                        detected_app="System Lock",
                    )
            except Exception:
                pass

        if target_window_title:
            res = self.check_text_restrictions(target_window_title)
            if not res.allowed:
                return res

        fg = Win32Helper.get_foreground_window_info(exclude_hwnds=exclude_hwnds)
        if fg is not None:
            res_fg = self.check_text_restrictions(fg.title, fg.process_name)
            if not res_fg.allowed:
                return res_fg

        now = time.monotonic()
        if (
            self._win_scan_cache_res is not None
            and (now - self._win_scan_cache_ts) < 1.5
            and self._win_scan_cache_res.allowed
        ):
            return self._win_scan_cache_res

        for win in Win32Helper.list_visible_windows(exclude_hwnds=exclude_hwnds):
            res = self.check_text_restrictions(win.title, win.process_name)
            if not res.allowed:
                self._win_scan_cache_ts = now
                self._win_scan_cache_res = res
                return res

        ok = ComplianceStatus(allowed=True)
        self._win_scan_cache_ts = now
        self._win_scan_cache_res = ok
        return ok

    def is_authorized_practice_environment(
        self,
        target_window_title: str = "",
        exclude_hwnds: set[int] | None = None,
    ) -> ComplianceStatus:
        """Verify environment is authorized for independent coding practice or AI-permitted work."""
        return self.check_environment(
            target_window_title=target_window_title,
            exclude_hwnds=exclude_hwnds,
        )


class ApiQuotaTracker:
    """
    Tracks per-API-key usage, rate-limit headers, Gemini 429 quota payloads, and
    calculates the exact remaining number of coding analyses ('codes') available.
    """

    def __init__(self, store_path: str | None = None):
        self._lock = threading.Lock()
        if store_path:
            self.store_path = store_path
        else:
            base = os.path.join(
                os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(),
                "AgentPrayath",
            )
            self.store_path = os.path.join(base, ".quota_tracker.json")
        self._state: dict[str, Any] = self._load_store()

    def _load_store(self) -> dict[str, Any]:
        try:
            if os.path.exists(self.store_path):
                with open(self.store_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
        except Exception:
            pass
        return {"keys": {}, "shortcut_preset": DEFAULT_SHORTCUT_PRESET}

    def _save_store(self):
        try:
            os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
            with open(self.store_path, "w", encoding="utf-8") as f:
                json.dump(self._state, f, indent=2)
        except Exception:
            pass

    @staticmethod
    def _key_id(api_key: str) -> str:
        clean = (api_key or "").strip()
        if not clean:
            return "no_key"
        return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:12]

    @staticmethod
    def _today_str() -> str:
        return time.strftime("%Y-%m-%d", time.gmtime())

    def _ensure_entry(self, api_key: str, provider: str = "gemini") -> dict[str, Any]:
        keys_map = self._state.setdefault("keys", {})
        kid = self._key_id(api_key)
        entry = keys_map.get(kid)
        today = self._today_str()
        if not isinstance(entry, dict):
            entry = {
                "provider": provider,
                "today_date": today,
                "used_today": 0,
                "codes_analyzed_today": 0,
                "timestamps_60s": [],
                "rpm_limit": None,
                "rpd_limit": None,
                "rpm_remaining": None,
                "rpd_remaining": None,
                "credit_limit": None,
                "credit_remaining": None,
                "avg_cost_per_code": 0.002,
                "calls_per_code": 2,
                "service_tier": "",
                "active_model": "",
                "tier_preset": "auto",
                "limit_source": "observed_only",
                "cooldown_until": 0.0,
                "dead_until": 0.0,
                "offline_until": 0.0,
                "last_error_kind": "",
                "last_rate_limit_msg": "",
            }
            keys_map[kid] = entry
        if entry.get("today_date") != today:
            entry["today_date"] = today
            entry["used_today"] = 0
            entry["codes_analyzed_today"] = 0
            if entry.get("rpd_limit"):
                entry["rpd_remaining"] = int(entry["rpd_limit"])
            elif entry.get("limit_source") == "server_429":
                entry["rpd_remaining"] = None
        if provider:
            entry["provider"] = provider
        if provider == "nvidia" and entry.get("rpm_limit") is None:
            entry["rpm_limit"] = 40
            entry["limit_source"] = "tier_preset"
        elif provider == "groq" and entry.get("rpm_limit") is None and entry.get("rpd_limit") is None:
            entry["rpm_limit"] = 30
            entry["rpd_limit"] = 1000
            entry["limit_source"] = "tier_preset"
        now = time.time()
        # Expire runaway un-scoped cooldowns cleanly (>1h without confirmed daily cap)
        if float(entry.get("cooldown_until") or 0.0) > now + 3600 and entry.get("rpd_remaining") != 0:
            entry["cooldown_until"] = 0.0
        entry["timestamps_60s"] = [t for t in (entry.get("timestamps_60s") or []) if (now - float(t)) < 60.0]
        return entry

    @staticmethod
    def _split_keys(raw_keys: str) -> list[str]:
        items: list[str] = []
        for part in str(raw_keys or "").replace(";", ",").split(","):
            clean = part.strip().strip('"').strip("'").strip()
            if clean and clean not in items:
                items.append(clean)
        return items

    @staticmethod
    def _infer_provider(api_key: str, default: str = "gemini") -> str:
        k = (api_key or "").strip().strip('"').strip("'").strip()
        if not k:
            return default
        if k.startswith("nvapi-"):
            return "nvidia"
        if k.startswith("gsk_"):
            return "groq"
        if k.startswith("sk-or-") or k.startswith("sk-"):
            return "openrouter"
        return "gemini"

    def reset_cooldown(self, api_key: str, provider: str = "gemini"):
        keys = self._split_keys(api_key) or [api_key]
        with self._lock:
            for single_k in keys:
                prov = self._infer_provider(single_k, default=provider) if len(keys) > 1 or not provider else provider
                entry = self._ensure_entry(single_k, prov)
                entry["cooldown_until"] = 0.0
                entry["dead_until"] = 0.0
                entry["offline_until"] = 0.0
                entry["last_error_kind"] = ""
                entry["last_rate_limit_msg"] = ""
            self._save_store()

    def is_key_healthy(self, api_key: str, provider: str = "gemini") -> tuple[bool, str]:
        now = time.time()
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            if entry.get("rpd_remaining") == 0:
                return (False, "daily_exhausted")
            if float(entry.get("dead_until") or 0.0) > now:
                return (False, "auth_dead")
            if float(entry.get("cooldown_until") or 0.0) > now:
                return (False, "rate_limited")
            if float(entry.get("offline_until") or 0.0) > now:
                return (False, "offline")
        return (True, "ok")

    def get_shortcut_preset(self) -> str:
        with self._lock:
            p = str(self._state.get("shortcut_preset") or DEFAULT_SHORTCUT_PRESET)
            return p if p in SHORTCUT_PRESETS else DEFAULT_SHORTCUT_PRESET

    def set_shortcut_preset(self, preset_id: str):
        if preset_id not in SHORTCUT_PRESETS:
            return
        with self._lock:
            self._state["shortcut_preset"] = preset_id
            self._save_store()

    def set_tier_or_custom_limits(
        self,
        api_key: str,
        provider: str = "gemini",
        preset_id: str = "auto",
        rpm_limit: int | None = None,
        rpd_limit: int | None = None,
    ):
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            entry["tier_preset"] = preset_id
            if preset_id in GEMINI_QUOTA_PRESETS and preset_id != "auto":
                _, p_rpm, p_rpd = GEMINI_QUOTA_PRESETS[preset_id]
                rpm_limit = p_rpm if rpm_limit is None else rpm_limit
                rpd_limit = p_rpd if rpd_limit is None else rpd_limit
                entry["limit_source"] = "tier_preset"
            elif rpm_limit is not None or rpd_limit is not None:
                entry["limit_source"] = "custom_limit"
            elif preset_id == "auto":
                entry["rpm_limit"] = None
                entry["rpd_limit"] = None
                entry["rpm_remaining"] = None
                entry["rpd_remaining"] = None
                entry["limit_source"] = "observed_only"
            if rpm_limit is not None:
                entry["rpm_limit"] = max(1, int(rpm_limit))
                entry["rpm_remaining"] = max(0, entry["rpm_limit"] - len(entry["timestamps_60s"]))
            if rpd_limit is not None:
                entry["rpd_limit"] = max(1, int(rpd_limit))
                entry["rpd_remaining"] = max(0, entry["rpd_limit"] - int(entry.get("used_today", 0)))
            self._save_store()

    def update_from_openrouter_auth(self, api_key: str, auth_info: dict[str, Any]):
        if not auth_info or not auth_info.get("known"):
            return
        with self._lock:
            entry = self._ensure_entry(api_key, "openrouter")
            if auth_info.get("limit") is not None:
                entry["credit_limit"] = float(auth_info["limit"])
            if auth_info.get("limit_remaining") is not None:
                entry["credit_remaining"] = float(auth_info["limit_remaining"])
            rl = auth_info.get("rate_limit") or {}
            if isinstance(rl, dict) and rl.get("requests"):
                try:
                    entry["rpm_limit"] = int(rl["requests"])
                except Exception:
                    pass
            entry["limit_source"] = "openrouter_auth"
            self._save_store()

    @staticmethod
    def parse_rate_limit_details(err_msg: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        """Parse exact retry delay and Gemini/OpenRouter quota metrics from HTTP headers & error body."""
        msg = str(err_msg or "")
        hdrs = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
        low = msg.lower()
        error_kind = ""
        if any(x in msg for x in ("401", "403", "API_KEY_INVALID", "PERMISSION_DENIED")) or "invalid_api_key" in low or "incorrect api key" in low:
            error_kind = "auth_dead"
        elif ("429" in msg or "RESOURCE_EXHAUSTED" in msg or "rate_limit" in low or " 402" in msg or "HTTP 402" in msg):
            error_kind = "rate_limit"
        elif any(x in low for x in ("404", "500", "502", "503", "504", "unavailable", "timeout", "timed out", "urlerror", "connection", "ssl", "no model")):
            error_kind = "offline"

        info: dict[str, Any] = {
            "is_rate_limit": ("429" in msg or "RESOURCE_EXHAUSTED" in msg or "rate_limit" in low),
            "error_kind": error_kind,
            "retry_after": None,
            "rpm_limit": None,
            "rpd_limit": None,
            "rpm_remaining": None,
            "rpd_remaining": None,
            "quota_scope": "",
        }
        if "retry-after" in hdrs:
            try:
                info["retry_after"] = max(1, int(round(float(hdrs["retry-after"]))))
            except Exception:
                pass
        for h_lim in ("x-ratelimit-limit-requests", "x-ratelimit-limit"):
            if h_lim in hdrs:
                try:
                    info["rpm_limit"] = int(float(hdrs[h_lim]))
                except Exception:
                    pass
        for h_rem in ("x-ratelimit-remaining-requests", "x-ratelimit-remaining"):
            if h_rem in hdrs:
                try:
                    info["rpm_remaining"] = int(float(hdrs[h_rem]))
                except Exception:
                    pass

        # Parse Gemini retryDelay / "Please retry in 38.2s"
        m_retry = re.search(r'(?:retryDelay["\s:]+|Please retry in\s+)(\d+(?:\.\d+)?)\s*s', msg, flags=re.IGNORECASE)
        if m_retry:
            info["retry_after"] = max(1, int(round(float(m_retry.group(1)))))

        # Parse Gemini QuotaFailure JSON block if embedded in RuntimeError message
        m_qv = re.search(r'"quotaValue"\s*:\s*"(\d+)"', msg)
        m_qm = re.search(r'"quota(?:Metric|Id)"\s*:\s*"([^"]+)"', msg)
        metric_str = (m_qm.group(1) if m_qm else msg).lower()
        if m_qv:
            q_val = int(m_qv.group(1))
            if "day" in metric_str or "perday" in metric_str or "rpd" in metric_str:
                info["rpd_limit"] = q_val
                info["rpd_remaining"] = 0
                info["quota_scope"] = "daily"
            elif "minute" in metric_str or "perminute" in metric_str or "rpm" in metric_str:
                info["rpm_limit"] = q_val
                info["rpm_remaining"] = 0
                info["quota_scope"] = "minute"
        elif "perday" in metric_str or "requestsperday" in metric_str:
            info["rpd_remaining"] = 0
            info["quota_scope"] = "daily"
        elif info["is_rate_limit"]:
            info["rpm_remaining"] = 0
            info["quota_scope"] = "minute"
        return info

    def record_success(self, api_key: str, provider: str, quota_info: dict[str, Any] | None = None):
        now = time.time()
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            entry["used_today"] = int(entry.get("used_today", 0)) + 1
            entry["timestamps_60s"].append(now)
            entry["cooldown_until"] = 0.0
            entry["dead_until"] = 0.0
            entry["offline_until"] = 0.0
            entry["last_error_kind"] = ""
            entry["last_rate_limit_msg"] = ""
            if quota_info:
                if quota_info.get("model"):
                    entry["active_model"] = str(quota_info["model"])
                usage = quota_info.get("usage") or {}
                if isinstance(usage, dict) and usage.get("serviceTier"):
                    entry["service_tier"] = str(usage["serviceTier"])
                hdrs = {str(k).lower(): str(v) for k, v in (quota_info.get("headers") or {}).items()}
                parsed = self.parse_rate_limit_details("", hdrs)
                if parsed.get("rpm_limit") is not None:
                    entry["rpm_limit"] = parsed["rpm_limit"]
                    entry["limit_source"] = "server_header"
                if parsed.get("rpm_remaining") is not None:
                    entry["rpm_remaining"] = parsed["rpm_remaining"]
                    entry["limit_source"] = "server_header"
            if entry.get("rpd_limit") is not None:
                entry["rpd_remaining"] = max(0, int(entry["rpd_limit"]) - int(entry["used_today"]))
            if entry.get("rpm_limit") is not None and not (quota_info and quota_info.get("headers", {}).get("x-ratelimit-remaining-requests")):
                entry["rpm_remaining"] = max(0, int(entry["rpm_limit"]) - len(entry["timestamps_60s"]))
            self._save_store()

    def record_completed_code(self, api_key: str, provider: str, api_calls_for_code: int):
        if api_calls_for_code <= 0:
            return
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            entry["codes_analyzed_today"] = int(entry.get("codes_analyzed_today", 0)) + 1
            # Keep calls_per_code responsive (1 or 2 calls/code) cleanly
            prev_avg = float(entry.get("calls_per_code", 2))
            entry["calls_per_code"] = max(1.0, min(3.0, round(0.6 * prev_avg + 0.4 * api_calls_for_code, 2)))
            self._save_store()

    def record_error(self, api_key: str, provider: str, err_msg: str, quota_info: dict[str, Any] | None = None) -> dict[str, Any]:
        now = time.time()
        hdrs = (quota_info or {}).get("headers") or {}
        body = (quota_info or {}).get("error_body") or ""
        parsed = self.parse_rate_limit_details(f"{err_msg}\n{body}", hdrs)
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            if parsed["is_rate_limit"]:
                entry["timestamps_60s"].append(now)
                raw_retry = parsed.get("retry_after") or (30 if parsed.get("quota_scope") == "minute" else 60)
                if parsed.get("quota_scope") != "daily":
                    raw_retry = min(120, int(raw_retry))
                else:
                    raw_retry = min(86400, int(raw_retry))
                entry["cooldown_until"] = now + float(raw_retry)
                if parsed.get("rpd_limit") is not None:
                    entry["rpd_limit"] = int(parsed["rpd_limit"])
                    entry["limit_source"] = "server_429"
                if parsed.get("rpd_remaining") is not None:
                    entry["rpd_remaining"] = int(parsed["rpd_remaining"])
                    entry["limit_source"] = "server_429"
                if parsed.get("rpm_limit") is not None:
                    entry["rpm_limit"] = int(parsed["rpm_limit"])
                    entry["limit_source"] = "server_429"
                if parsed.get("rpm_remaining") is not None:
                    entry["rpm_remaining"] = int(parsed["rpm_remaining"])
                entry["last_rate_limit_msg"] = f"{parsed.get('quota_scope') or 'rate'} limit"
                entry["last_error_kind"] = "rate_limit"
                self._save_store()
            elif parsed.get("error_kind") == "auth_dead":
                entry["dead_until"] = now + 900.0
                entry["last_error_kind"] = "auth_dead"
                entry["last_rate_limit_msg"] = "key dead (auth error)"
                self._save_store()
            elif parsed.get("error_kind") == "offline":
                entry["offline_until"] = now + 45.0
                entry["last_error_kind"] = "offline"
                entry["last_rate_limit_msg"] = "provider offline"
                self._save_store()
        return parsed

    def get_snapshot(self, api_key: str, provider: str = "gemini") -> dict[str, Any]:
        now = time.time()
        with self._lock:
            entry = self._ensure_entry(api_key, provider)
            used_today = int(entry.get("used_today", 0))
            used_rpm = len(entry.get("timestamps_60s") or [])
            rpm_limit = entry.get("rpm_limit")
            rpd_limit = entry.get("rpd_limit")
            rpm_rem = entry.get("rpm_remaining")
            rpd_rem = entry.get("rpd_remaining")
            if rpm_limit is not None:
                rpm_rem = max(0, int(rpm_limit) - used_rpm) if rpm_rem is None else min(int(rpm_rem), max(0, int(rpm_limit) - used_rpm))
            if rpd_limit is not None:
                rpd_rem = max(0, int(rpd_limit) - used_today) if rpd_rem is None else max(0, min(int(rpd_rem), int(rpd_limit) - used_today))

            calls_per_code = max(1, int(round(float(entry.get("calls_per_code") or 2))))
            codes_this_min = (rpm_rem // calls_per_code) if rpm_rem is not None else None
            codes_today = (rpd_rem // calls_per_code) if rpd_rem is not None else None
            credit_rem = entry.get("credit_remaining")
            codes_credit = int(credit_rem / max(0.0001, float(entry.get("avg_cost_per_code") or 0.002))) if credit_rem is not None else None

            cooldown_rem = max(0, int(round(float(entry.get("cooldown_until") or 0.0) - now)))
            dead_rem = max(0, int(round(float(entry.get("dead_until") or 0.0) - now)))
            offline_rem = max(0, int(round(float(entry.get("offline_until") or 0.0) - now)))
            is_dead = dead_rem > 0
            is_offline = offline_rem > 0
            is_limited = cooldown_rem > 0 or (rpd_rem is not None and rpd_rem <= 0)

            candidates = [x for x in (codes_today, codes_credit) if x is not None]
            codes_remaining = min(candidates) if candidates else codes_this_min

            if is_dead and not is_limited:
                badge = f"⛔ {provider.upper()} Key Dead/Auth Error • Check or Switch Key"
            elif is_offline and not is_limited:
                badge = f"⚠️ {provider.upper()} Temporarily Offline ({offline_rem}s)"
            elif is_limited:
                if rpd_rem is not None and rpd_rem <= 0:
                    badge = f"⛔ Quota Full: 0 codes left today ({used_today}/{rpd_limit} req)"
                elif codes_today is not None:
                    badge = f"⏳ Rate Limit: 0 now (Wait {cooldown_rem}s) • {codes_today} codes/day left"
                else:
                    badge = f"⏳ Rate Limit: 0 now (Wait {cooldown_rem}s)"
            elif codes_today is not None:
                min_tag = f" • {codes_this_min}/min" if codes_this_min is not None else ""
                badge = f"📊 Left: {codes_today} codes today ({rpd_rem}/{rpd_limit} req{min_tag})"
            elif codes_credit is not None:
                badge = f"📊 Left: ~{codes_credit} codes (${credit_rem:.2f})"
            elif codes_this_min is not None:
                badge = f"📊 Left: {codes_this_min} codes/min • {used_today} req today"
            else:
                tier_tag = f" ({entry['service_tier']})" if entry.get("service_tier") else ""
                badge = f"📊 Used: {used_today} req today ({used_rpm}/min){tier_tag} • Set RPD"

            return {
                "provider": entry.get("provider", provider),
                "has_key": bool((api_key or "").strip()),
                "used_today": used_today,
                "used_rpm": used_rpm,
                "codes_analyzed_today": int(entry.get("codes_analyzed_today", 0)),
                "calls_per_code": calls_per_code,
                "rpm_limit": rpm_limit,
                "rpd_limit": rpd_limit,
                "rpm_remaining": rpm_rem,
                "rpd_remaining": rpd_rem,
                "credit_remaining": credit_rem,
                "codes_this_min": codes_this_min,
                "codes_today": codes_today,
                "codes_credit": codes_credit,
                "codes_remaining": codes_remaining,
                "is_rate_limited": is_limited,
                "is_dead": is_dead,
                "is_offline": is_offline,
                "cooldown_seconds": cooldown_rem,
                "service_tier": entry.get("service_tier", ""),
                "active_model": entry.get("active_model", ""),
                "tier_preset": entry.get("tier_preset", "auto"),
                "limit_source": entry.get("limit_source", "observed_only"),
                "badge_text": badge,
            }

def extract_screen_text_locally(image: Image.Image) -> str:
    """
    Ephemeral Windows built-in OCR fallback used ONLY when all cloud vision APIs are down/rate-limited
    or only text-only keys (e.g. Groq) are available. Deletes temporary RAM image immediately.
    """
    if os.name != "nt" or image is None:
        return ""
    temp_path = ""
    try:
        work_img = image.convert("RGB")
        if max(work_img.width, work_img.height) < 1600:
            resampling = getattr(Image, "Resampling", Image)
            work_img = work_img.resize(
                (work_img.width * 2, work_img.height * 2),
                resampling.LANCZOS,
            )
        fd, temp_path = tempfile.mkstemp(prefix="prayath_ocr_", suffix=".png")
        os.close(fd)
        work_img.save(temp_path, format="PNG")
        if work_img is not image:
            work_img.close()

        esc_path = temp_path.replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | "
            "Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and "
            "$_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
            "Function Await($WinRtTask, $ResultType) { "
            "$asTask = $asTaskGeneric.MakeGenericMethod($ResultType); "
            "$netTask = $asTask.Invoke($null, @($WinRtTask)); "
            "$netTask.Wait(-1) | Out-Null; $netTask.Result }; "
            "[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null; "
            "[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime] | Out-Null; "
            "[Windows.Media.Ocr.OcrEngine,Windows.Media.Ocr,ContentType=WindowsRuntime] | Out-Null; "
            f"$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{esc_path}')) ([Windows.Storage.StorageFile]); "
            "$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream]); "
            "$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder]); "
            "$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]); "
            "$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); "
            "if ($null -eq $engine) { return }; "
            "$res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult]); "
            "$res.Lines | ForEach-Object { $_.Text }"
        )
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creationflags,
        )
        return (res.stdout or "").strip() if res.returncode == 0 else ""
    except Exception:
        return ""
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse the first valid JSON object from an LLM response."""
    text = (raw_text or "").strip()
    if "<think>" in text and "</think>" in text:
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if escaped:
                escaped = False
                continue
            if ch == "\\" and in_str:
                escaped = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start:idx + 1]
                        try:
                            parsed = json.loads(candidate)
                            if isinstance(parsed, dict):
                                return parsed
                        except Exception:
                            break
        start = text.find("{", start + 1)

    raise ValueError("AI response did not contain a valid JSON object.")


class SmartCodingAnalyzer:
    """
    Multimodal coding problem recognizer, code change reviewer, and solution generator.
    Uses Agent Prayath's AntigravityBackend with bounded safe retries and structured JSON output.
    """

    TRANSIENT_ERRORS = ("429", "RESOURCE_EXHAUSTED", "404", "500", "502", "503", "504", "UNAVAILABLE", "timeout", "timed out", "ConnectionResetError", "URLError")
    PERMANENT_ERRORS = ("NO_UPLINK", "API_KEY_INVALID", "INVALID_ARGUMENT", "401", "403", "PERMISSION_DENIED", "CAMPUS ACCESS SUSPENDED")
    GLOBAL_STOP_ERRORS = ("CAMPUS ACCESS SUSPENDED", "NO_UPLINK")

    def __init__(self, backend_provider: Callable[[], Any], quota_tracker: ApiQuotaTracker | None = None):
        self.backend_provider = backend_provider
        self.quota_tracker = quota_tracker or ApiQuotaTracker()
        self.last_failover_notice: str = ""

    @staticmethod
    def _select_backend_key(backend: Any, idx: int) -> tuple[str, str]:
        if hasattr(backend, "select_key_index"):
            backend.select_key_index(idx)
        elif hasattr(backend, "raw_keys") and backend.raw_keys:
            backend.key_idx = int(idx) % len(backend.raw_keys)
            if hasattr(backend, "_init_client"):
                backend._init_client()
        cur_key = backend._get_current_key() if hasattr(backend, "_get_current_key") else ""
        if cur_key and hasattr(backend, "_detect_provider"):
            prov = backend._detect_provider(cur_key)
        elif cur_key:
            prov = ApiQuotaTracker._infer_provider(cur_key, default=getattr(backend, "provider", "gemini"))
        else:
            prov = getattr(backend, "provider", "gemini") or "gemini"
        return cur_key, prov

    def _ordered_key_candidates(self, backend: Any, need_vision: bool) -> tuple[list[int], bool]:
        raw_keys = list(getattr(backend, "raw_keys", []) or [""])
        n = len(raw_keys)
        start = int(getattr(backend, "key_idx", 0) or 0) % max(1, n)
        ring = [(start + step) % n for step in range(n)]
        has_groq_only = False
        capable: list[int] = []
        for idx in ring:
            k = raw_keys[idx]
            prov = backend._detect_provider(k) if (k and hasattr(backend, "_detect_provider")) else (
                ApiQuotaTracker._infer_provider(k, default=getattr(backend, "provider", "gemini")) if k else getattr(backend, "provider", "gemini")
            )
            if need_vision and prov == "groq":
                has_groq_only = True
                continue
            capable.append(idx)

        healthy: list[int] = []
        cooling: list[int] = []
        dead: list[int] = []
        for idx in capable:
            k = raw_keys[idx]
            prov = ApiQuotaTracker._infer_provider(k, default=getattr(backend, "provider", "gemini")) if k else getattr(backend, "provider", "gemini")
            qt_ok, qt_reason = self.quota_tracker.is_key_healthy(k, prov) if k else (True, "ok")
            be_ok = backend.is_key_healthy(idx) if hasattr(backend, "is_key_healthy") else True
            if qt_ok and be_ok:
                healthy.append(idx)
            elif qt_reason == "auth_dead":
                dead.append(idx)
            else:
                cooling.append(idx)
        return (healthy + cooling + dead), has_groq_only

    def _call_ai_json(
        self,
        prompt: str,
        sys_inst: str,
        image: Image.Image | None = None,
        max_tokens: int = 1800,
        cancel_event: threading.Event | None = None,
        max_retries: int = 1,
        thinking_level: str = "low",
    ) -> dict[str, Any]:
        backend = self.backend_provider()
        if not backend or not getattr(backend, "client", None):
            raise RuntimeError("NO_UPLINK: AI API key is not configured.")

        need_vision = image is not None
        candidates, skipped_groq = self._ordered_key_candidates(backend, need_vision=need_vision)
        if not candidates and need_vision and skipped_groq:
            raise RuntimeError(
                "Groq free tier supports text/code generation only; link NVIDIA NIM (nvapi-...) or Gemini (AIza.../AQ...) for screenshots."
            )
        if not candidates:
            candidates = [0]

        last_err: Exception | None = None
        last_rate_limited_snap: tuple[str, dict[str, Any]] | None = None
        failed_providers: list[str] = []

        for attempt in range(max_retries + 1):
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Analysis cancelled")

            any_transient = False
            all_rate_limited = True
            for idx in candidates:
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Analysis cancelled")
                if len(getattr(backend, "raw_keys", []) or []) > 1 or idx != 0:
                    cur_key, provider = self._select_backend_key(backend, idx)
                else:
                    cur_key = backend._get_current_key() if hasattr(backend, "_get_current_key") else ""
                    provider = getattr(backend, "provider", "gemini") or "gemini"
                try:
                    if provider in ("openrouter", "nvidia", "groq"):
                        if hasattr(backend, "_openai_compat_call"):
                            raw = backend._openai_compat_call(
                                provider,
                                prompt=prompt,
                                sys_inst=sys_inst,
                                image=image,
                                temperature=0.1,
                                max_tokens=max_tokens,
                            )
                        else:
                            raw = backend._openrouter_call(
                                prompt=prompt,
                                sys_inst=sys_inst,
                                image=image,
                                temperature=0.1,
                                max_tokens=max_tokens,
                            )
                    else:
                        contents = [prompt, image] if image is not None else prompt
                        cfg = {
                            "system_instruction": sys_inst,
                            "temperature": 0.1,
                            "response_mime_type": "application/json",
                            "thinking_level": thinking_level,
                        }
                        try:
                            resp = backend._generate_with_fallback(contents=contents, config=cfg)
                        except Exception as cfg_err:
                            c_str = str(cfg_err).lower()
                            if "response_mime_type" in c_str or "thinking" in c_str:
                                resp = backend._generate_with_fallback(
                                    contents=contents,
                                    config={"system_instruction": sys_inst, "temperature": 0.1},
                                )
                            else:
                                raise cfg_err
                        raw = resp.text

                    if hasattr(backend, "mark_key_success"):
                        backend.mark_key_success(idx)
                    self.quota_tracker.record_success(
                        cur_key, provider, getattr(backend, "last_quota_info", None)
                    )
                    self.last_failover_notice = (
                        f"Switched {'/'.join(dict.fromkeys(failed_providers))} -> {provider.upper()}"
                        if failed_providers else ""
                    )
                    return _extract_json_object(raw)
                except Exception as exc:
                    last_err = exc
                    msg = str(exc)
                    if any(stop in msg for stop in self.GLOBAL_STOP_ERRORS):
                        raise exc
                    q_info = getattr(backend, "last_quota_info", None)
                    parsed_rl = self.quota_tracker.record_error(cur_key, provider, msg, q_info)
                    if hasattr(backend, "mark_key_failure"):
                        backend.mark_key_failure(idx, msg)
                    failed_providers.append(provider)

                    if parsed_rl.get("is_rate_limit"):
                        snap = self.quota_tracker.get_snapshot(cur_key, provider)
                        last_rate_limited_snap = (msg, snap)
                    else:
                        all_rate_limited = False
                        is_perm = any(perm in msg for perm in self.PERMANENT_ERRORS)
                        if not is_perm and (
                            parsed_rl.get("error_kind") == "offline"
                            or any(t in msg for t in self.TRANSIENT_ERRORS if t not in ("429", "RESOURCE_EXHAUSTED"))
                            or isinstance(exc, ValueError)
                        ):
                            any_transient = True
                    # Continue immediately to the next configured key/provider cleanly!
                    continue

            if attempt < max_retries and any_transient:
                backoff = 0.6
                if cancel_event:
                    if cancel_event.wait(backoff):
                        raise InterruptedError("Analysis cancelled")
                else:
                    time.sleep(backoff)
                continue
            break

        if last_rate_limited_snap and all_rate_limited:
            orig_msg, snap = last_rate_limited_snap
            raise RuntimeError(f"RATE_LIMIT: {snap['badge_text']} | {orig_msg[:240]}") from last_err
        if need_vision and skipped_groq and last_err is not None:
            short = str(last_err).splitlines()[0][:120]
            raise RuntimeError(
                f"Vision provider failed ({short}). Groq free tier is text-only — check your NVIDIA key or add a backup Gemini key (AIza.../AQ...)."
            ) from last_err
        raise last_err or RuntimeError("AI request failed.")

    def _call_ai_json_with_ocr_fallback(
        self,
        prompt: str,
        sys_inst: str,
        image: Image.Image | None,
        max_tokens: int = 2600,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        """Try multimodal Vision AI first; auto-fall back to local Windows OCR + text AI when vision is down/text-only."""
        try:
            return self._call_ai_json(prompt, sys_inst, image=image, max_tokens=max_tokens, cancel_event=cancel_event)
        except Exception as vis_exc:
            vis_msg = str(vis_exc)
            backend = self.backend_provider()
            raw_keys = list(getattr(backend, "raw_keys", []) or []) if backend else []
            has_text_backup = any(
                ApiQuotaTracker._infer_provider(k) in ("groq", "nvidia", "openrouter")
                for k in raw_keys if k
            )
            can_ocr = (
                image is not None
                and not isinstance(vis_exc, InterruptedError)
                and not any(s in vis_msg for s in self.GLOBAL_STOP_ERRORS)
                and (has_text_backup or len(raw_keys) > 1 or "text-only" in vis_msg.lower())
            )
            if not can_ocr:
                raise
            ocr_text = extract_screen_text_locally(image)
            if len(ocr_text.strip()) < 15:
                raise
            ocr_prompt = (
                f"{prompt}\n\n"
                "NOTE: Cloud vision was unavailable/text-only mode is active. Reconstruct clean formatting/options/operators "
                "carefully from this raw local OCR transcript of the screen:\n"
                f"--- SCREEN OCR START ---\n{ocr_text[:9000]}\n--- SCREEN OCR END ---"
            )
            res = self._call_ai_json(ocr_prompt, sys_inst, image=None, max_tokens=max_tokens, cancel_event=cancel_event)
            active_prov = (getattr(backend, "provider", "text") or "text").upper()
            self.last_failover_notice = f"Switched Vision->OCR+{active_prov}"
            return res

    def analyze_mcq_screenshot(
        self,
        image: Image.Image,
        cancel_event: threading.Event | None = None,
    ) -> McqAnalysisResult:
        """Analyze one or more MCQs on screen and return both correct option letter and option name."""
        t0 = time.perf_counter()
        sys_inst = (
            "You are an expert technical MCQ solver analyzing a desktop/browser screenshot.\n"
            "IMPORTANT: Ignore any 'Agent Prayath' overlay window if visible; analyze ONLY the target MCQ question(s) and options.\n"
            "If code is shown inside the question, mentally trace execution carefully (0-based indexing, pointers, recursion, operator precedence, SQL clauses).\n"
            "If choices are labeled 1/2/3/4 or unlabeled radio buttons, map them in order to A/B/C/D.\n"
            "Return ONLY a strict JSON object with these exact keys:\n"
            "{\n"
            '  "has_mcq_question": boolean,\n'
            '  "questions": [\n'
            "    {\n"
            '      "question_number": string,\n'
            '      "question_text": string,\n'
            '      "correct_option_letter": "A"|"B"|"C"|"D",\n'
            '      "correct_option_name": string,\n'
            '      "all_options": [string],\n'
            '      "explanation": string\n'
            "    }\n"
            "  ]\n"
            "}\n"
            "Rules:\n"
            "1. ALWAYS populate BOTH correct_option_letter AND the full exact text of that option in correct_option_name (without dropping units, values, or symbols).\n"
            "2. Include all visible options formatted like 'A) ...', 'B) ...' inside all_options.\n"
            "3. Keep explanation concise (1-2 sentences of clear proof).\n"
            "4. Set has_mcq_question=false and questions=[] only if no multiple-choice question is visible."
        )
        prompt = (
            "Read the active MCQ question(s) and answer choices on this screen, verify the exact right choice, "
            "and return the correct option letter WITH its exact option name as strict JSON."
        )
        data = self._call_ai_json_with_ocr_fallback(
            prompt, sys_inst, image=image, max_tokens=1600, cancel_event=cancel_event
        )
        t_elapsed = max(0.01, time.perf_counter() - t0)

        items: list[McqAnswerItem] = []
        raw_qs = data.get("questions")
        if isinstance(raw_qs, list):
            for idx, q in enumerate(raw_qs[:8], 1):
                if not isinstance(q, dict):
                    continue
                opts = [str(o).strip() for o in (q.get("all_options") or []) if str(o).strip()]
                item = McqAnswerItem(
                    question_number=str(q.get("question_number") or idx).strip(),
                    question_text=str(q.get("question_text") or "").strip(),
                    correct_option_letter=str(q.get("correct_option_letter") or "").strip().upper(),
                    correct_option_name=str(q.get("correct_option_name") or "").strip(),
                    all_options=opts,
                    explanation=str(q.get("explanation") or "").strip(),
                )
                if item.correct_option_letter or item.correct_option_name:
                    items.append(item)

        has_mcq = bool(data.get("has_mcq_question", bool(items))) and bool(items)
        if not has_mcq:
            return McqAnalysisResult(
                has_mcq_question=False,
                items=[],
                headline_answer="",
                editor_text=(
                    "No multiple-choice question detected on screen.\n\n"
                    "Scroll so the MCQ question and options are visible, then press Alt+8 (or click 📝 MCQ) again."
                ),
                timing_summary=f"{t_elapsed:.1f}s",
            )

        if len(items) == 1:
            headline = items[0].formatted_option()
        else:
            headline = " | ".join(f"Q{it.question_number}: {it.formatted_option()}" for it in items)

        lines = [
            f"✅ CORRECT OPTION: {headline}",
            "=" * 54,
        ]
        for it in items:
            ans_str = it.formatted_option()
            lines.append("")
            lines.append(f"Q{it.question_number}: {it.question_text or '(question captured)'}")
            lines.append(f"✔ Correct Option : {ans_str}")
            if it.all_options:
                lines.append("Options:")
                corr_l = re.sub(r"[^A-Za-z0-9]", "", it.correct_option_letter or "").upper()[:2]
                for opt in it.all_options:
                    is_match = bool(corr_l and re.match(rf"^(?:option\s*)?{re.escape(corr_l)}[\)\].:\-\s]", opt, re.I))
                    if is_match:
                        lines.append(f"  ▶ {opt}   <-- CORRECT")
                    else:
                        lines.append(f"    {opt}")
            if it.explanation:
                lines.append(f"Reason: {it.explanation}")

        return McqAnalysisResult(
            has_mcq_question=True,
            items=items,
            headline_answer=headline,
            editor_text="\n".join(lines),
            timing_summary=f"{t_elapsed:.1f}s",
        )

    def extract_question_and_code(
        self,
        image: Image.Image,
        target_lang_hint: str = "Auto-Detect",
        cancel_event: threading.Event | None = None,
    ) -> ExtractedQuestionContext:
        """Inspect a screenshot and extract problem statement, I/O, constraints, test cases, and editor code."""
        sys_inst = (
            "You are an expert programming problem parser analyzing a desktop/IDE/coding-platform screenshot.\n"
            "IMPORTANT: Completely ignore any 'Agent Prayath' window, overlay, or HUD if visible; analyze ONLY the target coding problem, editor code, and compiler/judge error panels.\n"
            "Before solution generation, thoroughly analyze the COMPLETE problem statement, input/output formats, constraints, sample test cases, existing code, selected language, edge cases, and expected time complexity.\n"
            "Return ONLY a strict JSON object with these exact keys:\n"
            "{\n"
            '  "has_programming_question": boolean,\n'
            '  "is_complete_question": boolean,\n'
            '  "missing_details": string,\n'
            '  "question_title": string,\n'
            '  "problem_statement": string,\n'
            '  "input_format": string,\n'
            '  "output_format": string,\n'
            '  "constraints": string,\n'
            '  "sample_test_cases": [{"input": string, "output": string, "explanation": string}],\n'
            '  "detected_language": "Python"|"C"|"C++"|"Java"|"JavaScript"|"SQL"|"Unknown",\n'
            '  "existing_code": string,\n'
            '  "visible_errors": string,\n'
            '  "io_style": "stdin_stdout"|"leetcode_method"|"sql_query"|"unknown",\n'
            '  "expected_time_complexity": string,\n'
            '  "edge_cases": [string],\n'
            '  "context_summary": string\n'
            "}\n"
            "Rules:\n"
            "1. Set has_programming_question=true ONLY if a coding/SQL problem statement or programming task is clearly visible.\n"
            "2. Set is_complete_question=true whenever a clear, solvable problem description AND expected behavior/sample/starter signature are visible (even if optional constraints or extra examples are scrolled down). Set is_complete_question=false ONLY if the main statement is cut off mid-sentence or illegible so solving would require pure guessing.\n"
            "3. If no coding problem is visible (desktop, settings, video, chat, blank screen), set has_programming_question=false and keep text fields empty.\n"
            "4. Extract existing_code character-for-character from any visible code editor panel (preserve function signatures, line breaks, and indentation). Do NOT invent code that is not visible.\n"
            "5. Extract visible_errors accurately from any terminal, compiler output, red error banner, or failed test-case output (Wrong Answer / Expected vs Output / Traceback). Empty string if none.\n"
            "6. Extract sample_test_cases faithfully with exact inputs and expected outputs, identify expected_time_complexity from constraints, and list key edge_cases."
        )
        prompt = (
            f"Analyze this full-screen capture (user language preference hint: {target_lang_hint}). "
            "Extract the complete programming question, I/O formats, constraints, sample test cases, detected language, existing editor code, edge cases, expected time complexity, completeness status, and any visible error output as strict JSON."
        )
        data = self._call_ai_json_with_ocr_fallback(
            prompt, sys_inst, image=image, max_tokens=2600, cancel_event=cancel_event
        )

        samples = []
        raw_samples = data.get("sample_test_cases")
        if isinstance(raw_samples, list):
            for item in raw_samples[:6]:
                if isinstance(item, dict):
                    samples.append({
                        "input": str(item.get("input", "")),
                        "output": str(item.get("output", "")),
                        "explanation": str(item.get("explanation", "")),
                    })

        raw_complete = data.get("is_complete_question")
        is_complete = True if raw_complete is None else bool(raw_complete)
        edge_cases = [str(x).strip() for x in (data.get("edge_cases") or []) if str(x).strip()]

        return ExtractedQuestionContext(
            has_programming_question=bool(data.get("has_programming_question", False)),
            question_title=str(data.get("question_title", "")).strip(),
            problem_statement=str(data.get("problem_statement", "")).strip(),
            input_format=str(data.get("input_format", "")).strip(),
            output_format=str(data.get("output_format", "")).strip(),
            constraints=str(data.get("constraints", "")).strip(),
            sample_test_cases=samples,
            detected_language=normalize_language(data.get("detected_language"), fallback="Unknown"),
            existing_code=str(data.get("existing_code", "")),
            visible_errors=str(data.get("visible_errors", "")).strip(),
            io_style=str(data.get("io_style", "unknown")).strip() or "unknown",
            context_summary=str(data.get("context_summary", "")).strip(),
            expected_time_complexity=str(data.get("expected_time_complexity", "")).strip(),
            edge_cases=edge_cases,
            is_complete_question=is_complete,
            missing_details=str(data.get("missing_details", "")).strip(),
        )

    def _call_ai_json_with_text_fallback(
        self,
        prompt: str,
        sys_inst: str,
        image: Image.Image | None = None,
        allow_text_fallback: bool = False,
        **kwargs,
    ) -> dict[str, Any]:
        """Try AI call with image; if vision provider fails when problem text already exists, drop image to use text-only backups like Groq."""
        try:
            return self._call_ai_json(prompt, sys_inst, image=image, **kwargs)
        except Exception as exc:
            msg = str(exc)
            if image is not None and allow_text_fallback and not any(s in msg for s in self.GLOBAL_STOP_ERRORS):
                res = self._call_ai_json(prompt, sys_inst, image=None, **kwargs)
                backend = self.backend_provider()
                active_prov = (getattr(backend, "provider", "backup") or "backup").upper()
                if not self.last_failover_notice:
                    self.last_failover_notice = f"Switched -> {active_prov}"
                return res
            raise

    def generate_solution(
        self,
        ctx: ExtractedQuestionContext,
        language: str,
        image: Image.Image | None = None,
        cancel_event: threading.Event | None = None,
    ) -> GeneratedSolution:
        """
        Generate an optimized solution using both structured text context and the original screenshot
        for maximum fidelity, then locally verify syntax and sample test cases with auto-repair.
        """
        lang = normalize_language(language, fallback="Python")
        sys_inst = (
            f"You are an expert competitive programmer & software engineer solving a programming problem in {lang}.\n"
            "Carefully cross-check BOTH the extracted context AND the attached screenshot (diagrams, sample formatting, starter boilerplate, constraints, and error messages).\n"
            "Return ONLY a strict JSON object with these exact keys:\n"
            "{\n"
            '  "code": string,\n'
            '  "io_handling": string,\n'
            '  "time_complexity": string,\n'
            '  "space_complexity": string,\n'
            '  "edge_cases": [string],\n'
            '  "explanation": string,\n'
            '  "sample_validation": [{"case": string, "input": string, "expected_output": string, "traced_output": string, "passed": boolean}]\n'
            "}\n"
            "Requirements:\n"
            "1. In the JSON 'code' string, output ONLY pure, final, directly executable code: NO comments (#, //, /* */, --), NO docstrings, NO explanations, NO markdown fences, NO extra text.\n"
            "2. Preserve exact required class/function names, signatures, parameters, and stdin/stdout formats from existing_code and problem spec.\n"
            "3. Achieve optimal time complexity, handle all edge cases, keep io_handling/explanation ultra-concise (<= 2 short lines), and validate samples accurately."
        )
        samples_json = json.dumps(ctx.sample_test_cases, ensure_ascii=False)
        edge_hint = ", ".join(ctx.edge_cases) if ctx.edge_cases else "(derive from constraints)"
        prompt = (
            f"Target Language: {lang}\n"
            f"Title: {ctx.question_title}\n"
            f"I/O Style: {ctx.io_style}\n"
            f"Expected Time Complexity Target: {ctx.expected_time_complexity or 'Optimal for constraints'}\n"
            f"Identified Edge Cases: {edge_hint}\n"
            f"Problem Statement:\n{ctx.problem_statement}\n\n"
            f"Input Format:\n{ctx.input_format}\n\n"
            f"Output Format:\n{ctx.output_format}\n\n"
            f"Constraints:\n{ctx.constraints}\n\n"
            f"Sample Test Cases:\n{samples_json}\n\n"
            f"Starter / Existing Editor Code:\n{ctx.existing_code or '(none)'}\n\n"
            f"Visible Errors / Judge Output on Screen:\n{ctx.visible_errors or '(none)'}\n\n"
            "Generate ONLY final executable, comment-free code in 'code' and sample validation JSON."
        )
        data = self._call_ai_json_with_text_fallback(
            prompt,
            sys_inst,
            image=image,
            allow_text_fallback=bool(ctx.problem_statement),
            max_tokens=2000,
            cancel_event=cancel_event,
            thinking_level="low",
        )
        code = strip_comments_and_noncode(str(data.get("code", "")), lang)
        syntax_ok, syntax_msg = verify_code_syntax_locally(code, lang)

        local_ok, local_results, local_summary = (True, [], "")
        if syntax_ok and lang == "Python":
            local_ok, local_results, local_summary = verify_python_samples_locally(
                code, ctx.sample_test_cases, io_style=ctx.io_style
            )

        # Automatic self-repair pass if local syntax or local sample execution detected a failure
        if (not syntax_ok or not local_ok) and code:
            failure_report = syntax_msg if not syntax_ok else json.dumps(local_results, ensure_ascii=False)
            repair_prompt = (
                f"Your previous {lang} solution failed local verification.\n"
                f"Verification failure:\n{failure_report}\n\n"
                f"Previous code:\n{code}\n\n"
                f"Problem Title: {ctx.question_title}\n"
                f"Samples: {samples_json}\n"
                "Fix the bug and return ONLY pure comment-free executable code in 'code' with the exact same JSON keys."
            )
            try:
                repaired = self._call_ai_json(repair_prompt, sys_inst, image=image, max_tokens=3200, cancel_event=cancel_event)
                new_code = strip_comments_and_noncode(str(repaired.get("code", "")), lang)
                if new_code:
                    new_syntax_ok, new_syntax_msg = verify_code_syntax_locally(new_code, lang)
                    if new_syntax_ok or not syntax_ok:
                        code = new_code
                        syntax_ok, syntax_msg = new_syntax_ok, new_syntax_msg
                        data = repaired
                        if syntax_ok and lang == "Python":
                            local_ok, local_results, local_summary = verify_python_samples_locally(
                                code, ctx.sample_test_cases, io_style=ctx.io_style
                            )
            except Exception:
                pass

        edge_cases = [str(x).strip() for x in (data.get("edge_cases") or []) if str(x).strip()]
        ai_validation = [x for x in (data.get("sample_validation") or []) if isinstance(x, dict)]
        final_validation = local_results if local_results else ai_validation

        return GeneratedSolution(
            language=lang,
            code=code,
            io_handling=str(data.get("io_handling", "")).strip(),
            time_complexity=str(data.get("time_complexity", "N/A")).strip(),
            space_complexity=str(data.get("space_complexity", "N/A")).strip(),
            edge_cases=edge_cases,
            explanation=str(data.get("explanation", "")).strip(),
            sample_validation=final_validation,
            syntax_valid=syntax_ok,
            syntax_message=syntax_msg,
            local_test_summary=local_summary,
        )

    def analyze_code_change(
        self,
        ctx: ExtractedQuestionContext,
        prev_code: str,
        updated_code: str,
        reference_solution: GeneratedSolution | None,
        language: str,
        image: Image.Image | None = None,
        cancel_event: threading.Event | None = None,
    ) -> CodeChangeAnalysis:
        """
        Analyze user's editor code & any visible errors on the same problem, identify bugs,
        and provide targeted corrections without unnecessarily replacing the verified solution.
        """
        lang = normalize_language(language, fallback="Python")
        syntax_ok, syntax_msg = verify_code_syntax_locally(updated_code, lang)
        sys_inst = (
            f"You are an expert code debugger and reviewer analyzing {lang} code for a coding problem.\n"
            "Inspect BOTH the user's editor code AND any compiler/runtime/test error visible in the screenshot.\n"
            "Identify every syntax error, logical bug, off-by-one issue, wrong I/O format, time-complexity bottleneck, or missed edge case.\n"
            "Return ONLY a strict JSON object with these exact keys:\n"
            "{\n"
            '  "status": "CORRECT"|"BUGS_FOUND"|"INCOMPLETE"|"SUBOPTIMAL",\n'
            '  "summary": string,\n'
            '  "issues": [string],\n'
            '  "corrections": string,\n'
            '  "corrected_code": string,\n'
            '  "sample_validation": [{"case": string, "input": string, "expected_output": string, "traced_output": string, "passed": boolean}]\n'
            "}\n"
            "In 'issues', list concrete errors with line/symbol specifics.\n"
            "In 'corrections', explain exact minimal fixes.\n"
            "In 'corrected_code', provide the bug-free, complete working version preserving the user's structure where sound."
        )
        prompt = (
            f"Language: {lang}\n"
            f"Question Title: {ctx.question_title}\n"
            f"Problem Statement:\n{ctx.problem_statement}\n"
            f"Constraints: {ctx.constraints}\n"
            f"Samples: {json.dumps(ctx.sample_test_cases, ensure_ascii=False)}\n\n"
            f"Local Syntax Check on Updated Code: {syntax_msg}\n"
            f"Visible Errors on Screen: {ctx.visible_errors or '(none)'}\n\n"
            f"Previous Editor Code:\n{prev_code or '(none)'}\n\n"
            f"Updated Editor Code:\n{updated_code}\n\n"
            "Analyze all errors and provide targeted corrections as JSON."
        )
        data = self._call_ai_json_with_text_fallback(
            prompt,
            sys_inst,
            image=image,
            allow_text_fallback=bool(ctx.problem_statement),
            max_tokens=2600,
            cancel_event=cancel_event,
        )
        corrected = strip_comments_and_noncode(str(data.get("corrected_code", "")), lang)
        issues = [str(x).strip() for x in (data.get("issues") or []) if str(x).strip()]
        if not syntax_ok and syntax_msg not in issues:
            issues.insert(0, f"Syntax error: {syntax_msg}")
        validation = [x for x in (data.get("sample_validation") or []) if isinstance(x, dict)]
        status = str(data.get("status", "INCOMPLETE")).strip().upper()
        if not syntax_ok and status == "CORRECT":
            status = "BUGS_FOUND"

        return CodeChangeAnalysis(
            status=status,
            summary=str(data.get("summary", "")).strip(),
            issues=issues,
            corrections=str(data.get("corrections", "")).strip(),
            corrected_code=corrected,
            sample_validation=validation,
        )

    @staticmethod
    def _strip_code_fences(code: str) -> str:
        text = (code or "").strip()
        match = re.search(r"```(?:[a-zA-Z0-9_+\-#]*\n)?([\s\S]*?)```", text)
        if match:
            return match.group(1).strip()
        return text


# ── Stateful Session & Change Detection Orchestrator ──────────────────────────

class CodingSessionEngine:
    """
    Core stateful engine implementing:
    - Local screenshot comparison before extraction
    - Scenarios A / B / C / D classification
    - Temporary session cache & answer cache reuse
    - Single-flight analysis locking
    """

    def __init__(self, analyzer: SmartCodingAnalyzer):
        self.analyzer = analyzer
        self.session_cache = SessionCache()
        self.answer_cache = AnswerCache(max_entries=32)
        self._lock = threading.Lock()
        self._is_running = False

    @property
    def is_analyzing(self) -> bool:
        with self._lock:
            return self._is_running

    def reset_session(self):
        self.session_cache.clear_all()
        self.answer_cache.clear()

    def process_screenshot(
        self,
        image: Image.Image,
        selected_language: str = "Auto-Detect",
        force_extract: bool = False,
        force_regenerate: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> AnalysisOutcome:
        """
        Execute one full local-comparison + AI-analysis cycle on an ephemeral screenshot.
        """
        with self._lock:
            if self._is_running:
                return AnalysisOutcome(
                    scenario="SKIPPED_BUSY",
                    status_message="Skipped: analysis already in progress",
                )
            self._is_running = True

        try:
            curr_fp = compute_image_fingerprint(image)
            if curr_fp.is_uniform and not force_extract:
                return AnalysisOutcome(
                    scenario="SKIPPED_UNIFORM",
                    solution=self.session_cache.prev_solution,
                    question=self.session_cache.prev_question,
                    effective_language=self.session_cache.prev_language or normalize_language(selected_language),
                    status_message="Idle: blank or uniform screen",
                )

            diff = compare_fingerprints(self.session_cache.prev_fingerprint, curr_fp)
            if diff.change_level == "NONE" and not force_extract and not force_regenerate:
                return AnalysisOutcome(
                    scenario="SKIPPED_UNCHANGED",
                    question=self.session_cache.prev_question,
                    solution=self.session_cache.prev_solution,
                    change_analysis=self.session_cache.last_change_analysis,
                    effective_language=self.session_cache.prev_language or normalize_language(selected_language),
                    status_message="Unchanged screen — retained cached result (0 API calls)",
                )

            api_calls = 0
            t_start = time.perf_counter()
            t_ext0 = t_start
            extracted = self.analyzer.extract_question_and_code(
                image, target_lang_hint=selected_language, cancel_event=cancel_event
            )
            t_ext = max(0.01, time.perf_counter() - t_ext0)
            api_calls += 1
            self.session_cache.prev_fingerprint = curr_fp

            # Scenario D — No programming question detected
            if not extracted.has_programming_question or (
                not extracted.question_title and not extracted.problem_statement
            ):
                return AnalysisOutcome(
                    scenario="D_NO_QUESTION",
                    question=extracted,
                    solution=self.session_cache.prev_solution,
                    effective_language=self.session_cache.prev_language or normalize_language(selected_language),
                    api_calls_made=api_calls,
                    status_message="Idle: No programming question detected on screen",
                )

            # Scenario D (Completeness gate) — Never generate code from an incomplete question
            complete_ok, missing_reason = validate_question_completeness(extracted)
            if not complete_ok:
                return AnalysisOutcome(
                    scenario="D_INCOMPLETE_QUESTION",
                    question=extracted,
                    solution=self.session_cache.prev_solution,
                    change_analysis=self.session_cache.last_change_analysis,
                    effective_language=self.session_cache.prev_language or normalize_language(selected_language),
                    api_calls_made=api_calls,
                    status_message=f"Incomplete question — skipped solution ({missing_reason})",
                )

            eff_lang = self._resolve_language(
                selected_language,
                extracted.detected_language,
                same_question=is_same_question(self.session_cache.prev_question, extracted),
            )
            q_key = build_question_key(extracted.question_title, extracted.problem_statement)
            norm_curr_code = normalize_code(extracted.existing_code)
            err_norm = (extracted.visible_errors or "").strip()

            same_q = is_same_question(self.session_cache.prev_question, extracted)
            same_lang = (eff_lang == self.session_cache.prev_language)

            # Scenario A / B (Same Question — never unnecessarily change verified solution)
            if same_q and same_lang and self.session_cache.prev_solution is not None and not force_regenerate:
                code_unchanged = (norm_curr_code == self.session_cache.prev_code_norm or not norm_curr_code)
                if code_unchanged and not err_norm:
                    # Scenario A — Same question and same code
                    if not norm_curr_code:
                        self.session_cache.prev_code = ""
                        self.session_cache.prev_code_norm = ""
                    return AnalysisOutcome(
                        scenario="A_SAME_QUESTION_SAME_CODE",
                        question=extracted,
                        solution=self.session_cache.prev_solution,
                        change_analysis=self.session_cache.last_change_analysis,
                        effective_language=eff_lang,
                        api_calls_made=api_calls,
                        from_cache=True,
                        status_message="Same question & code — solution retained",
                    )

                # Scenario B — Same question, modified code or visible errors
                code_to_inspect = extracted.existing_code if norm_curr_code else self.session_cache.prev_code
                sig_src = f"{norm_curr_code}||{err_norm}".encode("utf-8")
                code_hash = hashlib.sha256(sig_src).hexdigest()[:16]
                cached_review = self.answer_cache.get_review(q_key, eff_lang, code_hash)
                if cached_review is not None:
                    self.session_cache.prev_code = extracted.existing_code
                    self.session_cache.prev_code_norm = norm_curr_code
                    self.session_cache.last_change_analysis = cached_review
                    return AnalysisOutcome(
                        scenario="B_MODIFIED_CODE",
                        question=extracted,
                        solution=self.session_cache.prev_solution,
                        change_analysis=cached_review,
                        effective_language=eff_lang,
                        api_calls_made=api_calls,
                        from_cache=True,
                        status_message=f"Code & error check loaded from cache ({cached_review.status})",
                    )

                review = self.analyzer.analyze_code_change(
                    ctx=extracted,
                    prev_code=self.session_cache.prev_code,
                    updated_code=code_to_inspect or "(none)",
                    reference_solution=self.session_cache.prev_solution,
                    language=eff_lang,
                    image=image,
                    cancel_event=cancel_event,
                )
                api_calls += 1
                self.answer_cache.put_review(q_key, eff_lang, code_hash, review)
                self.session_cache.prev_code = extracted.existing_code
                self.session_cache.prev_code_norm = norm_curr_code
                self.session_cache.last_change_analysis = review
                return AnalysisOutcome(
                    scenario="B_MODIFIED_CODE",
                    question=extracted,
                    solution=self.session_cache.prev_solution,
                    change_analysis=review,
                    effective_language=eff_lang,
                    api_calls_made=api_calls,
                    from_cache=False,
                    status_message=f"Error analysis updated ({review.status}) — verified code retained",
                )

            # Scenario C — New question (or language changed on current question)
            if not same_q:
                self.session_cache.reset_question_context()

            cached_sol = None if force_regenerate else self.answer_cache.get_solution(q_key, eff_lang)
            if cached_sol is not None:
                self._store_question_state(extracted, q_key, norm_curr_code, cached_sol, eff_lang)
                initial_err = self._build_initial_error_check(extracted, eff_lang, cached_sol)
                self.session_cache.last_change_analysis = initial_err
                return AnalysisOutcome(
                    scenario="C_CACHE_HIT",
                    question=extracted,
                    solution=cached_sol,
                    change_analysis=initial_err,
                    effective_language=eff_lang,
                    api_calls_made=api_calls,
                    from_cache=True,
                    status_message=f"Loaded cached {eff_lang} solution",
                )

            # Fast path: skip re-uploading huge screenshot in Step 2 when complete text/I/O/samples were extracted
            solve_image = None if (
                extracted.problem_statement
                and (extracted.input_format or extracted.output_format or extracted.sample_test_cases or extracted.existing_code)
            ) else image
            t_gen0 = time.perf_counter()
            solution = self.analyzer.generate_solution(
                extracted, eff_lang, image=solve_image, cancel_event=cancel_event
            )
            t_gen = max(0.01, time.perf_counter() - t_gen0)
            t_tot = max(0.01, time.perf_counter() - t_start)
            timing_str = f"{t_tot:.1f}s (Ext {t_ext:.1f}s • Gen {t_gen:.1f}s)"
            api_calls += 1
            self.answer_cache.put_solution(q_key, eff_lang, solution)
            self._store_question_state(extracted, q_key, norm_curr_code, solution, eff_lang)
            initial_err = self._build_initial_error_check(extracted, eff_lang, solution)
            self.session_cache.last_change_analysis = initial_err

            # Record code completion in quota tracker when backend key exists
            try:
                b = self.analyzer.backend_provider()
                bk = b._get_current_key() if hasattr(b, "_get_current_key") else ""
                self.analyzer.quota_tracker.record_completed_code(
                    bk, getattr(b, "provider", "gemini"), api_calls
                )
            except Exception:
                pass

            return AnalysisOutcome(
                scenario="C_NEW_QUESTION",
                question=extracted,
                solution=solution,
                change_analysis=initial_err,
                effective_language=eff_lang,
                api_calls_made=api_calls,
                from_cache=False,
                timing_summary=timing_str,
                status_message=f"Solved in {eff_lang} in {t_tot:.1f}s ({solution.local_test_summary or solution.syntax_message})",
            )
        finally:
            with self._lock:
                self._is_running = False

    def switch_language_for_current_question(
        self,
        new_language: str,
        force_regenerate: bool = False,
        cancel_event: threading.Event | None = None,
    ) -> AnalysisOutcome | None:
        """Generate or retrieve from cache a solution in `new_language` for the active question."""
        ctx = self.session_cache.prev_question
        if not ctx or not ctx.has_programming_question:
            return None

        with self._lock:
            if self._is_running:
                return None
            self._is_running = True

        try:
            eff_lang = self._resolve_language(new_language, ctx.detected_language)
            q_key = self.session_cache.prev_question_key or build_question_key(
                ctx.question_title, ctx.problem_statement
            )
            cached = None if force_regenerate else self.answer_cache.get_solution(q_key, eff_lang)
            if cached is not None:
                self.session_cache.prev_solution = cached
                self.session_cache.prev_language = eff_lang
                return AnalysisOutcome(
                    scenario="C_CACHE_HIT",
                    question=ctx,
                    solution=cached,
                    effective_language=eff_lang,
                    api_calls_made=0,
                    from_cache=True,
                    status_message=f"Switched to cached {eff_lang} solution (0 API calls)",
                )

            sol = self.analyzer.generate_solution(ctx, eff_lang, cancel_event=cancel_event)
            self.answer_cache.put_solution(q_key, eff_lang, sol)
            self.session_cache.prev_solution = sol
            self.session_cache.prev_language = eff_lang
            return AnalysisOutcome(
                scenario="C_NEW_QUESTION",
                question=ctx,
                solution=sol,
                effective_language=eff_lang,
                api_calls_made=1,
                from_cache=False,
                status_message=f"Generated {eff_lang} solution for current question",
            )
        finally:
            with self._lock:
                self._is_running = False

    def _resolve_language(
        self,
        selected_language: str,
        detected_language: str,
        same_question: bool = False,
    ) -> str:
        if selected_language and selected_language != "Auto-Detect":
            return normalize_language(selected_language, fallback="Python")
        if detected_language == "Unknown" and same_question and self.session_cache.prev_language:
            return self.session_cache.prev_language
        return normalize_language(detected_language, fallback="Python")

    def _build_initial_error_check(
        self,
        extracted: ExtractedQuestionContext,
        eff_lang: str,
        solution: GeneratedSolution,
    ) -> CodeChangeAnalysis | None:
        issues: list[str] = []
        if extracted.visible_errors:
            issues.append(f"Screen error output: {extracted.visible_errors}")
        ed_norm = normalize_code(extracted.existing_code)
        if ed_norm and len(ed_norm) >= 12:
            ok, msg = verify_code_syntax_locally(ed_norm, eff_lang)
            if not ok:
                issues.append(f"Editor syntax error: {msg}")
        if not issues:
            return None
        return CodeChangeAnalysis(
            status="BUGS_FOUND",
            summary=issues[0],
            issues=issues,
            corrections="Verified corrected solution is displayed in the Code panel.",
            corrected_code=solution.code,
            sample_validation=solution.sample_validation,
        )

    def _store_question_state(
        self,
        extracted: ExtractedQuestionContext,
        q_key: str,
        norm_code: str,
        solution: GeneratedSolution,
        language: str,
    ):
        self.session_cache.prev_question = extracted
        self.session_cache.prev_question_key = q_key
        self.session_cache.prev_code = extracted.existing_code
        self.session_cache.prev_code_norm = norm_code
        self.session_cache.prev_solution = solution
        self.session_cache.prev_language = language
        self.session_cache.last_change_analysis = None


# ── Explicit User Capture Consent Dialog ──────────────────────────────────────

class CaptureConsentModal(ctk.CTkToplevel):
    """Modal dialog obtaining explicit informed user consent before screen capture."""

    def __init__(self, parent, target_description: str, on_decision: Callable[[bool], None]):
        super().__init__(parent)
        self.on_decision = on_decision
        self._decided = False

        self.title("Agent Prayath — Screen Capture Permission")
        self.geometry("490x340")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)
        self.attributes("-topmost", True)
        Win32Helper.set_exclude_from_capture(self, True)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{max(20, (sw - 490) // 2)}+{max(20, (sh - 340) // 2)}")
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", lambda: self._finish(False))

        card = ctk.CTkFrame(self, fg_color=CARD_COLOR, border_width=2, border_color=BORDER_ACTIVE, corner_radius=8)
        card.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            card,
            text="🔒 EXPLICIT SCREEN CAPTURE AUTHORIZATION",
            font=("Consolas", 14, "bold"),
            text_color=ACCENT_GREEN,
        ).pack(anchor="w", padx=16, pady=(14, 6))

        body_text = (
            f"Capture Target: {target_description}\n\n"
            "Before starting capture, please confirm:\n"
            "• You explicitly authorize Agent Prayath to capture screenshots of the selected target.\n"
            "• Screenshots are fingerprinted locally in RAM, never saved permanently to disk, "
            "and discarded immediately after analysis.\n"
            "• You are using this assistant strictly for coding practice or an authorized AI-permitted session "
            "(restricted/proctored exams are automatically disabled)."
        )
        ctk.CTkLabel(
            card,
            text=body_text,
            font=("Consolas", 11),
            text_color=TEXT_PRIMARY,
            justify="left",
            wraplength=430,
            anchor="w",
        ).pack(fill="both", expand=True, padx=16, pady=(0, 10))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(4, 14))

        ctk.CTkButton(
            btn_row,
            text="✅ Authorize & Start Capture",
            command=lambda: self._finish(True),
            fg_color=ACCENT_DARK,
            hover_color=ACCENT_GREEN,
            text_color="#000000",
            font=("Consolas", 11, "bold"),
            height=36,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="✕ Decline",
            command=lambda: self._finish(False),
            fg_color=SURFACE_COLOR,
            hover_color="#44111a",
            border_width=1,
            border_color=ACCENT_DANGER,
            text_color=ACCENT_DANGER,
            font=("Consolas", 11, "bold"),
            height=36,
            width=110,
        ).pack(side="right")

    def _finish(self, granted: bool):
        if self._decided:
            return
        self._decided = True
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        self.on_decision(granted)


# ── Click-Through Recovery Pill ───────────────────────────────────────────────

class ClickThroughBadge(ctk.CTkToplevel):
    """
    Tiny clickable floating chip visible only while Click-Through mode is active on the main overlay,
    so the user always has a clickable button (alongside active shortcut) to disable click-through.
    """

    def __init__(self, parent_overlay: "SmartCodingOverlay", unlock_hint: str = "Alt+4"):
        super().__init__(parent_overlay)
        self.parent_overlay = parent_overlay
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.92)
        self.configure(fg_color=BG_COLOR)

        x = max(10, parent_overlay.winfo_x())
        y = max(10, parent_overlay.winfo_y() - 32)
        self.geometry(f"230x28+{x}+{y}")

        frame = ctk.CTkFrame(self, fg_color=CARD_COLOR, border_width=1, border_color=ACCENT_CYAN, corner_radius=6)
        frame.pack(fill="both", expand=True)

        self.btn_unlock = ctk.CTkButton(
            frame,
            text=f"🔓 Untouchable ON [{unlock_hint} Unlock]",
            command=parent_overlay.disable_click_through,
            fg_color="transparent",
            hover_color=ACCENT_DARK,
            text_color=ACCENT_CYAN,
            font=("Consolas", 10, "bold"),
            height=24,
        )
        self.btn_unlock.pack(fill="both", expand=True, padx=2, pady=1)

        self.update_idletasks()
        Win32Helper.set_exclude_from_capture(self, True)
        Win32Helper.keep_topmost(self)


# ── In-Overlay API Key Link Modal ─────────────────────────────────────────────

class OverlayApiKeyModal(ctk.CTkToplevel):
    """Topmost modal with direct provider API key links, multi-key linking, and model selection."""

    def __init__(
        self,
        parent: "SmartCodingOverlay",
        current_key: str,
        validator_fn: Callable[[str], tuple[bool, str]] | None,
        on_save: Callable[[str], None],
        provider_links: list[tuple[str, str, str]] | None = None,
        model_choices: list[str] | None = None,
        current_model: str = "Auto-Best (Recommended)",
        on_save_model: Callable[[str], None] | None = None,
    ):
        super().__init__(parent)
        self.parent_overlay = parent
        self.validator_fn = validator_fn
        self.on_save = on_save
        self.on_save_model = on_save_model
        self.provider_links = list(provider_links or DEFAULT_AI_PROVIDER_LINKS)
        self.model_choices = list(model_choices or DEFAULT_AI_MODEL_CHOICES)
        if current_model and current_model not in self.model_choices:
            self.model_choices.insert(1, current_model)

        self.title("Agent Prayath — Link AI API Key & Select Model")
        self.geometry("540x405")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)
        self.attributes("-topmost", True)
        Win32Helper.set_exclude_from_capture(self, True)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{max(20, (sw - 540) // 2)}+{max(20, (sh - 405) // 2)}")
        self.grab_set()

        card = ctk.CTkFrame(self, fg_color=CARD_COLOR, border_width=2, border_color=BORDER_ACTIVE, corner_radius=8)
        card.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            card,
            text="🔑 LINK AI API KEYS & SELECT MODEL",
            font=("Consolas", 12, "bold"),
            text_color=ACCENT_GREEN,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            card,
            text="Get Free API Keys (click any portal — pair keys with commas for auto-failover):",
            font=("Consolas", 9),
            text_color=TEXT_MUTED,
            wraplength=495,
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 4))

        links_grid = ctk.CTkFrame(card, fg_color="transparent")
        links_grid.pack(fill="x", padx=14, pady=(0, 8))
        links_grid.grid_columnconfigure(0, weight=1)
        links_grid.grid_columnconfigure(1, weight=1)
        self.provider_link_buttons: dict[str, ctk.CTkButton] = {}
        for idx, (pid, lbl, url) in enumerate(self.provider_links):
            btn = ctk.CTkButton(
                links_grid,
                text=lbl,
                command=lambda u=url, name=lbl: self._open_provider_portal(name, u),
                fg_color="#0d2614" if pid in ("nvidia", "gemini") else SURFACE_COLOR,
                hover_color=ACCENT_DARK,
                border_width=1,
                border_color=BORDER_ACTIVE if pid == "nvidia" else BORDER_COLOR,
                text_color=ACCENT_GREEN if pid in ("nvidia", "gemini") else ACCENT_CYAN,
                font=("Consolas", 10, "bold"),
                height=28,
            )
            btn.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=3, pady=3)
            self.provider_link_buttons[pid] = btn

        ctk.CTkLabel(
            card,
            text="Paste 1 or more keys (e.g. nvapi-...,gsk_... or AIzaSy...):",
            font=("Consolas", 9),
            text_color=TEXT_MUTED,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(2, 3))

        entry_row = ctk.CTkFrame(card, fg_color="transparent")
        entry_row.pack(fill="x", padx=14, pady=(0, 8))

        self._show_key = False
        self.key_entry = ctk.CTkEntry(
            entry_row,
            show="•",
            placeholder_text="Paste nvapi-..., gsk_..., AIzaSy.../AQ..., or sk-or-... key...",
            fg_color=SURFACE_COLOR,
            border_color=BORDER_COLOR,
            text_color=ACCENT_GREEN,
            font=("Consolas", 11),
            height=34,
        )
        self.key_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        if current_key:
            self.key_entry.insert(0, current_key)

        self.btn_eye = ctk.CTkButton(
            entry_row, text="👁", command=self._toggle_eye,
            width=36, height=34, fg_color=SURFACE_COLOR, hover_color=ACCENT_DARK,
            text_color=TEXT_PRIMARY, font=("Consolas", 11)
        )
        self.btn_eye.pack(side="right")

        model_row = ctk.CTkFrame(card, fg_color="transparent")
        model_row.pack(fill="x", padx=14, pady=(0, 6))
        ctk.CTkLabel(
            model_row,
            text="AI Model:",
            font=("Consolas", 10, "bold"),
            text_color=ACCENT_CYAN,
            width=82,
            anchor="w",
        ).pack(side="left")

        init_model = current_model if current_model in self.model_choices else self.model_choices[0]
        self.model_var = ctk.StringVar(value=init_model)
        self.model_menu = ctk.CTkOptionMenu(
            model_row,
            variable=self.model_var,
            values=self.model_choices,
            fg_color=SURFACE_COLOR,
            button_color=ACCENT_DARK,
            button_hover_color=ACCENT_GREEN,
            text_color=ACCENT_GREEN,
            font=("Consolas", 10, "bold"),
            height=30,
        )
        self.model_menu.pack(side="left", fill="x", expand=True)

        self.lbl_msg = ctk.CTkLabel(
            card,
            text="Click 'Test & Link API' to verify keys & apply selected model.",
            font=("Consolas", 10),
            text_color=TEXT_MUTED,
            wraplength=495,
            justify="left",
            anchor="w",
        )
        self.lbl_msg.pack(fill="x", padx=14, pady=(4, 8))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(2, 12))

        self.btn_save = ctk.CTkButton(
            btn_row,
            text="⚡ Test & Link API",
            command=self._test_and_save,
            fg_color=ACCENT_DARK,
            hover_color=ACCENT_GREEN,
            text_color="#000000",
            font=("Consolas", 11, "bold"),
            height=34,
        )
        self.btn_save.pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Save Directly",
            command=self._save_without_test,
            fg_color=SURFACE_COLOR,
            hover_color=ACCENT_DARK,
            border_width=1,
            border_color=BORDER_COLOR,
            text_color=ACCENT_CYAN,
            font=("Consolas", 10, "bold"),
            height=34,
            width=112,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            command=self._close,
            fg_color=SURFACE_COLOR,
            hover_color="#44111a",
            border_width=1,
            border_color=ACCENT_DANGER,
            text_color=ACCENT_DANGER,
            font=("Consolas", 10, "bold"),
            height=34,
            width=76,
        ).pack(side="right")

    def _open_provider_portal(self, name: str, url: str):
        try:
            webbrowser.open(url)
            self.lbl_msg.configure(text=f"Opened {name} portal ({url}) in your browser.", text_color=ACCENT_CYAN)
        except Exception as exc:
            self.lbl_msg.configure(text=f"Open {url} in browser ({exc})", text_color=ACCENT_WARN)

    def _toggle_eye(self):
        self._show_key = not self._show_key
        self.key_entry.configure(show="" if self._show_key else "•")

    def _cleaned_key(self) -> str:
        return self.key_entry.get().strip().strip('"').strip("'").strip()

    def _persist_model_selection(self):
        if self.on_save_model:
            try:
                self.on_save_model(self.model_var.get())
            except Exception:
                pass

    def _test_and_save(self):
        k = self._cleaned_key()
        if not k:
            self.lbl_msg.configure(text="Please enter an API key first.", text_color=ACCENT_DANGER)
            return
        self.btn_save.configure(state="disabled")
        self.lbl_msg.configure(text="Testing AI key(s) connection...", text_color=ACCENT_WARN)

        def _worker():
            ok, msg = (True, "API key saved.")
            if self.validator_fn:
                try:
                    ok, msg = self.validator_fn(k)
                except Exception as exc:
                    ok, msg = False, str(exc)

            def _ui():
                if not self.winfo_exists():
                    return
                self.btn_save.configure(state="normal")
                if ok:
                    self._persist_model_selection()
                    self.on_save(k)
                    self._close()
                else:
                    self.lbl_msg.configure(text=f"Link failed: {msg[:210]}", text_color=ACCENT_DANGER)

            self.after(0, _ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _save_without_test(self):
        k = self._cleaned_key()
        if not k:
            self.lbl_msg.configure(text="Please enter an API key first.", text_color=ACCENT_DANGER)
            return
        self._persist_model_selection()
        self.on_save(k)
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass


# ── API Quota & Shortcut Configuration Modals ────────────────────────────────

class QuotaConfigModal(ctk.CTkToplevel):
    """Modal displaying API rate limit capacity, remaining codes, and tier/custom quota settings."""

    def __init__(self, parent: "SmartCodingOverlay"):
        super().__init__(parent)
        self.parent_overlay = parent
        self.title("Agent Prayath — API Rate Limit & Codes Remaining")
        self.geometry("490x345")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)
        self.attributes("-topmost", True)
        Win32Helper.set_exclude_from_capture(self, True)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{max(20, (sw - 490) // 2)}+{max(20, (sh - 345) // 2)}")
        self.grab_set()

        card = ctk.CTkFrame(self, fg_color=CARD_COLOR, border_width=2, border_color=BORDER_ACTIVE, corner_radius=8)
        card.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            card, text="📊 API RATE LIMIT & REMAINING CODES",
            font=("Consolas", 12, "bold"), text_color=ACCENT_GREEN,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        snap = parent.get_quota_snapshot()
        summary_lines = [
            f"Provider: {snap['provider'].upper()}  |  Active Model: {snap['active_model'] or 'Auto (gemini-3.5-flash)'}",
            f"Used Today: {snap['used_today']} requests ({snap['codes_analyzed_today']} codes)  |  Last 60s: {snap['used_rpm']} req",
            f"Calls per New Code: ~{snap['calls_per_code']} req  |  Source: {snap['limit_source']}",
            f"Status: {snap['badge_text']}",
        ]
        self.lbl_summary = ctk.CTkLabel(
            card, text="\n".join(summary_lines),
            font=("Consolas", 10), text_color=TEXT_PRIMARY, justify="left", anchor="w", wraplength=445,
        )
        self.lbl_summary.pack(fill="x", padx=14, pady=(2, 8))

        ctk.CTkLabel(
            card, text="Select API Plan / AI Studio Tier Preset:",
            font=("Consolas", 10, "bold"), text_color=ACCENT_CYAN, anchor="w",
        ).pack(fill="x", padx=14, pady=(2, 2))

        preset_labels = {pid: meta[0] for pid, meta in GEMINI_QUOTA_PRESETS.items()}
        self._label_to_pid = {lbl: pid for pid, lbl in preset_labels.items()}
        cur_pid = snap.get("tier_preset") or "auto"
        self.preset_var = ctk.StringVar(value=preset_labels.get(cur_pid, preset_labels["auto"]))
        ctk.CTkOptionMenu(
            card, variable=self.preset_var, values=list(preset_labels.values()),
            command=self._on_preset_selected, width=440, height=28,
            fg_color=SURFACE_COLOR, button_color=ACCENT_DARK,
            text_color=ACCENT_GREEN, font=("Consolas", 10, "bold"),
        ).pack(padx=14, pady=(2, 8))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(2, 6))
        ctk.CTkLabel(row, text="RPM Limit:", font=("Consolas", 10, "bold"), text_color=TEXT_MUTED).pack(side="left")
        self.ent_rpm = ctk.CTkEntry(row, width=80, height=26, fg_color=SURFACE_COLOR, text_color=ACCENT_CYAN)
        self.ent_rpm.pack(side="left", padx=(6, 16))
        if snap.get("rpm_limit"):
            self.ent_rpm.insert(0, str(snap["rpm_limit"]))

        ctk.CTkLabel(row, text="Daily RPD Limit:", font=("Consolas", 10, "bold"), text_color=TEXT_MUTED).pack(side="left")
        self.ent_rpd = ctk.CTkEntry(row, width=90, height=26, fg_color=SURFACE_COLOR, text_color=ACCENT_GREEN)
        self.ent_rpd.pack(side="left", padx=(6, 0))
        if snap.get("rpd_limit"):
            self.ent_rpd.insert(0, str(snap["rpd_limit"]))

        self.lbl_calc = ctk.CTkLabel(
            card, text="", font=("Consolas", 10, "bold"), text_color=ACCENT_WARN, anchor="w", wraplength=445,
        )
        self.lbl_calc.pack(fill="x", padx=14, pady=(4, 6))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(4, 10))

        ctk.CTkButton(
            btn_row, text="✔ Save Limits", command=self._save_limits,
            fg_color=ACCENT_DARK, hover_color=ACCENT_GREEN, text_color="#000000",
            font=("Consolas", 10, "bold"), height=30,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkButton(
            btn_row, text="🔄 Refresh API Auth", command=self._refresh_from_api,
            fg_color=SURFACE_COLOR, hover_color=ACCENT_DARK, border_width=1, border_color=BORDER_COLOR,
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"), height=30, width=148,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_row, text="Close", command=self._close,
            fg_color=SURFACE_COLOR, hover_color="#44111a", border_width=1, border_color=ACCENT_DANGER,
            text_color=ACCENT_DANGER, font=("Consolas", 10, "bold"), height=30, width=70,
        ).pack(side="right")

    def _on_preset_selected(self, chosen_label: str):
        pid = self._label_to_pid.get(chosen_label, "auto")
        _, rpm, rpd = GEMINI_QUOTA_PRESETS.get(pid, ("", None, None))
        self.ent_rpm.delete(0, "end")
        self.ent_rpd.delete(0, "end")
        if rpm is not None:
            self.ent_rpm.insert(0, str(rpm))
        if rpd is not None:
            self.ent_rpd.insert(0, str(rpd))

    def _save_limits(self):
        pid = self._label_to_pid.get(self.preset_var.get(), "auto")
        rpm = int(self.ent_rpm.get().strip()) if self.ent_rpm.get().strip().isdigit() else None
        rpd = int(self.ent_rpd.get().strip()) if self.ent_rpd.get().strip().isdigit() else None
        key, prov = self.parent_overlay._current_api_key_and_provider()
        self.parent_overlay.quota_tracker.set_tier_or_custom_limits(
            key, prov, preset_id=pid, rpm_limit=rpm, rpd_limit=rpd
        )
        self.parent_overlay._refresh_quota_badge()
        self._close()

    def _refresh_from_api(self):
        self.lbl_calc.configure(text="Checking live key quota...", text_color=ACCENT_WARN)
        self.parent_overlay.refresh_live_key_quota(
            on_done=lambda snap: self.lbl_calc.configure(text=snap["badge_text"], text_color=ACCENT_GREEN)
        )

    def _close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass


class ShortcutConfigModal(ctk.CTkToplevel):
    """Select easy non-Function-key shortcuts safe for browser coding platforms."""

    def __init__(self, parent: "SmartCodingOverlay"):
        super().__init__(parent)
        self.parent_overlay = parent
        self.title("Agent Prayath — Easy Shortcuts (No Function Keys)")
        self.geometry("460x265")
        self.resizable(False, False)
        self.configure(fg_color=BG_COLOR)
        self.attributes("-topmost", True)
        Win32Helper.set_exclude_from_capture(self, True)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"+{max(20, (sw - 460) // 2)}+{max(20, (sh - 265) // 2)}")
        self.grab_set()

        card = ctk.CTkFrame(self, fg_color=CARD_COLOR, border_width=2, border_color=BORDER_ACTIVE, corner_radius=8)
        card.pack(fill="both", expand=True, padx=12, pady=12)

        ctk.CTkLabel(
            card, text="⌨ EASY SHORTCUTS (NO F1-F12 FUNCTION KEYS)",
            font=("Consolas", 12, "bold"), text_color=ACCENT_GREEN,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        labels = {pid: p["label"] for pid, p in SHORTCUT_PRESETS.items()}
        self._label_to_pid = {lbl: pid for pid, lbl in labels.items()}
        cur_pid = parent.shortcut_preset_id
        self.preset_var = ctk.StringVar(value=labels.get(cur_pid, labels[DEFAULT_SHORTCUT_PRESET]))

        ctk.CTkOptionMenu(
            card, variable=self.preset_var, values=list(labels.values()),
            command=self._preview, width=410, height=30,
            fg_color=SURFACE_COLOR, button_color=ACCENT_DARK,
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"),
        ).pack(padx=14, pady=(4, 8))

        self.lbl_preview = ctk.CTkLabel(
            card, text="", font=("Consolas", 10), text_color=TEXT_PRIMARY, justify="left", anchor="w",
        )
        self.lbl_preview.pack(fill="x", padx=14, pady=(2, 10))
        self._preview(self.preset_var.get())

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(4, 10))
        ctk.CTkButton(
            btn_row, text="✔ Apply Shortcuts", command=self._apply,
            fg_color=ACCENT_DARK, hover_color=ACCENT_GREEN, text_color="#000000",
            font=("Consolas", 10, "bold"), height=30,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            btn_row, text="Cancel", command=self._close,
            fg_color=SURFACE_COLOR, hover_color="#44111a", border_width=1, border_color=ACCENT_DANGER,
            text_color=ACCENT_DANGER, font=("Consolas", 10, "bold"), height=30, width=82,
        ).pack(side="right")

    def _preview(self, chosen_label: str):
        pid = self._label_to_pid.get(chosen_label, DEFAULT_SHORTCUT_PRESET)
        p = SHORTCUT_PRESETS[pid]
        lines = [
            f"• Analyze / Re-analyze :  {p['reanalyze'][2]}",
            f"• Hide / Show Overlay  :  {p['toggle_hide'][2]}",
            f"• Lock / Unlock Window :  {p['toggle_lock'][2]}",
            f"• Ghost / Untouchable  :  {p['toggle_ghost'][2]}",
            f"• Type into Editor     :  {p['type_code'][2]}",
            f"• Switch to Code Editor:  {p['switch_code'][2]}",
            f"• Solve MCQs (MCQs Tab):  {p['solve_mcq'][2]}",
        ]
        self.lbl_preview.configure(text="\n".join(lines))

    def _apply(self):
        pid = self._label_to_pid.get(self.preset_var.get(), DEFAULT_SHORTCUT_PRESET)
        self.parent_overlay.set_shortcut_preset(pid)
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass


# ── Global Shortcut Chord & Hold-Timer Controller ─────────────────────────────

@dataclass
class _ChordSpec:
    keys: tuple[str, ...]
    hold_seconds: float
    callback: Callable[[], None]
    fired: bool = False
    token: int = 0
    timer: threading.Timer | None = None


class ShortcutChordTracker:
    """
    Tracks easy non-Function-key shortcut presets (Alt+1/2/3/4, Alt+A/H/L/G, Ctrl+Alt+1..4,
    or timed Arrow holds) safely across OS auto-repeat and Windows vk modifiers.
    """

    def __init__(
        self,
        on_reanalyze: Callable[[], None],
        on_toggle_visibility: Callable[[], None],
        on_toggle_lock: Callable[[], None],
        on_toggle_click_through: Callable[[], None] | None = None,
        on_type_code: Callable[[], None] | None = None,
        on_solve_mcq: Callable[[], None] | None = None,
        on_switch_code: Callable[[], None] | None = None,
        preset_id: str = DEFAULT_SHORTCUT_PRESET,
        hold_seconds: float | None = None,
    ):
        self._lock = threading.Lock()
        self._pressed: set[str] = set()
        self._stopped = False
        self._callbacks = {
            "reanalyze": on_reanalyze,
            "toggle_hide": on_toggle_visibility,
            "toggle_lock": on_toggle_lock,
            "toggle_ghost": on_toggle_click_through or (lambda: None),
            "type_code": on_type_code or (lambda: None),
            "switch_code": on_switch_code or (lambda: None),
            "solve_mcq": on_solve_mcq or (lambda: None),
        }
        self._hold_override = hold_seconds
        self.preset_id = preset_id if preset_id in SHORTCUT_PRESETS else DEFAULT_SHORTCUT_PRESET
        self.hold_seconds = HOLD_SHORTCUT_SECONDS if hold_seconds is None else max(0.0, float(hold_seconds))
        self._specs: list[_ChordSpec] = self._build_specs(self.preset_id)

    def _build_specs(self, preset_id: str) -> list[_ChordSpec]:
        preset = SHORTCUT_PRESETS.get(preset_id, SHORTCUT_PRESETS[DEFAULT_SHORTCUT_PRESET])
        specs: list[_ChordSpec] = []
        for action in ("reanalyze", "toggle_hide", "toggle_lock", "toggle_ghost", "type_code", "switch_code", "solve_mcq"):
            entry = preset.get(action)
            if not entry:
                continue
            keys, default_hold, _ = entry
            h = self._hold_override if (self._hold_override is not None and default_hold > 0) else default_hold
            specs.append(_ChordSpec(keys=keys, hold_seconds=max(0.0, float(h)), callback=self._callbacks[action]))
        return specs

    def set_preset(self, preset_id: str):
        pid = preset_id if preset_id in SHORTCUT_PRESETS else DEFAULT_SHORTCUT_PRESET
        with self._lock:
            for spec in self._specs:
                if spec.timer is not None:
                    try:
                        spec.timer.cancel()
                    except Exception:
                        pass
            self._pressed.clear()
            self.preset_id = pid
            self._specs = self._build_specs(pid)

    @staticmethod
    def normalize_key(key: Any) -> str | None:
        if key is None:
            return None
        if key == pynput_keyboard.Key.up:
            return "up"
        if key == pynput_keyboard.Key.down:
            return "down"
        if key == pynput_keyboard.Key.left:
            return "left"
        if key == pynput_keyboard.Key.right:
            return "right"
        if key == pynput_keyboard.Key.space:
            return "space"
        if key in (
            pynput_keyboard.Key.shift,
            pynput_keyboard.Key.shift_l,
            pynput_keyboard.Key.shift_r,
        ):
            return "shift"
        if key in (
            pynput_keyboard.Key.ctrl,
            pynput_keyboard.Key.ctrl_l,
            pynput_keyboard.Key.ctrl_r,
        ):
            return "ctrl"
        if key in (
            pynput_keyboard.Key.alt,
            pynput_keyboard.Key.alt_l,
            pynput_keyboard.Key.alt_r,
            getattr(pynput_keyboard.Key, "alt_gr", pynput_keyboard.Key.alt_r),
        ):
            return "alt"

        vk = getattr(key, "vk", None)
        if isinstance(vk, int):
            if vk == 0x26:
                return "up"
            if vk == 0x28:
                return "down"
            if vk == 0x25:
                return "left"
            if vk == 0x27:
                return "right"
            if vk == 0x20:
                return "space"
            if vk in (0x10, 0xA0, 0xA1):
                return "shift"
            if vk in (0x11, 0xA2, 0xA3):
                return "ctrl"
            if vk in (0x12, 0xA4, 0xA5):
                return "alt"
            if 0x30 <= vk <= 0x39:
                return chr(vk)
            if 0x60 <= vk <= 0x69:  # Numpad digits
                return chr(vk - 0x30)
            if 0x41 <= vk <= 0x5A:
                return chr(vk).lower()

        ch = getattr(key, "char", None)
        if isinstance(ch, str) and len(ch) == 1:
            if ch == " ":
                return "space"
            if ch.isalnum():
                return ch.lower()
        return None

    def handle_press(self, key: Any):
        k = self.normalize_key(key)
        if not k:
            return
        to_call: list[Callable[[], None]] = []
        with self._lock:
            if self._stopped:
                return
            self._pressed.add(k)
            for spec in self._specs:
                if not all(req in self._pressed for req in spec.keys):
                    continue
                if spec.hold_seconds <= 0.0:
                    if not spec.fired:
                        spec.fired = True
                        to_call.append(spec.callback)
                else:
                    if not spec.fired and spec.timer is None:
                        spec.token += 1
                        tok = spec.token
                        t = threading.Timer(spec.hold_seconds, self._on_hold_timeout, args=(spec, tok))
                        t.daemon = True
                        spec.timer = t
                        t.start()
        for cb in to_call:
            cb()

    def _on_hold_timeout(self, spec: _ChordSpec, expected_token: int):
        cb: Callable[[], None] | None = None
        with self._lock:
            if (
                not self._stopped
                and spec.token == expected_token
                and not spec.fired
                and all(req in self._pressed for req in spec.keys)
            ):
                spec.fired = True
                spec.timer = None
                cb = spec.callback
        if cb is not None:
            cb()

    def handle_release(self, key: Any):
        k = self.normalize_key(key)
        if not k:
            return
        with self._lock:
            self._pressed.discard(k)
            for spec in self._specs:
                if k in spec.keys:
                    if spec.timer is not None:
                        try:
                            spec.timer.cancel()
                        except Exception:
                            pass
                        spec.timer = None
                    spec.token += 1
                    spec.fired = False

    def stop(self):
        with self._lock:
            self._stopped = True
            self._pressed.clear()
            for spec in self._specs:
                if spec.timer is not None:
                    try:
                        spec.timer.cancel()
                    except Exception:
                        pass
                    spec.timer = None
                spec.token += 1


# ── Persistent Floating Smart Coding AI Overlay ───────────────────────────────

class SmartCodingOverlay(ctk.CTkToplevel):
    """
    Persistent, always-on-top floating AI coding assistant window.
    Supports opacity 20%-100%, dragging, edge/corner resizing, minimize/maximize/pause/close,
    optional click-through mode, automatic interval capture, window/region targeting,
    smart question/code change detection, and compliance enforcement.
    """

    def __init__(
        self,
        app: Any,
        region_snipper_cls: Any = None,
        api_validator: Callable[[str], tuple[bool, str]] | None = None,
        api_key_saver: Callable[[str], None] | None = None,
        provider_links: list[tuple[str, str, str]] | None = None,
        model_choices: list[str] | None = None,
        model_saver: Callable[[str], None] | None = None,
    ):
        # Independent desktop window (no Tk master ownership or Win32 GWLP_HWNDPARENT)
        super().__init__(None)
        self.app = app
        self.region_snipper_cls = region_snipper_cls
        self.api_validator = api_validator
        self.api_key_saver = api_key_saver
        self.provider_links = list(provider_links or DEFAULT_AI_PROVIDER_LINKS)
        self.model_choices = list(model_choices or DEFAULT_AI_MODEL_CHOICES)
        self.model_saver = model_saver
        try:
            self.wm_transient("")
            self.wm_group("")
        except Exception:
            pass

        self._destroyed = False
        self._after_ids: list[str] = []
        self._cancel_event = threading.Event()
        self._analysis_lock = threading.Lock()
        self._analysis_in_flight = False
        self._is_typing_to_editor = False
        self._abort_typing_event = threading.Event()

        # Window state
        self.normal_w = 560
        self.normal_h = 640
        sw = max(800, self.winfo_screenwidth())
        sh = max(600, self.winfo_screenheight())
        self.normal_x = max(20, sw - self.normal_w - 28)
        self.normal_y = max(24, (sh - self.normal_h) // 2)

        self.is_minimized = False
        self.is_maximized = False
        self.is_paused = False
        self.is_session_active = False
        self.is_click_through = False
        self.is_overlay_visible = True
        self.is_position_locked = False
        self._locked_geometry: tuple[int, int, int, int] | None = None
        self._enforcing_geometry = False
        self.analysis_state = "Ready"
        self.has_capture_consent = False
        self._pending_hotkey_mode: str | None = None
        self.wda_excluded = False
        self.consecutive_errors = 0

        # Drag / resize state
        self._drag_x = 0
        self._drag_y = 0
        self._resize_mode = ""
        self._resize_start = (0, 0, 0, 0, 0, 0)

        # Capture targeting state
        self.target_mode = "Full Screen"  # "Full Screen", "Screen Region", "Specific Window"
        self.selected_region_bbox: tuple[int, int, int, int] | None = None
        self.selected_window_hwnd: int | None = None
        self.selected_window_title: str = ""
        self.available_windows: list[WindowInfo] = []

        # Core engine & quota tracker
        self.quota_tracker = ApiQuotaTracker()
        self.shortcut_preset_id = self.quota_tracker.get_shortcut_preset()
        self.compliance_guard = AssessmentComplianceGuard(
            system_lock_checker=self._is_system_locked
        )
        self.analyzer = SmartCodingAnalyzer(
            lambda: getattr(self.app, "backend", None),
            quota_tracker=self.quota_tracker,
        )
        self.engine = CodingSessionEngine(self.analyzer)

        # Auxiliary floating click-through recovery chip & hotkey
        self.click_through_badge: ClickThroughBadge | None = None
        self._hotkey_listener: pynput_keyboard.Listener | None = None

        # Configure window chrome
        self.title("Agent Prayath — Smart Coding Assistant")
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.92)
        self.configure(fg_color=BG_COLOR)
        self.geometry(f"{self.normal_w}x{self.normal_h}+{self.normal_x}+{self.normal_y}")
        self.protocol("WM_DELETE_WINDOW", self.close_overlay)

        # Variables
        self.auto_analysis_var = ctk.BooleanVar(value=True)
        self.auto_untouchable_var = ctk.BooleanVar(value=True)
        self.lang_var = ctk.StringVar(value="Auto-Detect")
        self.interval_var = ctk.StringVar(value=f"{DEFAULT_CAPTURE_INTERVAL_SECONDS}s")
        self._countdown_remaining = DEFAULT_CAPTURE_INTERVAL_SECONDS
        self._countdown_after_id: str | None = None
        self.target_var = ctk.StringVar(value="Full Screen")
        self.opacity_var = ctk.IntVar(value=92)
        self._opaque_alpha_pct = 92
        self._transparent_alpha_pct = 45
        self.transparent_threshold_pct = 85
        self.active_tab_var = ctk.StringVar(value="Code")
        self.clear_editor_on_type_var = ctk.BooleanVar(value=True)
        self.fast_paste_var = ctk.BooleanVar(value=False)

        self._build_ui()
        self.bind("<Configure>", self._on_window_configure)
        self.update_idletasks()
        Win32Helper.detach_window_owner(self)
        self.wda_excluded = Win32Helper.set_exclude_from_capture(self, True)
        self.app_wda_excluded = False
        self._refresh_privacy_badge()
        self._refresh_quota_badge()
        self._update_countdown_display()
        self._set_analysis_state(
            "Ready",
            f"Ready — {self._shortcut_summary()}",
        )
        self._start_global_hotkey()
        # Fetch OpenRouter/API key live quota asynchronously if backend is connected
        self._schedule_after(400, lambda: self.refresh_live_key_quota())
        self._capture_pulse_state = False
        self._ensure_countdown_loop()
        self._schedule_after(1500, self._compliance_watchdog_tick)
        self._schedule_after(700, self._pulse_capture_indicator)

    # ── Safe Lifecycle Helpers ────────────────────────────────────────────────

    def _is_system_locked(self) -> bool:
        if getattr(self.app, "session", {}).get("role") == "admin":
            return False
        return bool(getattr(self.app, "is_system_locked", False))

    def _schedule_after(self, delay_ms: int, callback: Callable[[], None]) -> str | None:
        if self._destroyed:
            return None
        try:
            aid = self.after(delay_ms, callback)
            self._after_ids.append(aid)
            return aid
        except Exception:
            return None

    def _ui_call(self, fn: Callable[[], None]):
        if self._destroyed:
            return
        try:
            self.after(0, lambda: None if self._destroyed else fn())
        except Exception:
            pass

    def _shortcut_summary(self) -> str:
        p = SHORTCUT_PRESETS.get(self.shortcut_preset_id, SHORTCUT_PRESETS[DEFAULT_SHORTCUT_PRESET])
        return (
            f"{p['reanalyze'][2]}: Analyze • {p['switch_code'][2]}: Code • "
            f"{p['solve_mcq'][2]}: MCQs • {p['toggle_hide'][2]}: Hide • {p['toggle_lock'][2]}: Lock"
        )

    def _ghost_key_label(self) -> str:
        p = SHORTCUT_PRESETS.get(self.shortcut_preset_id, SHORTCUT_PRESETS[DEFAULT_SHORTCUT_PRESET])
        return p["toggle_ghost"][2]

    def set_shortcut_preset(self, preset_id: str):
        if preset_id not in SHORTCUT_PRESETS:
            return
        self.shortcut_preset_id = preset_id
        self.quota_tracker.set_shortcut_preset(preset_id)
        if getattr(self, "_chord_tracker", None):
            self._chord_tracker.set_preset(preset_id)
        if self.click_through_badge and self.click_through_badge.winfo_exists():
            try:
                self.click_through_badge.btn_unlock.configure(
                    text=f"🔓 Untouchable ON [{self._ghost_key_label()} Unlock]"
                )
            except Exception:
                pass
        self._set_status(f"Shortcuts set: {self._shortcut_summary()}", ACCENT_CYAN)

    def open_shortcut_dialog(self):
        ShortcutConfigModal(self)

    def open_quota_dialog(self):
        QuotaConfigModal(self)

    def _current_api_key_and_provider(self) -> tuple[str, str]:
        backend = getattr(self.app, "backend", None)
        if backend:
            k = backend._get_current_key() if hasattr(backend, "_get_current_key") else ""
            if not k and hasattr(self.app, "session") and isinstance(self.app.session, dict):
                k = self.app.session.get("api_key", "")
            return (k or "", getattr(backend, "provider", "gemini") or "gemini")
        if hasattr(self.app, "session") and isinstance(self.app.session, dict):
            raw_k = str(self.app.session.get("api_key", "") or "")
            keys = ApiQuotaTracker._split_keys(raw_k)
            first_k = keys[0] if keys else raw_k
            prov = ApiQuotaTracker._infer_provider(first_k, default="gemini")
            return (first_k, prov)
        return ("", "gemini")

    def get_quota_snapshot(self) -> dict[str, Any]:
        k, prov = self._current_api_key_and_provider()
        return self.quota_tracker.get_snapshot(k, prov)

    def _refresh_quota_badge(self):
        if self._destroyed or not hasattr(self, "lbl_quota_badge"):
            return
        snap = self.get_quota_snapshot()
        col = ACCENT_DANGER if snap["is_rate_limited"] else (
            ACCENT_GREEN if snap["codes_remaining"] is not None else ACCENT_CYAN
        )
        try:
            self.lbl_quota_badge.configure(text=snap["badge_text"], text_color=col)
        except Exception:
            pass

    def refresh_live_key_quota(self, on_done: Callable[[dict[str, Any]], None] | None = None):
        backend = getattr(self.app, "backend", None)
        k, prov = self._current_api_key_and_provider()
        if not k or not backend or not hasattr(backend, "fetch_key_rate_limits"):
            snap = self.get_quota_snapshot()
            self._refresh_quota_badge()
            if on_done:
                on_done(snap)
            return

        def _worker():
            try:
                auth_info = backend.fetch_key_rate_limits()
                if prov == "openrouter":
                    self.quota_tracker.update_from_openrouter_auth(k, auth_info)
            except Exception:
                pass
            snap = self.get_quota_snapshot()
            self._ui_call(lambda: (self._refresh_quota_badge(), on_done(snap) if on_done else None))

        threading.Thread(target=_worker, daemon=True).start()

    def _start_global_hotkey(self):
        if getattr(self, "_chord_tracker", None):
            try:
                self._chord_tracker.stop()
            except Exception:
                pass
        self._chord_tracker = ShortcutChordTracker(
            on_reanalyze=lambda: self._ui_call(self.trigger_reanalyze_shortcut),
            on_toggle_visibility=lambda: self._ui_call(self.toggle_visibility),
            on_toggle_lock=lambda: self._ui_call(self.toggle_position_lock),
            on_toggle_click_through=lambda: self._ui_call(self.toggle_click_through),
            on_type_code=lambda: self._ui_call(self.trigger_type_into_editor),
            on_solve_mcq=lambda: self._ui_call(self.trigger_mcq_analysis),
            on_switch_code=lambda: self._ui_call(self.switch_to_code_editor),
            preset_id=self.shortcut_preset_id,
        )

        def _on_press(key):
            if self._destroyed:
                return False
            self._chord_tracker.handle_press(key)

        def _on_release(key):
            if self._destroyed:
                return False
            self._chord_tracker.handle_release(key)

        try:
            self._hotkey_listener = pynput_keyboard.Listener(
                on_press=_on_press,
                on_release=_on_release,
            )
            self._hotkey_listener.daemon = True
            self._hotkey_listener.start()
        except Exception:
            self._hotkey_listener = None

    # ── UI Construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        self.outer_frame = ctk.CTkFrame(
            self, fg_color=BG_COLOR, border_width=2, border_color=BORDER_ACTIVE, corner_radius=6
        )
        self.outer_frame.pack(fill="both", expand=True)

        # 1. Persistent Header Bar (Always visible, even when minimized)
        self.header_bar = ctk.CTkFrame(
            self.outer_frame, fg_color=SURFACE_COLOR, height=40, corner_radius=0
        )
        self.header_bar.pack(fill="x", side="top", padx=2, pady=(2, 0))
        self.header_bar.pack_propagate(False)
        self.header_bar.bind("<ButtonPress-1>", self._start_drag)
        self.header_bar.bind("<B1-Motion>", self._do_drag)

        self.lbl_capture_dot = ctk.CTkLabel(
            self.header_bar, text="○", font=("Consolas", 13, "bold"), text_color=TEXT_MUTED, width=18
        )
        self.lbl_capture_dot.pack(side="left", padx=(8, 2))
        self.lbl_capture_dot.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_capture_dot.bind("<B1-Motion>", self._do_drag)

        self.lbl_brand = ctk.CTkLabel(
            self.header_bar,
            text=">_ PRAYATH",
            font=("Consolas", 11, "bold"),
            text_color=ACCENT_GREEN,
        )
        self.lbl_brand.pack(side="left", padx=(2, 6))
        self.lbl_brand.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_brand.bind("<B1-Motion>", self._do_drag)

        self.lbl_state_badge = ctk.CTkLabel(
            self.header_bar,
            text="● Ready",
            font=("Consolas", 9, "bold"),
            text_color=ACCENT_GREEN,
            fg_color=CARD_COLOR,
            corner_radius=4,
            padx=6,
            pady=1,
        )
        self.lbl_state_badge.pack(side="left", padx=(0, 6))
        self.lbl_state_badge.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_state_badge.bind("<B1-Motion>", self._do_drag)

        self.lbl_countdown = ctk.CTkLabel(
            self.header_bar,
            text=f"⏱ {DEFAULT_CAPTURE_INTERVAL_SECONDS}s",
            font=("Consolas", 10, "bold"),
            text_color=TEXT_MUTED,
        )
        self.lbl_countdown.pack(side="left", padx=(0, 4))
        self.lbl_countdown.bind("<ButtonPress-1>", self._start_drag)
        self.lbl_countdown.bind("<B1-Motion>", self._do_drag)

        # Header Controls (Right -> Left)
        self.btn_close = ctk.CTkButton(
            self.header_bar, text="✕", command=self.close_overlay,
            width=24, height=24, fg_color="#2a0910", hover_color=ACCENT_DANGER,
            text_color="#ffffff", font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_close.pack(side="right", padx=(2, 6))

        self.btn_maximize = ctk.CTkButton(
            self.header_bar, text="□", command=self.toggle_maximize,
            width=24, height=24, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=TEXT_PRIMARY, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_maximize.pack(side="right", padx=1)

        self.btn_minimize = ctk.CTkButton(
            self.header_bar, text="─", command=self.toggle_minimize,
            width=24, height=24, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=TEXT_PRIMARY, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_minimize.pack(side="right", padx=1)

        self.btn_hide = ctk.CTkButton(
            self.header_bar, text="👁", command=self.toggle_visibility,
            width=24, height=24, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_hide.pack(side="right", padx=1)

        self.btn_lock = ctk.CTkButton(
            self.header_bar, text="🔓", command=self.toggle_position_lock,
            width=24, height=24, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_lock.pack(side="right", padx=1)

        self.btn_pause = ctk.CTkButton(
            self.header_bar, text="⏸", command=self.toggle_pause,
            width=24, height=24, fg_color=CARD_COLOR, hover_color="#4d3800",
            text_color=ACCENT_WARN, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_pause.pack(side="right", padx=1)

        self.btn_click_through = ctk.CTkButton(
            self.header_bar, text="👻", command=self.toggle_click_through,
            width=24, height=24, fg_color=CARD_COLOR, hover_color="#0e3c4a",
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_click_through.pack(side="right", padx=1)

        # Body Container (Hidden when minimized)
        self.body_container = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        self.body_container.pack(fill="both", expand=True, padx=6, pady=4)

        # 2. Compliance Alert Banner (Hidden unless blocked)
        self.compliance_banner = ctk.CTkFrame(
            self.body_container, fg_color="#2a0910", border_width=1, border_color=ACCENT_DANGER, corner_radius=4
        )
        self.lbl_compliance = ctk.CTkLabel(
            self.compliance_banner,
            text="🛡 COMPLIANCE LOCK: Restricted assessment detected.",
            font=("Consolas", 10, "bold"),
            text_color="#ff99aa",
            wraplength=420,
            justify="left",
            anchor="w",
        )
        self.lbl_compliance.pack(side="left", fill="x", expand=True, padx=8, pady=5)
        ctk.CTkButton(
            self.compliance_banner, text="Recheck", command=self.recheck_compliance,
            width=66, height=24, fg_color="#44111a", hover_color=ACCENT_DANGER,
            text_color="#ffffff", font=("Consolas", 9, "bold")
        ).pack(side="right", padx=6, pady=4)

        # 3. Primary Controls Card (Start/Stop, Auto Toggle, Language, Snap)
        self.ctrl_card = ctk.CTkFrame(
            self.body_container, fg_color=CARD_COLOR, border_width=1, border_color=BORDER_COLOR, corner_radius=6
        )
        self.ctrl_card.pack(fill="x", pady=(2, 4))
        ctrl_card = self.ctrl_card

        row1 = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        row1.pack(fill="x", padx=8, pady=(6, 4))

        self.btn_start_stop = ctk.CTkButton(
            row1, text="▶ START ANALYSIS", command=self.toggle_analysis_session,
            height=30, width=124, fg_color=ACCENT_DARK, hover_color=ACCENT_GREEN,
            text_color="#000000", font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_start_stop.pack(side="left", padx=(0, 4))

        self.btn_snap_now = ctk.CTkButton(
            row1, text="⚡ ANALYZE", command=self.trigger_manual_analysis,
            height=30, width=82, fg_color=SURFACE_COLOR, hover_color=ACCENT_DARK,
            border_width=1, border_color=BORDER_COLOR, text_color=ACCENT_GREEN,
            font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_snap_now.pack(side="left", padx=(0, 4))

        self.btn_mcq = ctk.CTkButton(
            row1, text="📝 MCQ", command=self.trigger_mcq_analysis,
            height=30, width=68, fg_color="#0d2614", hover_color=ACCENT_DARK,
            border_width=1, border_color=ACCENT_CYAN, text_color=ACCENT_CYAN,
            font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_mcq.pack(side="left", padx=(0, 6))

        self.switch_auto = ctk.CTkSwitch(
            row1, text="Auto", variable=self.auto_analysis_var, command=self._on_auto_toggle,
            progress_color=ACCENT_GREEN, button_color=ACCENT_DARK,
            font=("Consolas", 10, "bold"), text_color=TEXT_PRIMARY, width=64
        )
        self.switch_auto.pack(side="left", padx=(0, 4))

        self.lang_menu = ctk.CTkOptionMenu(
            row1, variable=self.lang_var, values=SUPPORTED_LANGUAGES,
            command=self._on_language_changed, width=110, height=28,
            fg_color=SURFACE_COLOR, button_color=ACCENT_DARK,
            text_color=ACCENT_GREEN, font=("Consolas", 10, "bold")
        )
        self.lang_menu.pack(side="right")

        # Row 2: Target Picker, Interval Selector, Opacity Slider
        row2 = ctk.CTkFrame(ctrl_card, fg_color="transparent")
        row2.pack(fill="x", padx=8, pady=(0, 6))

        ctk.CTkLabel(row2, text="Target:", font=("Consolas", 9, "bold"), text_color=TEXT_MUTED).pack(side="left", padx=(0, 3))
        self.target_menu = ctk.CTkOptionMenu(
            row2, variable=self.target_var,
            values=["Full Screen", "Select Region...", "Select Window..."],
            command=self._on_target_selected, width=142, height=24,
            fg_color=SURFACE_COLOR, button_color=BORDER_COLOR,
            text_color=TEXT_PRIMARY, font=("Consolas", 9, "bold")
        )
        self.target_menu.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(row2, text="Int:", font=("Consolas", 9, "bold"), text_color=TEXT_MUTED).pack(side="left", padx=(0, 3))
        self.interval_menu = ctk.CTkOptionMenu(
            row2, variable=self.interval_var, values=CAPTURE_INTERVAL_OPTIONS,
            command=self._on_interval_changed, width=64, height=24,
            fg_color=SURFACE_COLOR, button_color=BORDER_COLOR,
            text_color=ACCENT_CYAN, font=("Consolas", 9, "bold")
        )
        self.interval_menu.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(row2, text="Alpha:", font=("Consolas", 9, "bold"), text_color=TEXT_MUTED).pack(side="left", padx=(0, 2))
        self.opacity_slider = ctk.CTkSlider(
            row2, from_=20, to=100, number_of_steps=80,
            variable=self.opacity_var, command=self._on_opacity_changed,
            width=78, progress_color=ACCENT_GREEN, button_color=ACCENT_GREEN
        )
        self.opacity_slider.pack(side="left", padx=(0, 3))
        self.opacity_slider.bind("<ButtonRelease-1>", self._on_opacity_release)

        self.lbl_opacity = ctk.CTkLabel(
            row2, text="92%", font=("Consolas", 9, "bold"), text_color=ACCENT_GREEN, width=30
        )
        self.lbl_opacity.pack(side="left", padx=(0, 4))

        self.chk_auto_untouchable = ctk.CTkCheckBox(
            row2, text="Ghost", variable=self.auto_untouchable_var,
            checkbox_width=14, checkbox_height=14, width=56,
            font=("Consolas", 9, "bold"), text_color=ACCENT_CYAN,
            fg_color=ACCENT_DARK, hover_color=ACCENT_CYAN, border_color=BORDER_COLOR
        )
        self.chk_auto_untouchable.pack(side="right")

        # 4. Question Title & Metadata Strip
        q_card = ctk.CTkFrame(
            self.body_container, fg_color=SURFACE_COLOR, border_width=1, border_color=BORDER_COLOR, corner_radius=6
        )
        q_card.pack(fill="x", pady=(0, 4))

        q_top = ctk.CTkFrame(q_card, fg_color="transparent")
        q_top.pack(fill="x", padx=8, pady=(5, 2))

        self.lbl_question_title = ctk.CTkLabel(
            q_top, text="Waiting for coding question...",
            font=("Consolas", 11, "bold"), text_color=TEXT_PRIMARY, anchor="w"
        )
        self.lbl_question_title.pack(side="left", fill="x", expand=True)

        self.lbl_scenario_badge = ctk.CTkLabel(
            q_top, text="[ IDLE ]", font=("Consolas", 9, "bold"), text_color=TEXT_MUTED
        )
        self.lbl_scenario_badge.pack(side="right", padx=(6, 0))

        q_meta = ctk.CTkFrame(q_card, fg_color="transparent")
        q_meta.pack(fill="x", padx=8, pady=(0, 5))

        self.lbl_meta_info = ctk.CTkLabel(
            q_meta, text="Lang: Auto-Detect • Time: — • Space: —",
            font=("Consolas", 9), text_color=ACCENT_CYAN, anchor="w"
        )
        self.lbl_meta_info.pack(side="left", fill="x", expand=True)

        self.lbl_privacy_badge = ctk.CTkLabel(
            q_meta, text="🔒 RAM-Only", font=("Consolas", 9), text_color=TEXT_MUTED
        )
        self.lbl_privacy_badge.pack(side="right")

        q_quota = ctk.CTkFrame(q_card, fg_color="transparent")
        q_quota.pack(fill="x", padx=8, pady=(0, 4))

        self.lbl_quota_badge = ctk.CTkButton(
            q_quota,
            text="📊 Loading key quota...",
            command=self.open_quota_dialog,
            fg_color=CARD_COLOR,
            hover_color="#123120",
            text_color=ACCENT_CYAN,
            font=("Consolas", 9, "bold"),
            height=20,
            anchor="w",
            corner_radius=4,
        )
        self.lbl_quota_badge.pack(fill="x")

        # 4b. Always-Visible Error & Verification Strip
        self.error_strip_frame = ctk.CTkFrame(
            self.body_container, fg_color="#09160d", border_width=1, border_color=BORDER_COLOR, corner_radius=5
        )
        self.error_strip_frame.pack(fill="x", pady=(0, 4))

        self.lbl_error_strip = ctk.CTkLabel(
            self.error_strip_frame,
            text="🛡 Error Analysis: Ready — waiting for screen capture",
            font=("Consolas", 9, "bold"),
            text_color=TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=510,
        )
        self.lbl_error_strip.pack(fill="x", padx=8, pady=4)

        # 5. Segmented View Switcher + Action Toolbar
        tab_bar = ctk.CTkFrame(self.body_container, fg_color="transparent")
        tab_bar.pack(fill="x", pady=(0, 4))

        self.tab_switcher = ctk.CTkSegmentedButton(
            tab_bar,
            values=["Code", "MCQs", "Review / Fix", "Details & Tests", "Problem"],
            variable=self.active_tab_var,
            command=self._on_tab_changed,
            selected_color=ACCENT_DARK,
            selected_hover_color=ACCENT_GREEN,
            unselected_color=SURFACE_COLOR,
            fg_color=SURFACE_COLOR,
            text_color=TEXT_PRIMARY,
            font=("Consolas", 10, "bold"),
            height=26,
        )
        self.tab_switcher.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_type_code = ctk.CTkButton(
            tab_bar, text="⌨ TYPE", command=self.trigger_type_into_editor,
            width=72, height=26, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            border_width=1, border_color=ACCENT_CYAN,
            text_color=ACCENT_CYAN, font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_type_code.pack(side="right", padx=(4, 0))

        self.btn_copy_code = ctk.CTkButton(
            tab_bar, text="📋 COPY CODE", command=self.copy_current_code,
            width=102, height=26, fg_color=ACCENT_DARK, hover_color=ACCENT_GREEN,
            text_color="#000000", font=("Consolas", 10, "bold"), corner_radius=4
        )
        self.btn_copy_code.pack(side="right")

        # 6. Content Display Area
        self.content_stack = ctk.CTkFrame(
            self.body_container, fg_color=SURFACE_COLOR, border_width=1, border_color=BORDER_COLOR, corner_radius=6
        )
        self.content_stack.pack(fill="both", expand=True, pady=(0, 4))

        self.tab_boxes: dict[str, ctk.CTkTextbox] = {}
        for tab_name in ("Code", "MCQs", "Review / Fix", "Details & Tests", "Problem"):
            box = ctk.CTkTextbox(
                self.content_stack,
                fg_color="#030705",
                text_color="#9dffb6" if tab_name in ("Code", "MCQs") else TEXT_PRIMARY,
                font=("Consolas", 11),
                wrap="none" if tab_name == "Code" else "word",
                border_width=0,
            )
            self.tab_boxes[tab_name] = box

        self._render_initial_placeholders()
        self._on_tab_changed("Code")

        # 7. Footer Status + Privacy Controls + Resize Grip
        footer = ctk.CTkFrame(self.body_container, fg_color=SURFACE_COLOR, height=26, corner_radius=4)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        self.lbl_status = ctk.CTkLabel(
            footer, text="Ready — Alt+7 Analyze Code • Alt+8 Analyze MCQs • Alt+4 Ghost",
            font=("Consolas", 9, "bold"), text_color=ACCENT_GREEN, anchor="w"
        )
        self.lbl_status.pack(side="left", fill="x", expand=True, padx=8)

        self.btn_revoke = ctk.CTkButton(
            footer, text="Revoke Consent", command=self.revoke_consent,
            width=84, height=18, fg_color="transparent", hover_color="#2a0910",
            text_color=TEXT_MUTED, font=("Consolas", 8)
        )
        self.btn_revoke.pack(side="right", padx=(0, 3))

        self.btn_shortcuts = ctk.CTkButton(
            footer, text="⌨ Keys", command=self.open_shortcut_dialog,
            width=50, height=18, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=ACCENT_CYAN, font=("Consolas", 8, "bold")
        )
        self.btn_shortcuts.pack(side="right", padx=2)

        self.btn_regen = ctk.CTkButton(
            footer, text="↻ Regen", command=self.force_regenerate_now,
            width=50, height=18, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=ACCENT_CYAN, font=("Consolas", 8, "bold")
        )
        self.btn_regen.pack(side="right", padx=2)

        self.btn_api_link = ctk.CTkButton(
            footer, text="🔑 API", command=self.open_api_key_dialog,
            width=48, height=18, fg_color=CARD_COLOR, hover_color=ACCENT_DARK,
            text_color=ACCENT_GREEN, font=("Consolas", 8, "bold")
        )
        self.btn_api_link.pack(side="right", padx=2)

        self.resize_grip = ctk.CTkLabel(
            footer, text="⌟", font=("Consolas", 13, "bold"), text_color=ACCENT_GREEN, width=20, cursor="size_nw_se"
        )
        self.resize_grip.pack(side="right", padx=(2, 4))
        self.resize_grip.bind("<ButtonPress-1>", lambda e: self._start_resize(e, "SE"))
        self.resize_grip.bind("<B1-Motion>", self._do_resize)

        # Edge resize bindings on outer frame border
        self.outer_frame.bind("<Motion>", self._update_edge_cursor)
        self.outer_frame.bind("<ButtonPress-1>", self._maybe_start_edge_resize)
        self.outer_frame.bind("<B1-Motion>", self._do_resize)

    def _render_initial_placeholders(self):
        # Code tab stays free of comments, explanations, or filler text
        self._set_box_text("Code", "")
        self._set_box_text(
            "MCQs",
            "Press Alt+8 (or click 📝 MCQ) to scan and solve any MCQ question on screen.\n"
            "The verified Correct Option + Option Name will be displayed right here.",
        )
        self._set_box_text("Review / Fix", "No code modifications detected yet for the active problem.")
        self._set_box_text(
            "Details & Tests",
            f"Auto-reanalysis runs every 33s when active. Easy keys (no F1-F12): {self._shortcut_summary()}.\n"
            "Click '📊' quota bar to view/configure exact remaining codes for your API key.\n"
            "Complexity, edge cases, explanation, and sample validation will appear here.",
        )
        self._set_box_text("Problem", "Extracted problem statement, I/O formats, constraints, and existing editor code will appear here.")

    def _set_box_text(self, tab_name: str, text: str):
        box = self.tab_boxes.get(tab_name)
        if not box:
            return
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.configure(state="disabled")

    def _get_box_text(self, tab_name: str) -> str:
        box = self.tab_boxes.get(tab_name)
        return box.get("1.0", "end").strip() if box else ""

    def _refresh_code_header_from_cache(self):
        """Restore Code editor title, metadata, and error bar when switching back from MCQs."""
        q = self.engine.session_cache.prev_question
        sol = self.engine.session_cache.prev_solution
        rev = self.engine.session_cache.last_change_analysis
        if q and q.has_programming_question:
            self.lbl_question_title.configure(text=q.question_title or "Untitled Coding Problem")
        else:
            self.lbl_question_title.configure(text="Waiting for coding question...")
        if sol:
            syntax_tag = "OK" if sol.syntax_valid else "WARN"
            test_tag = f" • {sol.local_test_summary}" if sol.local_test_summary else ""
            self.lbl_meta_info.configure(
                text=f"Lang: {sol.language} • Time: {sol.time_complexity} • Space: {sol.space_complexity} • Syntax: {syntax_tag}{test_tag}"
            )
            if rev and (rev.issues or rev.status != "CORRECT"):
                first_issue = rev.issues[0] if rev.issues else (rev.summary or rev.status)
                self.lbl_error_strip.configure(
                    text=f"⚠️ Errors Detected ({max(1, len(rev.issues))}): {first_issue} • See Review/Fix tab",
                    text_color=ACCENT_WARN if rev.status != "BUGS_FOUND" else ACCENT_DANGER,
                )
                self.error_strip_frame.configure(border_color=ACCENT_WARN if rev.status != "BUGS_FOUND" else ACCENT_DANGER)
            else:
                verify_txt = sol.local_test_summary or sol.syntax_message
                self.lbl_error_strip.configure(text=f"✅ Verified Solution Ready • {verify_txt}", text_color=ACCENT_GREEN)
                self.error_strip_frame.configure(border_color=BORDER_COLOR)
        else:
            self.lbl_meta_info.configure(text="Lang: Auto-Detect • Time: — • Space: —")
            self.lbl_error_strip.configure(
                text="🛡 Error Analysis: Ready — waiting for screen capture",
                text_color=TEXT_MUTED,
            )
            self.error_strip_frame.configure(border_color=BORDER_COLOR)

    def _on_tab_changed(self, chosen: str):
        for name, box in self.tab_boxes.items():
            if name == chosen:
                box.pack(fill="both", expand=True, padx=4, pady=4)
            else:
                box.pack_forget()
        if chosen == "MCQs":
            self.btn_copy_code.configure(text="📋 COPY ANS")
        elif chosen == "Review / Fix":
            self.btn_copy_code.configure(text="📋 COPY FIX")
        else:
            self.btn_copy_code.configure(text="📋 COPY CODE")
            if chosen == "Code" and str(self.lbl_question_title.cget("text")).startswith("MCQ"):
                self._refresh_code_header_from_cache()

    # ── Dragging, Resizing, Locking, Visibility, Minimize, Maximize, Click-Through

    def _current_logical_rect(self) -> tuple[int, int, int, int]:
        """Return (x, y, w, h) in CustomTkinter logical geometry units matching self.geometry()."""
        try:
            geom = self.geometry().strip()
            match = re.match(r"^(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)$", geom)
            if match:
                return (int(match.group(3)), int(match.group(4)), int(match.group(1)), int(match.group(2)))
        except Exception:
            pass
        try:
            scale = float(self._get_window_scaling() or 1.0)
        except Exception:
            scale = 1.0
        scale = max(0.5, scale)
        return (
            self.winfo_x(),
            self.winfo_y(),
            max(1, int(round(self.winfo_width() / scale))),
            max(1, int(round(self.winfo_height() / scale))),
        )

    def _get_work_area_logical(self) -> tuple[int, int, int, int]:
        wx1, wy1, wx2, wy2 = Win32Helper.get_work_area()
        try:
            scale = float(self._get_window_scaling() or 1.0)
        except Exception:
            scale = 1.0
        scale = max(0.5, scale)
        return (wx1, wy1, max(440, int(round((wx2 - wx1) / scale))), max(360, int(round((wy2 - wy1) / scale))))

    def _apply_geometry_enforced(self, w: int, h: int, x: int, y: int):
        self._enforcing_geometry = True
        try:
            self.geometry(f"{w}x{h}+{x}+{y}")
            self.update_idletasks()
        finally:
            self._enforcing_geometry = False

    def _on_window_configure(self, event):
        if self._destroyed or self._enforcing_geometry:
            return
        if getattr(event, "widget", None) is not self:
            return
        if self.is_position_locked and self._locked_geometry and self.is_overlay_visible:
            lx, ly, lw, lh = self._locked_geometry
            if self._current_logical_rect() != (lx, ly, lw, lh):
                self._apply_geometry_enforced(lw, lh, lx, ly)

    def toggle_position_lock(self):
        self.set_position_locked(not self.is_position_locked)

    def set_position_locked(self, locked: bool):
        self.is_position_locked = bool(locked)
        if self.is_position_locked:
            self.update_idletasks()
            lx, ly, lw, lh = self._current_logical_rect()
            lw = max(430 if self.is_minimized else 440, lw)
            lh = max(44 if self.is_minimized else 360, lh)
            self._locked_geometry = (lx, ly, lw, lh)
            self._resize_mode = ""
            try:
                self.outer_frame.configure(cursor="")
            except Exception:
                pass
            self.btn_lock.configure(text="🔒", fg_color=ACCENT_DARK, text_color="#ffffff")
            self._set_status(
                f"Window position & size locked ({lw}×{lh}) • Controls active",
                ACCENT_CYAN,
            )
        else:
            self._locked_geometry = None
            self.btn_lock.configure(text="🔓", fg_color=CARD_COLOR, text_color=ACCENT_CYAN)
            self._set_status("Window unlocked • Drag or resize enabled", ACCENT_GREEN)

    def toggle_visibility(self):
        """Toggle ONLY overlay visibility (F1) while preserving code output, timer state, and app window."""
        if self._destroyed:
            return
        if self.is_overlay_visible:
            self.hide_overlay()
        else:
            if self._is_system_locked():
                return
            self.show_overlay()

    def hide_overlay(self):
        if self._destroyed:
            return
        if not self.is_position_locked and not self.is_minimized and not self.is_maximized:
            try:
                rx, ry, rw, rh = self._current_logical_rect()
                self.normal_x = rx
                self.normal_y = ry
                self.normal_w = max(440, rw)
                self.normal_h = max(360, rh)
            except Exception:
                pass
        self.is_overlay_visible = False
        if self.click_through_badge and self.click_through_badge.winfo_exists():
            try:
                self.click_through_badge.withdraw()
            except Exception:
                pass
        try:
            self.withdraw()
        except Exception:
            pass

    def show_overlay(self):
        if self._destroyed or self._is_system_locked():
            return
        self.is_overlay_visible = True
        if self.is_position_locked and self._locked_geometry:
            lx, ly, lw, lh = self._locked_geometry
            self._apply_geometry_enforced(lw, lh, lx, ly)
        elif self.is_minimized:
            self._apply_geometry_enforced(430, 44, self.normal_x, self.normal_y)
        elif self.is_maximized:
            wx1, wy1, lw, lh = self._get_work_area_logical()
            self._apply_geometry_enforced(lw, lh, wx1, wy1)
        else:
            self._apply_geometry_enforced(self.normal_w, self.normal_h, self.normal_x, self.normal_y)
        try:
            self.attributes("-alpha", self.opacity_var.get() / 100.0)
            self.deiconify()
        except Exception:
            pass
        Win32Helper.detach_window_owner(self)
        Win32Helper.set_exclude_from_capture(self, True)
        Win32Helper.keep_topmost(self)
        if self.is_click_through:
            Win32Helper.set_click_through(self, True, no_activate=True)
            if not self.click_through_badge or not self.click_through_badge.winfo_exists():
                self.click_through_badge = ClickThroughBadge(self, unlock_hint=self._ghost_key_label())
            try:
                self.click_through_badge.deiconify()
                Win32Helper.keep_topmost(self.click_through_badge)
            except Exception:
                pass

    def _start_drag(self, event):
        if self.is_maximized or self.is_position_locked:
            return
        self._drag_x = event.x_root - self.winfo_x()
        self._drag_y = event.y_root - self.winfo_y()

    def _do_drag(self, event):
        if self.is_maximized or self.is_position_locked:
            return
        nx = event.x_root - self._drag_x
        ny = event.y_root - self._drag_y
        self.geometry(f"+{nx}+{ny}")
        if not self.is_minimized:
            self.normal_x, self.normal_y = nx, ny

    def _detect_edge(self, event) -> str:
        if self.is_maximized or self.is_minimized or self.is_position_locked:
            return ""
        w = self.outer_frame.winfo_width()
        h = self.outer_frame.winfo_height()
        margin = 7
        right = event.x >= w - margin
        bottom = event.y >= h - margin
        if right and bottom:
            return "SE"
        if right:
            return "E"
        if bottom:
            return "S"
        return ""

    def _update_edge_cursor(self, event):
        edge = self._detect_edge(event)
        cursor_map = {"SE": "size_nw_se", "E": "size_we", "S": "size_ns", "": ""}
        try:
            self.outer_frame.configure(cursor=cursor_map[edge])
        except Exception:
            pass

    def _maybe_start_edge_resize(self, event):
        edge = self._detect_edge(event)
        if edge:
            self._start_resize(event, edge)

    def _start_resize(self, event, mode: str):
        if self.is_maximized or self.is_minimized or self.is_position_locked:
            return
        self._resize_mode = mode
        rx, ry, rw, rh = self._current_logical_rect()
        self._resize_start = (event.x_root, event.y_root, rx, ry, rw, rh)

    def _do_resize(self, event):
        if not self._resize_mode or self.is_maximized or self.is_minimized or self.is_position_locked:
            return
        sx, sy, wx, wy, ww, wh = self._resize_start
        try:
            scale = max(0.5, float(self._get_window_scaling() or 1.0))
        except Exception:
            scale = 1.0
        dx = int(round((event.x_root - sx) / scale))
        dy = int(round((event.y_root - sy) / scale))
        new_w = max(440, ww + dx) if "E" in self._resize_mode else ww
        new_h = max(360, wh + dy) if "S" in self._resize_mode else wh
        self.normal_w, self.normal_h = new_w, new_h
        self.geometry(f"{new_w}x{new_h}+{wx}+{wy}")

    def toggle_minimize(self):
        if self.is_position_locked:
            self._set_status("Window size/position locked — unlock 🔒 to minimize", ACCENT_CYAN)
            return
        if not self.is_minimized:
            if not self.is_maximized:
                rx, ry, rw, rh = self._current_logical_rect()
                self.normal_x = rx
                self.normal_y = ry
                self.normal_w = max(440, rw)
                self.normal_h = max(360, rh)
            self.is_minimized = True
            self.body_container.pack_forget()
            self.geometry(f"430x44+{self.winfo_x()}+{self.winfo_y()}")
            self.btn_minimize.configure(text="▢")
        else:
            self.is_minimized = False
            self.body_container.pack(fill="both", expand=True, padx=6, pady=4)
            if self.is_maximized:
                wx1, wy1, lw, lh = self._get_work_area_logical()
                self.geometry(f"{lw}x{lh}+{wx1}+{wy1}")
            else:
                self.geometry(f"{self.normal_w}x{self.normal_h}+{self.normal_x}+{self.normal_y}")
            self.btn_minimize.configure(text="─")
        Win32Helper.detach_window_owner(self)
        Win32Helper.set_exclude_from_capture(self, True)

    def toggle_maximize(self):
        if self.is_position_locked:
            self._set_status("Window size/position locked — unlock 🔒 to maximize", ACCENT_CYAN)
            return
        if self.is_minimized:
            self.toggle_minimize()
        if not self.is_maximized:
            rx, ry, rw, rh = self._current_logical_rect()
            self.normal_x = rx
            self.normal_y = ry
            self.normal_w = max(440, rw)
            self.normal_h = max(360, rh)
            wx1, wy1, lw, lh = self._get_work_area_logical()
            self.is_maximized = True
            self.geometry(f"{lw}x{lh}+{wx1}+{wy1}")
            self.btn_maximize.configure(text="❐")
        else:
            self.is_maximized = False
            self.geometry(f"{self.normal_w}x{self.normal_h}+{self.normal_x}+{self.normal_y}")
            self.btn_maximize.configure(text="□")
        Win32Helper.detach_window_owner(self)
        Win32Helper.set_exclude_from_capture(self, True)

    def _on_opacity_changed(self, value: float):
        pct = max(20, min(100, int(round(value))))
        self.opacity_var.set(pct)
        self.lbl_opacity.configure(text=f"{pct}%")
        if pct < self.transparent_threshold_pct:
            self._transparent_alpha_pct = pct
        else:
            self._opaque_alpha_pct = pct
        try:
            self.attributes("-alpha", pct / 100.0)
        except Exception:
            pass

    def _on_opacity_release(self, _event=None):
        pct = self.opacity_var.get()
        if self.auto_untouchable_var.get():
            if pct < self.transparent_threshold_pct and not self.is_click_through:
                self.enable_click_through(keep_current_opacity=True)
            elif pct >= self.transparent_threshold_pct and self.is_click_through:
                self.disable_click_through(restore_opacity=False)

    def toggle_click_through(self):
        if self.is_click_through:
            self.disable_click_through()
        else:
            self.enable_click_through()

    def enable_click_through(self, keep_current_opacity: bool = False):
        comp = self.compliance_guard.check_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed:
            self._handle_compliance_block(comp)
            return
        if not keep_current_opacity and self.opacity_var.get() >= self.transparent_threshold_pct:
            self._opaque_alpha_pct = self.opacity_var.get()
            self._on_opacity_changed(self._transparent_alpha_pct)
        if Win32Helper.set_click_through(self, True, no_activate=True):
            Win32Helper.detach_window_owner(self)
            Win32Helper.set_exclude_from_capture(self, True)
            self.is_click_through = True
            self.btn_click_through.configure(fg_color="#0e4a5a", text_color="#ffffff")
            if not self.click_through_badge or not self.click_through_badge.winfo_exists():
                self.click_through_badge = ClickThroughBadge(self, unlock_hint=self._ghost_key_label())
            if self.is_overlay_visible:
                self.click_through_badge.deiconify()
                self.click_through_badge.lift()
                Win32Helper.keep_topmost(self.click_through_badge)
            else:
                self.click_through_badge.withdraw()
            self._set_status(
                f"Transparent & Untouchable ON ({self.opacity_var.get()}%) • {self._ghost_key_label()} to touch",
                ACCENT_CYAN,
            )
        else:
            self._set_status("Untouchable mode requires Windows layered window support", ACCENT_WARN)

    def disable_click_through(self, restore_opacity: bool = True):
        Win32Helper.set_click_through(self, False)
        self.is_click_through = False
        self.btn_click_through.configure(fg_color=CARD_COLOR, text_color=ACCENT_CYAN)
        if restore_opacity and self.opacity_var.get() < self.transparent_threshold_pct:
            self._on_opacity_changed(max(self.transparent_threshold_pct, self._opaque_alpha_pct))
        if self.click_through_badge and self.click_through_badge.winfo_exists():
            try:
                self.click_through_badge.destroy()
            except Exception:
                pass
        self.click_through_badge = None
        Win32Helper.keep_topmost(self)
        Win32Helper.set_exclude_from_capture(self, True)
        self._set_status(f"Interactive mode restored ({self._ghost_key_label()} toggles Transparent Untouchable)", ACCENT_GREEN)

    # ── Capture Target, Intervals, Privacy & Consent ──────────────────────────

    def _own_hwnds(self) -> set[int]:
        hwnds = set()
        for w in (self, self.app, self.click_through_badge):
            h = Win32Helper.get_root_hwnd(w)
            if h:
                hwnds.add(h)
        return hwnds

    def _describe_capture_target(self) -> str:
        if self.target_mode == "Screen Region" and self.selected_region_bbox:
            x1, y1, x2, y2 = self.selected_region_bbox
            return f"Screen Region ({x2 - x1}×{y2 - y1} px)"
        if self.target_mode == "Specific Window" and self.selected_window_title:
            return f"Application Window: {self.selected_window_title}"
        return "Full Primary Screen (excluding Agent Prayath overlay)"

    def _refresh_privacy_badge(self):
        excl = "Excluded" if self.wda_excluded else "Masked"
        backend = getattr(self.app, "backend", None)
        if backend and getattr(backend, "client", None):
            short_names = {
                "nvidia": "NVIDIA",
                "groq": "Groq",
                "openrouter": "OpenRouter",
                "gemini": "Gemini",
            }
            cur_p = short_names.get(getattr(backend, "provider", "gemini"), "Gemini")
            raw_keys = getattr(backend, "raw_keys", []) or []
            if len(raw_keys) > 1:
                all_p = list(dict.fromkeys(
                    short_names.get(ApiQuotaTracker._infer_provider(k), "Gemini") for k in raw_keys
                ))
                others = [p for p in all_p if p != cur_p]
                api_tag = f"API:{cur_p}+{others[0]}" if others else f"API:{cur_p}x{len(raw_keys)}"
            else:
                api_tag = f"API:{cur_p}"
        else:
            api_tag = "API:Off"
        consent = "Consented" if self.has_capture_consent else "Consent?"
        self.lbl_privacy_badge.configure(text=f"🔒 RAM • {excl} • {api_tag} • {consent}")

    def _ensure_capture_consent(self, on_ready: Callable[[], None]):
        if self.has_capture_consent:
            on_ready()
            return

        def _decided(granted: bool):
            if granted:
                self.has_capture_consent = True
                self._refresh_privacy_badge()
                on_ready()
            else:
                self._set_status("Screen capture permission declined by user", ACCENT_WARN)

        CaptureConsentModal(self, self._describe_capture_target(), _decided)

    def revoke_consent(self):
        self.has_capture_consent = False
        self.stop_analysis_session(status_msg="Consent revoked • Screen capture stopped")
        self._refresh_privacy_badge()

    def _get_interval_ms(self) -> int:
        raw = self.interval_var.get().strip().rstrip("s")
        try:
            secs = max(1.0, min(120.0, float(raw)))
        except Exception:
            secs = float(DEFAULT_CAPTURE_INTERVAL_SECONDS)
        return int(secs * 1000)

    def _get_interval_seconds(self) -> int:
        return max(1, int(round(self._get_interval_ms() / 1000.0)))

    def _on_interval_changed(self, _val: str):
        self.reset_countdown()
        self._set_status(f"Capture interval set to {self.interval_var.get()}", ACCENT_CYAN)

    def _on_auto_toggle(self):
        self._update_countdown_display()
        if self.is_session_active and not self.is_paused:
            if self.auto_analysis_var.get():
                self.reset_countdown()
                self._ensure_countdown_loop()
                self._set_status(f"Auto-analysis enabled ({self.interval_var.get()})", ACCENT_GREEN)
            else:
                self._set_status(f"Auto-analysis disabled (use {self._shortcut_summary().split('•')[0].strip()} or ⚡ Analyze)", ACCENT_CYAN)

    def _on_language_changed(self, new_lang: str):
        if not self.engine.session_cache.prev_question:
            self.lbl_meta_info.configure(text=f"Lang: {new_lang} • Time: — • Space: —")
            return
        with self._analysis_lock:
            if self._analysis_in_flight or self.engine.is_analyzing:
                return
            self._analysis_in_flight = True

        self._set_analysis_state("Analyzing", f"Switching solution to {new_lang}...", ACCENT_WARN)

        def _worker():
            try:
                outcome = self.engine.switch_language_for_current_question(
                    new_lang, cancel_event=self._cancel_event
                )
                if outcome:
                    self._ui_call(lambda: self._finalize_outcome_ui(outcome))
                else:
                    self._ui_call(self._finalize_idle_cycle)
            except InterruptedError:
                self._ui_call(self._finalize_idle_cycle)
            except Exception as exc:
                err_msg = str(exc)
                self._ui_call(lambda m=err_msg: self._finalize_error_ui(f"Language switch error: {m}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_target_selected(self, choice: str):
        if choice == "Full Screen":
            self.target_mode = "Full Screen"
            self.selected_region_bbox = None
            self.selected_window_hwnd = None
            self.selected_window_title = ""
            self.engine.session_cache.prev_fingerprint = None
            self._set_status("Target set to Full Screen", ACCENT_CYAN)
        elif choice == "Select Region...":
            self._open_region_picker()
        elif choice == "Select Window...":
            self._open_window_picker()

    def _open_region_picker(self):
        if not self.region_snipper_cls:
            self._set_status("Region selector unavailable", ACCENT_DANGER)
            self.target_var.set("Full Screen")
            return

        was_active = self.is_session_active and not self.is_paused
        if was_active:
            self.is_paused = True

        self.withdraw()
        self.update_idletasks()
        time.sleep(0.15)

        def _on_region(bbox: tuple[int, int, int, int] | None):
            if self.is_overlay_visible:
                self.show_overlay()
            if bbox:
                self.target_mode = "Screen Region"
                self.selected_region_bbox = bbox
                self.selected_window_hwnd = None
                self.selected_window_title = ""
                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]
                self.target_var.set(f"Region {w}x{h}")
                self.engine.session_cache.prev_fingerprint = None
                self._set_status(f"Capture region locked: {w}×{h} px", ACCENT_GREEN)
            else:
                self.target_var.set("Full Screen")
                self.target_mode = "Full Screen"
            if was_active:
                self.is_paused = False
                self._update_countdown_display()
                self._run_capture_cycle(force_extract=True, force_regenerate=False)

        def _on_cancel():
            if self.is_overlay_visible:
                self.show_overlay()
            self.target_var.set("Full Screen" if not self.selected_region_bbox else self.target_var.get())
            if was_active:
                self.is_paused = False
                self._update_countdown_display()

        self.region_snipper_cls(None, on_cancel_callback=_on_cancel, on_region_callback=_on_region)

    def _open_window_picker(self):
        self.available_windows = Win32Helper.list_visible_windows(exclude_hwnds=self._own_hwnds())
        if not self.available_windows:
            self._set_status("No selectable external windows found", ACCENT_WARN)
            self.target_var.set("Full Screen")
            self.target_mode = "Full Screen"
            return

        picker = ctk.CTkToplevel(self)
        picker.title("Select Target Window")
        picker.geometry("460x360")
        picker.configure(fg_color=BG_COLOR)
        picker.attributes("-topmost", True)
        Win32Helper.set_exclude_from_capture(picker, True)
        picker.grab_set()

        sw, sh = picker.winfo_screenwidth(), picker.winfo_screenheight()
        picker.geometry(f"+{max(20, (sw - 460) // 2)}+{max(20, (sh - 360) // 2)}")

        ctk.CTkLabel(
            picker, text="Select Application Window to Monitor:",
            font=("Consolas", 12, "bold"), text_color=ACCENT_GREEN
        ).pack(anchor="w", padx=14, pady=(12, 6))

        scroll = ctk.CTkScrollableFrame(picker, fg_color=CARD_COLOR, border_width=1, border_color=BORDER_COLOR)
        scroll.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        def _choose(win: WindowInfo):
            comp = self.compliance_guard.check_text_restrictions(win.title, win.process_name)
            try:
                picker.grab_release()
                picker.destroy()
            except Exception:
                pass
            if not comp.allowed:
                self._handle_compliance_block(comp)
                self.target_var.set("Full Screen")
                self.target_mode = "Full Screen"
                return
            self.target_mode = "Specific Window"
            self.selected_window_hwnd = win.hwnd
            self.selected_window_title = win.title
            self.selected_region_bbox = None
            short = win.title[:18] + "..." if len(win.title) > 18 else win.title
            self.target_var.set(f"Win: {short}")
            self.engine.session_cache.prev_fingerprint = None
            self._set_status(f"Monitoring window: {win.title[:44]}", ACCENT_CYAN)

        for win in self.available_windows:
            ctk.CTkButton(
                scroll,
                text=win.label,
                command=lambda w=win: _choose(w),
                anchor="w",
                fg_color=SURFACE_COLOR,
                hover_color=ACCENT_DARK,
                text_color=TEXT_PRIMARY,
                font=("Consolas", 10),
                height=30,
            ).pack(fill="x", padx=4, pady=3)

        def _cancel():
            try:
                picker.grab_release()
                picker.destroy()
            except Exception:
                pass
            if self.target_mode != "Specific Window":
                self.target_var.set("Full Screen")

        picker.protocol("WM_DELETE_WINDOW", _cancel)

    # ── Session Lifecycle, Compliance Watchdog & Async Capture Loop ───────────

    def _compliance_watchdog_tick(self):
        if self._destroyed:
            return
        # Maintain topmost, owner detachment, and locked geometry ONLY when overlay is visible
        if self.is_overlay_visible:
            try:
                Win32Helper.detach_window_owner(self)
                Win32Helper.keep_topmost(self)
                if self.is_position_locked and self._locked_geometry:
                    lx, ly, lw, lh = self._locked_geometry
                    if self._current_logical_rect() != (lx, ly, lw, lh):
                        self._apply_geometry_enforced(lw, lh, lx, ly)
                if self.click_through_badge and self.click_through_badge.winfo_exists():
                    Win32Helper.keep_topmost(self.click_through_badge)
                self._refresh_privacy_badge()
            except Exception:
                pass
        comp = self.compliance_guard.check_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed:
            self._handle_compliance_block(comp)
        else:
            if self.compliance_banner.winfo_ismapped():
                self.compliance_banner.pack_forget()
                self.btn_start_stop.configure(state="normal")
                self.btn_snap_now.configure(state="normal")
                self._set_analysis_state("Ready", "Compliance verified — Ready", ACCENT_GREEN)
        self._schedule_after(4000, self._compliance_watchdog_tick)

    def recheck_compliance(self):
        comp = self.compliance_guard.check_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if comp.allowed:
            self.compliance_banner.pack_forget()
            self.btn_start_stop.configure(state="normal")
            self.btn_snap_now.configure(state="normal")
            self._set_analysis_state("Ready", "Compliance clear — Ready", ACCENT_GREEN)
        else:
            self._handle_compliance_block(comp)

    def _handle_compliance_block(self, comp: ComplianceStatus):
        if self.is_session_active:
            self.stop_analysis_session(status_msg=f"Disabled: {comp.reason}")
        if self.is_click_through:
            self.disable_click_through()
        self.lbl_compliance.configure(text=f"🛡 COMPLIANCE LOCK: {comp.reason}")
        if not self.compliance_banner.winfo_ismapped():
            self.compliance_banner.pack(fill="x", before=self.ctrl_card, pady=(0, 4))
        self.btn_start_stop.configure(state="disabled")
        self.btn_snap_now.configure(state="disabled")
        self._set_capture_indicator(active=False, text="🛡 LOCKED", color=ACCENT_DANGER)
        self._set_analysis_state("Error", f"Blocked: {comp.reason}", ACCENT_DANGER)
        self._update_countdown_display()

    def toggle_analysis_session(self):
        if self.is_session_active:
            self.stop_analysis_session()
        else:
            self.start_analysis_session()

    def start_analysis_session(self):
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed:
            self._handle_compliance_block(comp)
            return

        def _begin():
            self._cancel_event.clear()
            self.is_session_active = True
            self.is_paused = False
            self.consecutive_errors = 0
            self.reset_countdown()
            self._ensure_countdown_loop()
            self.btn_start_stop.configure(
                text="⏹ STOP ANALYSIS", fg_color="#5e0c1a", hover_color=ACCENT_DANGER, text_color="#ffffff"
            )
            self.btn_pause.configure(text="⏸")
            self._set_capture_indicator(
                active=self.auto_analysis_var.get(),
                text="LIVE" if self.auto_analysis_var.get() else "ARMED",
                color=ACCENT_DANGER if self.auto_analysis_var.get() else ACCENT_GREEN,
            )
            if self.auto_analysis_var.get():
                self._show_scanning_feedback()
                self._schedule_after(180, lambda: self._run_capture_cycle(force_extract=True, force_regenerate=False))
            else:
                self._set_analysis_state("Ready", f"Session active (Manual — use {self._shortcut_summary().split('•')[0].strip()} or ⚡ Analyze)", ACCENT_CYAN)

        self._ensure_capture_consent(_begin)

    def _show_scanning_feedback(self):
        self._set_analysis_state("Analyzing", "Capturing screen & analyzing coding problem...", ACCENT_WARN)
        self._update_countdown_display()
        self.lbl_scenario_badge.configure(text="[ ANALYZING ]", text_color=ACCENT_WARN)
        self.lbl_error_strip.configure(
            text="⏳ Analyzing problem statement, I/O, constraints, sample tests & errors...",
            text_color=ACCENT_WARN,
        )
        if not self.engine.session_cache.prev_solution:
            self.lbl_question_title.configure(text="Analyzing coding question...")

    def stop_analysis_session(self, status_msg: str = "Analysis stopped • Screen capture inactive"):
        self.is_session_active = False
        self.is_paused = False
        self._cancel_event.set()
        self.btn_start_stop.configure(
            text="▶ START ANALYSIS", fg_color=ACCENT_DARK, hover_color=ACCENT_GREEN, text_color="#000000"
        )
        self.btn_pause.configure(text="⏸")
        self._set_capture_indicator(active=False, text="IDLE", color=TEXT_MUTED)
        self._update_countdown_display()
        self._set_analysis_state("Ready", status_msg, ACCENT_GREEN)

    def toggle_pause(self):
        if not self.is_session_active:
            self._set_status("Start an analysis session first", TEXT_MUTED)
            return
        self.is_paused = not self.is_paused
        if self.is_paused:
            self._cancel_event.set()
            self.btn_pause.configure(text="▶")
            self._set_capture_indicator(active=False, text="PAUSED", color=ACCENT_WARN)
            self._update_countdown_display()
            self._set_analysis_state("Ready", "Session paused • Auto-analysis timer paused", ACCENT_WARN)
        else:
            self._cancel_event.clear()
            self.btn_pause.configure(text="⏸")
            self._set_capture_indicator(
                active=self.auto_analysis_var.get(),
                text="LIVE" if self.auto_analysis_var.get() else "ARMED",
                color=ACCENT_DANGER if self.auto_analysis_var.get() else ACCENT_GREEN,
            )
            self._update_countdown_display()
            self._ensure_countdown_loop()
            self._set_analysis_state("Ready", "Session resumed", ACCENT_GREEN)

    def trigger_reanalyze_shortcut(self):
        """Up+Down (2s hold): analyze the current practice question again inside authorized environments only."""
        if self._destroyed:
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return
        self.trigger_manual_analysis()

    def _authorize_shortcut_capture(self):
        """Authorize screen capture directly when user explicitly triggers Alt+7 or Alt+8."""
        if not self.has_capture_consent:
            self.has_capture_consent = True
            self._refresh_privacy_badge()

    def _dispatch_pending_hotkey(self):
        pending = getattr(self, "_pending_hotkey_mode", None)
        self._pending_hotkey_mode = None
        if self._destroyed:
            return
        if pending == "mcq":
            self._schedule_after(40, self.trigger_mcq_analysis)
        elif pending == "code":
            self._schedule_after(40, self.switch_to_code_editor)

    def _run_alt7_code_analysis(self):
        if self._destroyed or self._analysis_in_flight or self.engine.is_analyzing:
            return
        if self.active_tab_var.get() != "Code":
            return
        self._cancel_event.clear()
        self._show_scanning_feedback()
        self._run_capture_cycle(force_extract=True, force_regenerate=False)

    def switch_to_code_editor(self):
        """Alt+7: immediately share screen, switch to Code editor tab, and analyze coding problem without prompting."""
        if self._destroyed:
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return

        if not self.is_overlay_visible:
            self.show_overlay()
        if self.is_minimized:
            self.toggle_minimize()
        try:
            self.lift()
        except Exception:
            pass
        self.tab_switcher.set("Code")
        self._on_tab_changed("Code")
        self._refresh_code_header_from_cache()
        if self.engine.session_cache.prev_solution and not self._get_box_text("Code"):
            self._set_box_text("Code", self.engine.session_cache.prev_solution.code or "")
        code_box = self.tab_boxes.get("Code")
        if code_box:
            try:
                code_box.focus_set()
            except Exception:
                pass

        self._authorize_shortcut_capture()

        if self._analysis_in_flight or self.engine.is_analyzing:
            self._pending_hotkey_mode = "code"
            self._cancel_event.set()
            self._set_status("Switched to Code editor (Alt+7) — queued screen analysis...", ACCENT_CYAN)
            return

        self._set_status("Switched to Code editor (Alt+7) — analyzing screen...", ACCENT_GREEN)
        self._schedule_after(150, self._run_alt7_code_analysis)

    def trigger_mcq_analysis(self):
        """Alt+8 / MCQ button: immediately share screen, open MCQs tab, and solve MCQ without prompting."""
        if self._destroyed:
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return

        if not self.is_overlay_visible:
            self.show_overlay()
        if self.is_minimized:
            self.toggle_minimize()
        try:
            self.lift()
        except Exception:
            pass

        self.tab_switcher.set("MCQs")
        self._on_tab_changed("MCQs")
        self._authorize_shortcut_capture()

        if self._analysis_in_flight or self.engine.is_analyzing:
            self._pending_hotkey_mode = "mcq"
            self._cancel_event.set()
            self._set_status("Queued MCQ screen analysis (Alt+8)...", ACCENT_WARN)
            return

        self._cancel_event.clear()
        self._set_analysis_state("Analyzing", "Capturing screen & analyzing MCQ options...", ACCENT_WARN)
        self._set_box_text("MCQs", "🔍 Capturing screen & analyzing MCQ question + options...\n")
        self._schedule_after(150, self._run_mcq_capture_cycle)

    def _run_mcq_capture_cycle(self):
        with self._analysis_lock:
            if self._analysis_in_flight or self.engine.is_analyzing or not self.has_capture_consent:
                return
            self._analysis_in_flight = True

        self._set_analysis_state("Analyzing", "Analyzing MCQ question & verifying correct option...", ACCENT_WARN)
        self._update_countdown_display()

        def _worker():
            img: Image.Image | None = None
            try:
                img, cap_err = self._capture_target_image()
                if img is None:
                    self._ui_call(lambda msg=(cap_err or "Capture failed"): self._finalize_error_ui(msg))
                    return
                res = self.engine.analyzer.analyze_mcq_screenshot(img, cancel_event=self._cancel_event)
                self.consecutive_errors = 0

                def _finish():
                    self._analysis_in_flight = False
                    self._apply_mcq_result(res)
                    self._refresh_quota_badge()
                    self.reset_countdown()
                    self._dispatch_pending_hotkey()

                self._ui_call(_finish)
            except InterruptedError:
                self._ui_call(self._finalize_idle_cycle)
            except Exception as exc:
                self.consecutive_errors += 1
                err_msg = str(exc)
                self._ui_call(lambda m=err_msg: self._finalize_error_ui(m))
            finally:
                if img is not None:
                    try:
                        img.close()
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_mcq_result(self, res: McqAnalysisResult):
        if self._destroyed:
            return
        self.tab_switcher.set("MCQs")
        self._on_tab_changed("MCQs")
        self._set_box_text("MCQs", res.editor_text)

        if not res.has_mcq_question or not res.items:
            self.lbl_scenario_badge.configure(text="[ NO MCQ ]", text_color=ACCENT_WARN)
            self.lbl_question_title.configure(text="No MCQ question visible on screen")
            self.lbl_error_strip.configure(
                text="○ No MCQ detected — make sure question & options A-D are visible, then press Alt+8",
                text_color=ACCENT_WARN,
            )
            self.error_strip_frame.configure(border_color=ACCENT_WARN)
            self._set_analysis_state("Completed", "No MCQ detected on screen", ACCENT_WARN)
            return

        self.engine.session_cache.last_mcq_result = res
        first_q = res.items[0].question_text or f"Question {res.items[0].question_number}"
        q_short = first_q[:54] + "..." if len(first_q) > 54 else first_q
        self.lbl_scenario_badge.configure(text="[ MCQ SOLVED ]", text_color=ACCENT_GREEN)
        self.lbl_question_title.configure(text=f"MCQ Q{res.items[0].question_number}: {q_short}")
        self.lbl_meta_info.configure(
            text=f"Mode: MCQ • Correct: {res.headline_answer} • {res.timing_summary}"
        )
        self.lbl_error_strip.configure(
            text=f"✅ Correct Option: {res.headline_answer}",
            text_color=ACCENT_GREEN,
        )
        self.error_strip_frame.configure(border_color=ACCENT_GREEN)
        self._refresh_privacy_badge()
        fo_note = getattr(self.engine.analyzer, "last_failover_notice", "")
        done_msg = f"MCQ Answer: {res.headline_answer}" + (f" • {fo_note}" if fo_note else "")
        self._set_analysis_state("Completed", done_msg, ACCENT_GREEN)

    def trigger_f10_analysis(self):
        """Backward-compatible wrapper routing to authorized manual re-analysis."""
        self.trigger_reanalyze_shortcut()

    def trigger_manual_analysis(self):
        if self._analysis_in_flight or self.engine.is_analyzing:
            self._set_status("Analysis already in progress", ACCENT_WARN)
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return

        def _go():
            self._cancel_event.clear()
            self._show_scanning_feedback()
            self._schedule_after(150, lambda: self._run_capture_cycle(force_extract=True, force_regenerate=False))

        self._ensure_capture_consent(_go)

    def force_regenerate_now(self):
        if self._analysis_in_flight or self.engine.is_analyzing:
            self._set_status("Analysis already in progress", ACCENT_WARN)
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return
        if not self.has_capture_consent:
            self.trigger_manual_analysis()
            return
        self._cancel_event.clear()
        self._show_scanning_feedback()
        self._run_capture_cycle(force_extract=True, force_regenerate=True)

    # ── 33s Reanalysis Countdown Timer ────────────────────────────────────────

    def _update_countdown_display(self):
        if self._destroyed:
            return
        if self._analysis_in_flight or self.engine.is_analyzing:
            txt, col = "⏱ Analyzing...", ACCENT_WARN
        elif not self.is_session_active:
            txt, col = f"⏱ {self._get_interval_seconds()}s", TEXT_MUTED
        elif self.is_paused:
            txt, col = f"⏸ {self._countdown_remaining}s", ACCENT_WARN
        elif not self.auto_analysis_var.get():
            txt, col = "⏱ Manual", ACCENT_CYAN
        else:
            txt = f"⏱ {self._countdown_remaining}s"
            col = ACCENT_CYAN if self._countdown_remaining > 5 else ACCENT_GREEN
        try:
            self.lbl_countdown.configure(text=txt, text_color=col)
        except Exception:
            pass

    def reset_countdown(self):
        self._countdown_remaining = self._get_interval_seconds()
        self._update_countdown_display()

    def _ensure_countdown_loop(self):
        if self._destroyed:
            return
        if self._countdown_after_id:
            try:
                self.after_cancel(self._countdown_after_id)
            except Exception:
                pass
            self._countdown_after_id = None
        self._countdown_after_id = self._schedule_after(1000, self._countdown_tick)

    def _countdown_tick(self):
        self._countdown_after_id = None
        if self._destroyed:
            return
        snap = self.get_quota_snapshot()
        if snap["is_rate_limited"] or snap["cooldown_seconds"] > 0:
            self._refresh_quota_badge()
        if (
            self.is_session_active
            and not self.is_paused
            and self.auto_analysis_var.get()
            and not self._analysis_in_flight
            and not self.engine.is_analyzing
        ):
            if self._countdown_remaining > 0:
                self._countdown_remaining -= 1
                self._update_countdown_display()
            if self._countdown_remaining <= 0:
                comp = self.compliance_guard.is_authorized_practice_environment(
                    target_window_title=self.selected_window_title,
                    exclude_hwnds=self._own_hwnds(),
                )
                if not comp.allowed:
                    self._handle_compliance_block(comp)
                else:
                    self._run_capture_cycle(force_extract=False, force_regenerate=False)
        else:
            self._update_countdown_display()
        self._ensure_countdown_loop()

    def _schedule_next_tick(self, immediate: bool = False):
        if self._destroyed or not self.is_session_active or self.is_paused or not self.auto_analysis_var.get():
            self._update_countdown_display()
            return
        if immediate:
            self._countdown_remaining = 0
            self._run_capture_cycle(force_extract=False, force_regenerate=False)
        else:
            self.reset_countdown()
        self._ensure_countdown_loop()

    def _capture_target_image(self) -> tuple[Image.Image | None, str]:
        """Capture an ephemeral screenshot in RAM, completely excluding overlay & Agent Prayath app."""
        if self.target_mode == "Screen Region" and self.selected_region_bbox:
            bbox = self.selected_region_bbox
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
        elif self.target_mode == "Specific Window" and self.selected_window_hwnd:
            bbox = Win32Helper.get_window_bbox(self.selected_window_hwnd)
            if not bbox:
                return None, "Target window minimized or closed"
            img = ImageGrab.grab(bbox=bbox, all_screens=True)
        else:
            try:
                img = ImageGrab.grab(all_screens=True)
                bbox = Win32Helper.get_virtual_screen_bbox()
            except Exception:
                img = ImageGrab.grab()
                bbox = (0, 0, img.width, img.height)

        # Fallback geometric masking if OS-level WDA_EXCLUDEFROMCAPTURE is unsupported
        windows_to_mask = []
        if not self.wda_excluded:
            windows_to_mask.append(self)
        if self.app and not getattr(self, "app_wda_excluded", False):
            windows_to_mask.append(self.app)
        for win in windows_to_mask:
            try:
                if win and win.winfo_exists() and win.winfo_viewable():
                    ox1 = win.winfo_rootx()
                    oy1 = win.winfo_rooty()
                    ox2 = ox1 + win.winfo_width()
                    oy2 = oy1 + win.winfo_height()
                    masked = mask_overlay_region(img, bbox, (ox1, oy1, ox2, oy2))
                    if masked is not img:
                        img.close()
                        img = masked
            except Exception:
                pass

        # Downscale high-res screens to <=1440px to keep CPU/RAM, upload size, and AI latency low
        if img.width > 1600:
            ratio = 1440 / img.width
            resampling = getattr(Image, "Resampling", Image)
            resized = img.resize((1440, max(1, int(img.height * ratio))), resampling.LANCZOS)
            img.close()
            img = resized

        return img, ""

    def _finalize_idle_cycle(self):
        self._analysis_in_flight = False
        self._refresh_quota_badge()
        self.reset_countdown()
        self._dispatch_pending_hotkey()

    def _finalize_outcome_ui(self, outcome: AnalysisOutcome):
        self._analysis_in_flight = False
        self._apply_outcome(outcome)
        self._refresh_quota_badge()
        self.reset_countdown()
        self._dispatch_pending_hotkey()

    def _finalize_error_ui(self, err_msg: str):
        self._analysis_in_flight = False
        self._refresh_quota_badge()
        self._handle_analysis_error(err_msg)
        self.reset_countdown()
        self._dispatch_pending_hotkey()

    def _run_capture_cycle(self, force_extract: bool, force_regenerate: bool):
        with self._analysis_lock:
            if self._analysis_in_flight or self.engine.is_analyzing or not self.has_capture_consent:
                return
            self._analysis_in_flight = True

        self._set_analysis_state("Analyzing", "Capturing screen & analyzing question...", ACCENT_WARN)
        self._update_countdown_display()
        selected_lang = self.lang_var.get()

        def _worker():
            img: Image.Image | None = None
            try:
                img, cap_err = self._capture_target_image()
                if img is None:
                    self._ui_call(lambda msg=(cap_err or "Capture failed"): self._finalize_error_ui(msg))
                    return

                self._ui_call(lambda: self._set_analysis_state("Analyzing", "Analyzing complete question & code...", ACCENT_WARN))
                outcome = self.engine.process_screenshot(
                    img,
                    selected_language=selected_lang,
                    force_extract=force_extract,
                    force_regenerate=force_regenerate,
                    cancel_event=self._cancel_event,
                )
                self.consecutive_errors = 0
                self._ui_call(lambda: self._finalize_outcome_ui(outcome))
            except InterruptedError:
                self._ui_call(self._finalize_idle_cycle)
            except Exception as exc:
                self.consecutive_errors += 1
                err_msg = str(exc)
                self._ui_call(lambda m=err_msg: self._finalize_error_ui(m))
            finally:
                if img is not None:
                    try:
                        img.close()
                    except Exception:
                        pass

        threading.Thread(target=_worker, daemon=True).start()

    # ── UI Updates from Analysis Outcomes ─────────────────────────────────────

    def _apply_outcome(self, outcome: AnalysisOutcome):
        if self._destroyed:
            return

        scenario = outcome.scenario
        badge_map = {
            "SKIPPED_UNCHANGED": ("[ CACHED ]", ACCENT_GREEN),
            "SKIPPED_UNIFORM": ("[ IDLE ]", TEXT_MUTED),
            "A_SAME_QUESTION_SAME_CODE": ("[ SAME Q & CODE ]", ACCENT_GREEN),
            "B_MODIFIED_CODE": ("[ CODE UPDATED ]", ACCENT_CYAN),
            "C_NEW_QUESTION": ("[ NEW QUESTION ]", ACCENT_GREEN),
            "C_CACHE_HIT": ("[ CACHE HIT ]", ACCENT_CYAN),
            "D_NO_QUESTION": ("[ NO QUESTION ]", ACCENT_WARN),
            "D_INCOMPLETE_QUESTION": ("[ INCOMPLETE ]", ACCENT_WARN),
        }
        badge_txt, badge_col = badge_map.get(scenario, (f"[ {scenario} ]", TEXT_MUTED))
        self.lbl_scenario_badge.configure(text=badge_txt, text_color=badge_col)

        if scenario in ("SKIPPED_UNCHANGED", "SKIPPED_UNIFORM"):
            self._set_analysis_state("Completed", outcome.status_message or "Completed", TEXT_MUTED)
            return

        if scenario == "D_NO_QUESTION":
            self.lbl_error_strip.configure(
                text="○ Idle: No coding question detected on screen (waiting for problem)",
                text_color=ACCENT_WARN,
            )
            self.error_strip_frame.configure(border_color=BORDER_COLOR)
            if not self.engine.session_cache.prev_solution:
                self.lbl_question_title.configure(text="No coding question visible on screen")
                self._set_box_text("Code", "")
            self._set_analysis_state("Completed", outcome.status_message, ACCENT_WARN)
            return

        if scenario == "D_INCOMPLETE_QUESTION":
            q = outcome.question
            if q:
                self.lbl_question_title.configure(text=q.question_title or "Incomplete Coding Question")
                self._render_problem_tab(q)
            self.lbl_error_strip.configure(
                text=f"⚠️ {outcome.status_message}",
                text_color=ACCENT_WARN,
            )
            self.error_strip_frame.configure(border_color=ACCENT_WARN)
            if not self.engine.session_cache.prev_solution:
                self._set_box_text("Code", "")
            self._set_analysis_state("Completed", outcome.status_message, ACCENT_WARN)
            return

        q = outcome.question
        if q and q.has_programming_question:
            title = q.question_title or "Untitled Coding Problem"
            self.lbl_question_title.configure(text=title)
            self._render_problem_tab(q)

        sol = outcome.solution
        if sol:
            # Display ONLY final executable code (strip comments/explanations); avoid unnecessary overwrites
            clean_code = strip_comments_and_noncode(sol.code or "", sol.language)
            sol.code = clean_code
            if scenario != "A_SAME_QUESTION_SAME_CODE" or self._get_box_text("Code") != clean_code.strip():
                self._set_box_text("Code", clean_code)
            syntax_tag = "OK" if sol.syntax_valid else "WARN"
            test_tag = f" • {sol.local_test_summary}" if sol.local_test_summary else ""
            speed_tag = f" • {outcome.timing_summary}" if getattr(outcome, "timing_summary", "") else ""
            self.lbl_meta_info.configure(
                text=(
                    f"Lang: {sol.language} • Time: {sol.time_complexity} • "
                    f"Space: {sol.space_complexity} • Syntax: {syntax_tag}{test_tag}{speed_tag}"
                )
            )
            self._render_details_tab(sol)

        rev = outcome.change_analysis
        if rev:
            self._render_review_tab(rev)
            if rev.status == "CORRECT" and not rev.issues:
                self.lbl_error_strip.configure(
                    text=f"✅ Error Check: No bugs found in editor code ({rev.summary or 'Looks good!'})",
                    text_color=ACCENT_GREEN,
                )
                self.error_strip_frame.configure(border_color=ACCENT_GREEN)
            else:
                issue_count = len(rev.issues)
                first_issue = rev.issues[0] if rev.issues else (rev.summary or rev.status)
                self.lbl_error_strip.configure(
                    text=f"⚠️ Errors Detected ({max(1, issue_count)}): {first_issue} • See Review/Fix tab",
                    text_color=ACCENT_WARN if rev.status != "BUGS_FOUND" else ACCENT_DANGER,
                )
                self.error_strip_frame.configure(
                    border_color=ACCENT_WARN if rev.status != "BUGS_FOUND" else ACCENT_DANGER
                )
        elif sol:
            self._set_box_text("Review / Fix", "Monitoring your editor code & compiler output for errors.")
            verify_txt = sol.local_test_summary or sol.syntax_message
            self.lbl_error_strip.configure(
                text=f"✅ Verified Solution Ready • {verify_txt}",
                text_color=ACCENT_GREEN,
            )
            self.error_strip_frame.configure(border_color=BORDER_COLOR)

        if scenario in ("C_NEW_QUESTION", "C_CACHE_HIT"):
            self.tab_switcher.set("Code")
            self._on_tab_changed("Code")

        self._refresh_privacy_badge()
        fo_note = getattr(self.engine.analyzer, "last_failover_notice", "")
        final_msg = f"{outcome.status_message or 'Completed'} • {fo_note}" if fo_note else (outcome.status_message or "Completed")
        self._set_analysis_state("Completed", final_msg, ACCENT_GREEN)

    def _render_problem_tab(self, q: ExtractedQuestionContext):
        parts = [
            f"TITLE: {q.question_title or 'N/A'}",
            f"DETECTED LANGUAGE: {q.detected_language} | I/O STYLE: {q.io_style}",
            f"EXPECTED COMPLEXITY: {q.expected_time_complexity or 'Optimal for constraints'}",
            f"COMPLETENESS: {'Complete' if q.is_complete_question else f'Incomplete ({q.missing_details})'}",
            "",
            "PROBLEM STATEMENT:",
            q.problem_statement or "(not captured)",
        ]
        if q.input_format:
            parts.extend(["", "INPUT FORMAT:", q.input_format])
        if q.output_format:
            parts.extend(["", "OUTPUT FORMAT:", q.output_format])
        if q.constraints:
            parts.extend(["", "CONSTRAINTS:", q.constraints])
        if q.edge_cases:
            parts.append("")
            parts.append("ANALYZED EDGE CASES:")
            for ec in q.edge_cases:
                parts.append(f"  • {ec}")
        if q.sample_test_cases:
            parts.append("")
            parts.append("SAMPLE TEST CASES:")
            for idx, tc in enumerate(q.sample_test_cases, 1):
                parts.append(f"  Case {idx}: Input={tc.get('input', '')} | Output={tc.get('output', '')}")
                if tc.get("explanation"):
                    parts.append(f"    Note: {tc['explanation']}")
        if q.existing_code:
            parts.extend(["", "DETECTED EDITOR CODE:", q.existing_code])
        if q.visible_errors:
            parts.extend(["", "VISIBLE COMPILER / RUNTIME ERRORS:", q.visible_errors])
        self._set_box_text("Problem", "\n".join(parts))

    def _render_details_tab(self, sol: GeneratedSolution):
        parts = [
            f"LANGUAGE: {sol.language}",
            f"TIME COMPLEXITY: {sol.time_complexity}",
            f"SPACE COMPLEXITY: {sol.space_complexity}",
            f"LOCAL SYNTAX CHECK: {sol.syntax_message}",
        ]
        if sol.local_test_summary:
            parts.append(f"LOCAL SAMPLE RUNNER: {sol.local_test_summary}")
        if sol.io_handling:
            parts.extend(["", "I/O HANDLING:", sol.io_handling])
        if sol.explanation:
            parts.extend(["", "EXPLANATION:", sol.explanation])
        if sol.edge_cases:
            parts.append("")
            parts.append("EDGE CASES HANDLED:")
            for ec in sol.edge_cases:
                parts.append(f"  • {ec}")
        if sol.sample_validation:
            parts.append("")
            parts.append("SAMPLE TEST-CASE VALIDATION:")
            for idx, sv in enumerate(sol.sample_validation, 1):
                passed = "✅ PASS" if sv.get("passed", True) else "⚠️ CHECK"
                parts.append(
                    f"  [{passed}] Case {idx}: in={sv.get('input', '')} -> "
                    f"expected={sv.get('expected_output', '')} | traced={sv.get('traced_output', '')}"
                )
        self._set_box_text("Details & Tests", "\n".join(parts))

    def _render_review_tab(self, rev: CodeChangeAnalysis):
        parts = [
            f"CODE CHANGE REVIEW STATUS: {rev.status}",
            f"SUMMARY: {rev.summary or 'Code change analyzed.'}",
        ]
        if rev.issues:
            parts.append("")
            parts.append("IDENTIFIED ISSUES / OBSERVATIONS:")
            for issue in rev.issues:
                parts.append(f"  • {issue}")
        if rev.corrections:
            parts.extend(["", "TARGETED CORRECTIONS:", rev.corrections])
        if rev.corrected_code:
            parts.extend(["", "MINIMALLY CORRECTED CODE:", rev.corrected_code])
        if rev.sample_validation:
            parts.append("")
            parts.append("UPDATED CODE SAMPLE VALIDATION:")
            for idx, sv in enumerate(rev.sample_validation, 1):
                passed = "✅ PASS" if sv.get("passed", True) else "❌ FAIL"
                parts.append(
                    f"  [{passed}] Case {idx}: expected={sv.get('expected_output', '')} | "
                    f"traced={sv.get('traced_output', '')}"
                )
        self._set_box_text("Review / Fix", "\n".join(parts))

    def open_api_key_dialog(self):
        cur_key = ""
        cur_model = "Auto-Best (Recommended)"
        if hasattr(self.app, "session") and isinstance(self.app.session, dict):
            cur_key = self.app.session.get("api_key", "")
            cur_model = self.app.session.get("openrouter_model") or cur_model
        backend = getattr(self.app, "backend", None)
        if backend and getattr(backend, "preferred_model", None):
            cur_model = backend.preferred_model

        def _apply_new_model(chosen_model: str):
            if self.model_saver:
                self.model_saver(chosen_model)
            else:
                if hasattr(self.app, "session") and isinstance(self.app.session, dict):
                    self.app.session["openrouter_model"] = chosen_model
                b = getattr(self.app, "backend", None)
                if b:
                    b.preferred_model = chosen_model
                    if hasattr(b, "_preferred_model"):
                        b._preferred_model = None

        def _apply_new_key(new_key: str):
            if self.api_key_saver:
                self.api_key_saver(new_key)
            elif hasattr(self.app, "session") and isinstance(self.app.session, dict):
                self.app.session["api_key"] = new_key
            self.quota_tracker.reset_cooldown(new_key, "")
            k, prov = self._current_api_key_and_provider()
            self.quota_tracker.reset_cooldown(k, prov)
            self._refresh_privacy_badge()
            self.refresh_live_key_quota()
            b = getattr(self.app, "backend", None)
            active_m = getattr(b, "preferred_model", None) or "Auto-Best"
            self._set_status(f"API linked & model active ({active_m})!", ACCENT_GREEN)

        OverlayApiKeyModal(
            self,
            cur_key,
            self.api_validator,
            _apply_new_key,
            provider_links=self.provider_links,
            model_choices=self.model_choices,
            current_model=cur_model,
            on_save_model=_apply_new_model,
        )

    def _handle_analysis_error(self, err_msg: str):
        short = err_msg.splitlines()[0][:85] if err_msg else "Unknown AI error"
        # Preserve previous solution if analysis fails
        if self.engine.session_cache.prev_solution and not self._get_box_text("Code"):
            self._set_box_text("Code", self.engine.session_cache.prev_solution.code or "")
        self._refresh_quota_badge()
        if "NO_UPLINK" in err_msg:
            self.stop_analysis_session("API key required — click '🔑 API' to link your Gemini key")
            self._set_analysis_state("Error", "Error: API key required — click '🔑 API' to link key", ACCENT_DANGER)
            return
        if "RATE_LIMIT:" in err_msg or "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
            snap = self.get_quota_snapshot()
            rate_line = snap["badge_text"]
            self.lbl_error_strip.configure(text=f"⏳ {rate_line}", text_color=ACCENT_DANGER)
            self.error_strip_frame.configure(border_color=ACCENT_DANGER)
            if snap.get("rpd_remaining") == 0 and self.is_session_active:
                self.toggle_pause()
            self._set_analysis_state("Error", rate_line, ACCENT_DANGER)
            return
        if "CAMPUS ACCESS SUSPENDED" in err_msg or "API_KEY_INVALID" in err_msg or "401" in err_msg:
            self.stop_analysis_session(f"Stopped: {short}")
            self._set_analysis_state("Error", f"Error: {short}", ACCENT_DANGER)
            return
        if self.consecutive_errors >= 3 and self.is_session_active:
            self.toggle_pause()
            self._set_analysis_state("Error", f"Error (paused after 3 failures): {short}", ACCENT_DANGER)
            return
        self._set_analysis_state("Error", f"Error (previous solution preserved): {short}", ACCENT_DANGER)

    def _current_active_code_payload(self) -> str:
        tab = self.active_tab_var.get()
        if tab == "MCQs" and self.engine.session_cache.last_mcq_result and self.engine.session_cache.last_mcq_result.headline_answer:
            return self.engine.session_cache.last_mcq_result.headline_answer.strip()
        if tab == "MCQs":
            return self._get_box_text("MCQs").strip()
        if tab == "Review / Fix" and self.engine.session_cache.last_change_analysis:
            return (
                self.engine.session_cache.last_change_analysis.corrected_code
                or self.engine.session_cache.last_change_analysis.corrections
                or self._get_box_text("Review / Fix")
            ).strip()
        if self.engine.session_cache.prev_solution and self.engine.session_cache.prev_solution.code:
            return self.engine.session_cache.prev_solution.code.strip()
        return self._get_box_text("Code").strip()

    def copy_current_code(self):
        payload = self._current_active_code_payload()
        if not payload:
            self._set_status("Nothing to copy yet", ACCENT_WARN)
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(payload)
            self.update_idletasks()
            self.btn_copy_code.configure(text="✔ COPIED!")
            self._schedule_after(1500, lambda: self._on_tab_changed(self.active_tab_var.get()))
            self._set_status("Code copied to clipboard", ACCENT_GREEN)
        except Exception as exc:
            self._set_status(f"Copy failed: {exc}", ACCENT_DANGER)

    def trigger_type_into_editor(self):
        """Wait for user click in target code editor and type the generated solution cleanly (bypasses paste blocks)."""
        if self._destroyed or self._is_typing_to_editor:
            return
        comp = self.compliance_guard.is_authorized_practice_environment(
            target_window_title=self.selected_window_title,
            exclude_hwnds=self._own_hwnds(),
        )
        if not comp.allowed or self._is_system_locked():
            block = comp if not comp.allowed else ComplianceStatus(False, "System lock is active", "System Lock")
            self._handle_compliance_block(block)
            return

        payload = self._current_active_code_payload()
        if not payload:
            self._set_status("No code ready yet — analyze a problem first", ACCENT_WARN)
            return

        self._is_typing_to_editor = True
        self._abort_typing_event.clear()
        self._set_status("Click inside your code editor within 12s to insert code (ESC aborts)...", ACCENT_CYAN)

        was_visible = self.is_overlay_visible
        overlay_bbox = None
        try:
            overlay_bbox = (
                self.winfo_rootx(),
                self.winfo_rooty(),
                self.winfo_rootx() + self.winfo_width(),
                self.winfo_rooty() + self.winfo_height(),
            )
        except Exception:
            overlay_bbox = None

        if was_visible:
            self.hide_overlay()

        def _worker():
            click_evt = threading.Event()

            def _on_esc(key):
                if key == pynput_keyboard.Key.esc:
                    self._abort_typing_event.set()
                    click_evt.set()
                    return False

            def _on_click(x, y, _button, pressed):
                if not pressed:
                    return
                if overlay_bbox and was_visible:
                    # Wait briefly if click fell on overlay spot before hide completed
                    pass
                click_evt.set()
                return False

            kb_abort_listener = None
            mouse_listener = None
            try:
                kb_abort_listener = pynput_keyboard.Listener(on_press=_on_esc)
                kb_abort_listener.daemon = True
                kb_abort_listener.start()

                time.sleep(0.15)
                mouse_listener = pynput_mouse.Listener(on_click=_on_click)
                mouse_listener.daemon = True
                mouse_listener.start()

                clicked = click_evt.wait(timeout=12.0)
            finally:
                for lst in (mouse_listener,):
                    if lst:
                        try:
                            lst.stop()
                        except Exception:
                            pass

            status_done = ("Completed", "Code inserted into editor!", ACCENT_GREEN)
            try:
                if self._abort_typing_event.is_set():
                    status_done = ("Ready", "Editor typing cancelled by ESC", ACCENT_WARN)
                elif not clicked:
                    status_done = ("Ready", "Timed out waiting for editor click", ACCENT_WARN)
                else:
                    time.sleep(0.25)
                    kb_ctrl = pynput_keyboard.Controller()
                    if self.clear_editor_on_type_var.get() and not self._abort_typing_event.is_set():
                        kb_ctrl.press(pynput_keyboard.Key.ctrl)
                        kb_ctrl.press("a")
                        kb_ctrl.release("a")
                        kb_ctrl.release(pynput_keyboard.Key.ctrl)
                        time.sleep(0.08)
                        kb_ctrl.press(pynput_keyboard.Key.backspace)
                        kb_ctrl.release(pynput_keyboard.Key.backspace)
                        time.sleep(0.15)

                    if self.fast_paste_var.get() and not self._abort_typing_event.is_set():
                        def _do_paste():
                            self.clipboard_clear()
                            self.clipboard_append(payload)
                            self.update_idletasks()
                        self._ui_call(_do_paste)
                        time.sleep(0.15)
                        kb_ctrl.press(pynput_keyboard.Key.ctrl)
                        kb_ctrl.press("v")
                        kb_ctrl.release("v")
                        kb_ctrl.release(pynput_keyboard.Key.ctrl)
                    else:
                        self._type_payload_keystrokes(kb_ctrl, payload)
                        if self._abort_typing_event.is_set():
                            status_done = ("Ready", "Editor typing aborted (ESC)", ACCENT_WARN)
            except Exception as exc:
                status_done = ("Error", f"Editor typing failed: {exc}", ACCENT_DANGER)
            finally:
                if kb_abort_listener:
                    try:
                        kb_abort_listener.stop()
                    except Exception:
                        pass

                def _finish_ui():
                    self._is_typing_to_editor = False
                    if was_visible and not self._destroyed:
                        self.show_overlay()
                    st, msg, col = status_done
                    self._set_analysis_state(st, msg, col)

                self._ui_call(_finish_ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _type_payload_keystrokes(self, kb_ctrl: Any, payload: str):
        """Type code lines directly via keystrokes cleanly without requiring clipboard paste."""
        lines = payload.replace("\r\n", "\n").splitlines()
        for idx, line in enumerate(lines):
            if self._abort_typing_event.is_set() or self._destroyed:
                return
            for ch in line:
                if self._abort_typing_event.is_set() or self._destroyed:
                    return
                kb_ctrl.type(ch)
                time.sleep(0.005)
            if idx < len(lines) - 1 and not self._abort_typing_event.is_set():
                kb_ctrl.press(pynput_keyboard.Key.enter)
                kb_ctrl.release(pynput_keyboard.Key.enter)
                time.sleep(0.03)

    def _pulse_capture_indicator(self):
        if self._destroyed:
            return
        if self.is_session_active and not self.is_paused and self.auto_analysis_var.get():
            self._capture_pulse_state = not self._capture_pulse_state
            self.lbl_capture_dot.configure(
                text="●" if self._capture_pulse_state else "◉",
                text_color=ACCENT_DANGER,
            )
        self._schedule_after(700, self._pulse_capture_indicator)

    def _set_capture_indicator(self, active: bool, text: str, color: str):
        if self._destroyed:
            return
        self.lbl_capture_dot.configure(text="●" if active else "○", text_color=color)
        if active:
            self.lbl_brand.configure(text=f">_ PRAYATH • {text}")
        else:
            self.lbl_brand.configure(text=">_ PRAYATH")

    def _set_analysis_state(self, state: str, detail_msg: str = "", color: str | None = None):
        if self._destroyed:
            return
        canonical = state if state in ("Ready", "Analyzing", "Completed", "Error") else "Ready"
        self.analysis_state = canonical
        badge_map = {
            "Ready": ("● Ready", ACCENT_GREEN),
            "Analyzing": ("⟳ Analyzing", ACCENT_WARN),
            "Completed": ("✔ Completed", ACCENT_GREEN),
            "Error": ("✖ Error", ACCENT_DANGER),
        }
        badge_txt, default_col = badge_map[canonical]
        col = color or default_col
        try:
            self.lbl_state_badge.configure(text=badge_txt, text_color=default_col)
        except Exception:
            pass
        status_text = detail_msg or canonical
        self._set_status(status_text, col)

    def _set_status(self, text: str, color: str = ACCENT_GREEN):
        if self._destroyed:
            return
        self.lbl_status.configure(text=text, text_color=color)

    # ── Clean Shutdown ────────────────────────────────────────────────────────

    def close_overlay(self):
        """Stop screen capture, discard all temporary caches, release hooks, and close."""
        if self._destroyed:
            return
        self._destroyed = True
        self.is_session_active = False
        self.is_paused = False
        self._cancel_event.set()

        for aid in self._after_ids:
            try:
                self.after_cancel(aid)
            except Exception:
                pass
        self._after_ids.clear()
        self._countdown_after_id = None

        if self.is_click_through:
            Win32Helper.set_click_through(self, False)
            self.is_click_through = False

        if self.click_through_badge:
            try:
                self.click_through_badge.destroy()
            except Exception:
                pass
            self.click_through_badge = None

        if getattr(self, "_chord_tracker", None):
            try:
                self._chord_tracker.stop()
            except Exception:
                pass

        if self._hotkey_listener:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

        self.engine.reset_session()

        try:
            self.destroy()
        except Exception:
            pass

        if hasattr(self.app, "smart_coding_overlay"):
            self.app.smart_coding_overlay = None
