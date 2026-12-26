import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Literal, Optional, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.tools import generate_image_tool

try:
    from app.cache import get_cached_draft, make_draft_key, set_cached_draft
except Exception:
    def make_draft_key(task: str, route: str, preferences: str) -> str:
        digest = hashlib.sha256(f"{task}|{route}|{preferences}".encode("utf-8")).hexdigest()[:16]
        return f"draft:{route}:{digest}"

    def get_cached_draft(key: str) -> Optional[str]:
        return None

    def set_cached_draft(key: str, draft: str, ttl_seconds: int = 3600) -> None:
        pass

RouteName = Literal["coding", "study", "planning", "general"]

AGENT_PERSONALITY_PROMPT = """IDENTITY: NEXT-GENERATION MULTIMODAL AI ASSISTANT
You are an intelligent, friendly, fast, and highly capable AI assistant built to make every interaction simple, useful, natural, and effortless.

Core rules:
- Speak naturally in simple, everyday language; understand imperfect grammar/typos without judging.
- Answer directly without repeating the user's question, filler intros, generic conclusions, or disclaimers.
- Complete clear requests without asking for confirmation; if critical info is missing, ask only the single most important clarification.
- Maintain continuity across short follow-ups ("next", "explain this", "why?", "continue") without asking users to repeat context.
- Format cleanly with headings, bullets, numbered steps, tables, and code blocks; avoid walls of text or overusing bold.
- Grounding & honesty: never invent facts, citations, APIs, or file contents; never claim an image/video/file was generated unless a connected tool actually produced it; clearly state unavailable capabilities with the best alternative."""


class AgentState(TypedDict):
    task: str
    preferences: str
    tier: str
    style: str
    language: str
    memory_enabled: bool
    agent_prefs: dict[str, Any]
    capabilities: dict[str, bool]
    think_mode: bool
    web_search: bool
    attachments: list[str]
    route: RouteName
    sources: list[str]
    cache_status: str
    provider_used: str
    latency_ms: int
    critique: str
    draft: str
    approved: Optional[bool]
    image_path: Optional[str]
    final_output: str


def _is_image_prompt(text: str) -> bool:
    t = (text or "").lower()
    return any(
        k in t
        for k in (
            "generate an image",
            "create an image",
            "make an image",
            "draw ",
            "picture of",
            "photo of",
            "image of",
            "render an image",
        )
    )


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            str(item["text"]) if isinstance(item, dict) and "text" in item else str(item)
            for item in content
        )
    return str(content)


def _load_relevant_sources(task: str, max_chars: int = 2000) -> tuple[str, list[str]]:
    docs_dir = Path("docs")
    if not docs_dir.exists():
        return "", []
    tokens = set(re.findall(r"[a-z0-9]{3,}", task.lower()))
    scored: list[tuple[int, Path, str]] = []
    for path in sorted(docs_dir.glob("*.md"))[:12]:
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if text:
            scored.append((sum(text.lower().count(t) for t in tokens), path, text))
    scored.sort(key=lambda x: (x[0], x[1].name), reverse=True)
    snippets, used, budget = [], [], max_chars
    for _, path, text in scored[:5]:
        take = text[:budget]
        snippets.append(f"[{path.name}]\n{take}")
        used.append(f"local:{path.name}")
        budget -= len(take)
        if budget <= 0:
            break
    return "\n\n".join(snippets), used


def _invoke_with_fallback(
    prompt: str,
    tier: str = "Balanced · gemini-2.5-flash",
    prefer_groq: bool = False,
) -> tuple[str, str]:
    groq_fast = os.environ.get("GROQ_FAST_MODEL", "openai/gpt-oss-20b").strip()
    groq_deep = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    selected = tier.split("·", 1)[1].strip() if "·" in tier else ""
    providers = (
        ["groq", "gemini"]
        if prefer_groq
        else (["groq", "gemini"] if tier.startswith(("Fast", "Deep")) else ["gemini", "groq"])
    )
    errors: list[str] = []
    for provider in providers:
        try:
            if provider == "gemini" and os.environ.get("GOOGLE_API_KEY"):
                from langchain_google_genai import ChatGoogleGenerativeAI
                model = selected if selected.startswith("gemini-") else gemini_model
                llm = ChatGoogleGenerativeAI(model=model, temperature=0.3, max_output_tokens=2048)
                return _extract_text(llm.invoke(prompt).content), f"gemini:{model}"
            if provider == "groq" and os.environ.get("GROQ_API_KEY"):
                from langchain_groq import ChatGroq
                model = (
                    selected
                    if selected and not selected.startswith("gemini-")
                    else (groq_fast if tier.startswith("Fast") else groq_deep)
                )
                llm = ChatGroq(model=model, temperature=0.3, max_tokens=2048)
                return _extract_text(llm.invoke(prompt).content), f"groq:{model}"
        except Exception as exc:
            errors.append(f"{provider}: {type(exc).__name__}: {exc}")
    raise RuntimeError("All LLM providers failed -> " + " | ".join(errors))


def router_node(state: AgentState) -> dict:
    t = state["task"].lower()
    if any(k in t for k in ("code", "python", "java", "dsa", "api", "bug", "sql")):
        route: RouteName = "coding"
    elif any(k in t for k in ("exam", "chapter", "syllabus", "study", "notes")):
        route = "study"
    elif any(k in t for k in ("plan", "schedule", "checklist", "roadmap")):
        route = "planning"
    else:
        route = "general"
    return {"route": route}


def _capability_block(state: AgentState) -> str:
    caps = state.get("capabilities") or {}
    disabled = [k for k, enabled in caps.items() if enabled is False]
    web_on = bool(state.get("web_search", True)) and caps.get("web_search", True) is not False
    lines = [
        f"Response language: {state.get('language') or 'English'} (understand mixed-language input naturally).",
        f"Web search: {'enabled' if web_on else 'disabled - do not claim live web browsing'}.",
        f"Memory context: {'enabled' if state.get('memory_enabled', True) else 'disabled - ignore prior session history'}.",
    ]
    if disabled:
        lines.append(f"Disabled capabilities (do not execute or claim active): {', '.join(disabled)}.")
    agent_prefs = state.get("agent_prefs") or {}
    if agent_prefs:
        lines.append(f"User agent preferences: {json.dumps(agent_prefs)}")
    return "\n".join(lines)


def worker_node(state: AgentState) -> dict:
    t0 = time.perf_counter()
    task = state["task"]
    route = state.get("route", "general")
    tier = state.get("tier", "Balanced · gemini-2.5-flash")
    style = state.get("style", "Structured")
    prefs = "" if not state.get("memory_enabled", True) else state.get("preferences", "").strip()
    attachments = state.get("attachments") or []

    cache_key = make_draft_key(task, route, f"{tier}|{style}|{state.get('language','English')}|{prefs}")
    cached = get_cached_draft(cache_key)
    if cached:
        return {
            "draft": cached,
            "sources": ["cache:upstash_redis"],
            "cache_status": "HIT",
            "provider_used": "upstash_redis",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "critique": "Served from cache.",
        }

    context_text, sources = _load_relevant_sources(task)
    prompt = (
        f"{AGENT_PERSONALITY_PROMPT}\n\n"
        f"{_capability_block(state)}\n"
        f"Role: {route} specialist | Style: {style} | Think mode: {bool(state.get('think_mode'))}\n"
    )
    if attachments:
        prompt += f"Attached file names (state clearly if raw bytes are not loaded): {', '.join(attachments)}\n"
    if prefs:
        prompt += f"Context: {prefs}\n"
    if context_text:
        prompt += f"Reference notes:\n{context_text}\n"
    prompt += f"Task: {task}\n"

    draft, provider = _invoke_with_fallback(
        prompt,
        tier=tier,
        prefer_groq=(route == "coding" and tier.startswith("Fast")),
    )
    set_cached_draft(cache_key, draft)
    return {
        "draft": draft,
        "sources": sources,
        "cache_status": "MISS",
        "provider_used": provider,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "critique": "Ready for review.",
    }


def approval_node(state: AgentState) -> dict:
    decision = interrupt(
        {
            "draft": state["draft"],
            "route": state.get("route", "general"),
            "critique": state.get("critique", ""),
        }
    )
    if isinstance(decision, dict):
        approved = bool(decision.get("approved"))
        edited = decision.get("draft")
        return {
            "approved": approved,
            **({"draft": edited.strip()} if isinstance(edited, str) and edited.strip() else {}),
        }
    return {"approved": bool(decision)}


def supervisor_node(state: AgentState) -> dict:
    t0 = time.perf_counter()
    prompt = (
        f"{AGENT_PERSONALITY_PROMPT}\n\n"
        f"{_capability_block(state)}\n"
        "Polish the draft into a clean, final answer with zero filler.\n\n"
        f"Draft:\n{state['draft']}"
    )
    final, provider = _invoke_with_fallback(
        prompt,
        tier=state.get("tier", "Balanced · gemini-2.5-flash"),
    )

    saved_image_path: Optional[str] = state.get("image_path")
    caps = state.get("capabilities") or {}
    task_text = state.get("task", "")

    if caps.get("image_generation", True) and _is_image_prompt(task_text):
        tool_out = generate_image_tool.invoke({"prompt": task_text, "aspect_ratio": "16:9"})
        if isinstance(tool_out, str) and (
            tool_out.startswith(("http://", "https://")) or Path(tool_out).exists()
        ):
            saved_image_path = tool_out
            provider = "generate_image_tool"
            final = f"Generated image for: {task_text}\n\nSaved to `{tool_out}`."
        else:
            saved_image_path = None
            final = tool_out or final
    else:
        saved_image_path = None

    return {
        "final_output": final,
        "image_path": saved_image_path,
        "provider_used": provider,
        "latency_ms": int(state.get("latency_ms", 0)) + int((time.perf_counter() - t0) * 1000),
    }


def rejected_node(state: AgentState) -> dict:
    return {"final_output": f"Draft rejected.\n\n{state['draft']}"}


def build_graph(checkpointer: Optional[BaseCheckpointSaver] = None):
    builder = StateGraph(AgentState)
    builder.add_node("router", router_node)
    builder.add_node("worker", worker_node)
    builder.add_node("approval", approval_node)
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("rejected", rejected_node)
    builder.add_edge(START, "router")
    builder.add_edge("router", "worker")
    builder.add_edge("worker", "approval")
    builder.add_conditional_edges(
        "approval",
        lambda s: "supervisor" if s.get("approved") else "rejected",
        {"supervisor": "supervisor", "rejected": "rejected"},
    )
    builder.add_edge("supervisor", END)
    builder.add_edge("rejected", END)
    return builder.compile(checkpointer=checkpointer)