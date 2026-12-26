import json
import os
import random
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import error as url_error
from urllib import request as url_request

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg_pool import ConnectionPool

from app.auth import send_auth_notification
from app.graph import _invoke_with_fallback, build_graph

load_dotenv()
st.set_page_config(page_title="Agent Orchestrator", layout="wide")

API_BASE_URL = os.environ.get("BACKEND_API_URL", "http://127.0.0.1:8000").rstrip("/")
VIDEO_GEN_API_URL = os.environ.get("VIDEO_GEN_API_URL", "").strip()

SUPPORTED_LANGUAGES = [
    ("en", "English — English"),
    ("ta", "Tamil — தமிழ்"),
    ("ml", "Malayalam — മലയാളം"),
    ("hi", "Hindi — हिन्दी"),
    ("de", "German — Deutsch"),
    ("fr", "French — Français"),
    ("es", "Spanish — Español"),
    ("ko", "Korean — 한국어"),
    ("ja", "Japanese — 日本語"),
    ("zh-CN", "Chinese (Simplified) — 简体中文"),
]

GREETINGS = {
    "hi",
    "hello",
    "hey",
    "vanakkam",
    "namaste",
    "yo",
    "sup",
    "thanks",
    "thank you",
    "thx",
    "ty",
    "ok",
    "okay",
    "what is your name",
}

# ---------- LUCIDE-STYLE INLINE SVG ICONS (FOR STREAMLIT) ----------
LUCIDE_SVGS = {
    "CirclePlus": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M8 12h8"/><path d="M12 8v8"/></svg>',
    "Upload": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/></svg>',
    "FilePlus2": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22h14a2 2 0 0 0 2-2V7l-5-5H6a2 2 0 0 0-2 2v4"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M3 15h6"/><path d="M6 12v6"/></svg>',
    "Image": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>',
    "PanelsTopLeft": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/></svg>',
    "Languages": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/></svg>',
    "FileSearch": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M4.268 21a2 2 0 0 0 1.727 1H18a2 2 0 0 0 2-2V7l-5-5H6a2 2 0 0 0-2 2v3"/><path d="m9 18-1.5-1.5"/><circle cx="5" cy="14" r="3"/></svg>',
    "Lightbulb": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/></svg>',
    "Mic": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>',
    "Camera": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/></svg>',
    "Palette": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="13.5" cy="6.5" r=".5" fill="currentColor"/><circle cx="17.5" cy="10.5" r=".5" fill="currentColor"/><circle cx="8.5" cy="7.5" r=".5" fill="currentColor"/><circle cx="6.5" cy="12.5" r=".5" fill="currentColor"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/></svg>',
    "Plug": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>',
    "Globe": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>',
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lucide_row(icon_name: str, label: str) -> None:
    svg = LUCIDE_SVGS.get(icon_name, LUCIDE_SVGS["CirclePlus"])
    st.markdown(f'<div class="lucide-row">{svg}<span>{label}</span></div>', unsafe_allow_html=True)


def _user_slug(email: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", email.lower()).strip("_") or "guest"


def _user_conversations_file(email: str) -> Path:
    return Path(f"data/conversations_{_user_slug(email)}.json")


def _user_settings_file(email: str) -> Path:
    return Path(f"data/settings_{_user_slug(email)}.json")


def _user_projects_file(email: str) -> Path:
    return Path(f"outputs/projects_{_user_slug(email)}.json")


def _default_settings(email: str = "", name: str = "") -> dict[str, Any]:
    return {
        "account": {
            "fullName": name or email,
            "preferredName": name.split(" ")[0] if name else "",
            "greetByName": True,
            "profession": "",
            "twoFactorEnabled": False,
        },
        "language": "en",
        "billing": {"configured": False, "plan": "Free", "status": "Not configured"},
        "appearance": {
            "theme": "Clean Dark",
            "accent": "blue",
            "density": "comfortable",
            "fontSize": 15,
            "chatTextSize": 15,
            "messageStyle": "rounded",
            "animations": True,
        },
        "agent": {
            "personality": "friendly",
            "responseLength": "balanced",
            "communication": "friendly",
            "creativity": True,
            "memoryEnabled": True,
            "savedPreferences": "",
        },
        "capabilities": {
            "image_generation": False,
            "image_editing": False,
            "video_generation": False,
            "animation_generation": True,
            "voice_conversations": True,
            "web_search": True,
            "file_uploads": True,
            "document_analysis": True,
            "code_execution": False,
            "data_analysis": True,
            "creative_brainstorming": True,
        },
        "notifications": {
            "enabled": True,
            "announcements": True,
            "product_updates": True,
            "usage": True,
            "security": True,
            "email": True,
            "in_app": True,
        },
        "privacy": {
            "historyEnabled": True,
            "memoryEnabled": True,
            "shareTelemetry": False,
        },
        "wellbeing": {
            "usageReminders": False,
            "sessionMinutes": 60,
            "breakReminders": False,
            "quietStart": "22:00",
            "quietEnd": "07:00",
        },
        "plugins": [
            {"id": "3d_studio", "name": "3D Animation Studio", "status": "Connected", "enabled": True},
            {"id": "postgres", "name": "Postgres Inspector", "status": "Not connected", "enabled": False},
            {"id": "redis", "name": "Redis Cache Viewer", "status": "Not connected", "enabled": False},
        ],
        "code": {
            "defaultLang": "python",
            "syntaxHighlight": True,
            "theme": "dark",
            "tabSize": 4,
            "wordWrap": True,
            "fontSize": 14,
            "copyButton": True,
            "executeCode": False,
        },
    }


def _api_request(method: str, path: str, user_email: str, payload: dict[str, Any] | None = None) -> tuple[bool, Any]:
    headers = {
        "X-User-Email": user_email,
        "Content-Type": "application/json",
    }
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = url_request.Request(f"{API_BASE_URL}{path}", data=body, headers=headers, method=method)
    try:
        with url_request.urlopen(req, timeout=2.5) as resp:
            raw = resp.read().decode("utf-8")
            return True, json.loads(raw) if raw else {}
    except (url_error.URLError, TimeoutError, Exception):
        return False, None


def _is_meaningful_message(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").strip().lower())
    if not cleaned or cleaned in GREETINGS:
        return False
    return not (len(cleaned.split()) == 1 and cleaned in {"hi", "hello", "hey", "yo", "ok", "thanks"})


def _generate_chat_title(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    lower = clean.lower()
    if lower.startswith("explain "):
        words = clean[8:].strip().rstrip("?.!").split()[:5]
        return f"Learn {' '.join(w.capitalize() for w in words)}" if words else "New Chat"
    if lower.startswith(("what is ", "what are ")):
        topic = re.sub(r"^(what is|what are)\s+", "", clean, flags=re.I).strip().rstrip("?.!")
        words = topic.split()[:4]
        return f"{' '.join(w.capitalize() for w in words)} Explained" if words else "New Chat"
    if lower.startswith(("give me ", "suggest ", "ideas for ")):
        topic = re.sub(r"^(give me|suggest|ideas for)\s+", "", clean, flags=re.I).strip().rstrip("?.!")
        words = topic.split()[:5]
        return " ".join(w.capitalize() for w in words) if words else "New Chat"
    words = [w.strip("?.!,") for w in clean.split() if w.strip("?.!,")][:6]
    return " ".join(w.capitalize() for w in words) if words else "New Chat"


def _sort_conversations(convos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        convos,
        key=lambda x: (1 if x.get("pinned") else 0, x.get("updated_at", "")),
        reverse=True,
    )


def _load_conversations_for(email: str) -> list[dict[str, Any]]:
    ok, data = _api_request("GET", "/api/conversations", email)
    convos: list[dict[str, Any]] = []
    if ok and isinstance(data, dict) and isinstance(data.get("conversations"), list):
        convos = data["conversations"]
    else:
        path = _user_conversations_file(email)
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    convos = raw
            except Exception:
                convos = []

    by_id: dict[str, dict[str, Any]] = {}
    for c in convos:
        cid = str(c.get("id") or uuid.uuid4())
        c["id"] = cid
        c.setdefault("title", "New Chat")
        c.setdefault("title_locked", False)
        c.setdefault("pinned", False)
        c.setdefault("messages", [])
        c.setdefault("created_at", _now_iso())
        c.setdefault("updated_at", c["created_at"])
        by_id[cid] = c
    return _sort_conversations(list(by_id.values()))


def _save_conversations_local(email: str, convos: list[dict[str, Any]]) -> None:
    path = _user_conversations_file(email)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(convos[-60:], indent=2, ensure_ascii=False), encoding="utf-8")


def _upsert_conversation(
    email: str,
    convo_id: str,
    messages: list[dict[str, str]],
    manual_title: str | None = None,
) -> list[dict[str, Any]]:
    convos = _load_conversations_for(email)
    now = _now_iso()
    existing = next((c for c in convos if c["id"] == convo_id), None)

    first_meaningful = next(
        (m.get("content", "") for m in messages if m.get("role") == "user" and _is_meaningful_message(m.get("content", ""))),
        None,
    )

    if existing:
        existing["messages"] = messages
        existing["updated_at"] = now
        if manual_title:
            existing["title"] = manual_title.strip()
            existing["title_locked"] = True
        elif not existing.get("title_locked") and first_meaningful:
            existing["title"] = _generate_chat_title(first_meaningful)
            existing["title_locked"] = True
        record = existing
    else:
        title = (
            manual_title.strip()
            if manual_title
            else (_generate_chat_title(first_meaningful) if first_meaningful else "New Chat")
        )
        record = {
            "id": convo_id,
            "title": title,
            "title_locked": bool(manual_title or first_meaningful),
            "pinned": False,
            "messages": messages,
            "created_at": now,
            "updated_at": now,
        }
        convos.append(record)

    _api_request(
        "POST",
        "/api/conversations",
        email,
        {
            "id": record["id"],
            "title": record["title"],
            "pinned": bool(record.get("pinned", False)),
            "messages": [
                {"role": m.get("role", "user"), "content": m.get("content", ""), "created_at": now}
                for m in messages
            ],
        },
    )
    convos = _sort_conversations(convos)
    _save_conversations_local(email, convos)
    return convos


def _toggle_pin_conversation(email: str, convo_id: str) -> list[dict[str, Any]]:
    convos = _load_conversations_for(email)
    target_pinned = False
    for c in convos:
        if c["id"] == convo_id:
            target_pinned = not bool(c.get("pinned", False))
            c["pinned"] = target_pinned
            c["updated_at"] = _now_iso()
    _api_request("PATCH", f"/api/conversations/{convo_id}", email, {"pinned": target_pinned})
    convos = _sort_conversations(convos)
    _save_conversations_local(email, convos)
    return convos


def _rename_conversation(email: str, convo_id: str, new_title: str) -> list[dict[str, Any]]:
    clean_title = new_title.strip() or "New Chat"
    _api_request("PATCH", f"/api/conversations/{convo_id}", email, {"title": clean_title})
    convos = _load_conversations_for(email)
    for c in convos:
        if c["id"] == convo_id:
            c["title"] = clean_title
            c["title_locked"] = True
            c["updated_at"] = _now_iso()
    convos = _sort_conversations(convos)
    _save_conversations_local(email, convos)
    return convos


def _delete_conversation(email: str, convo_id: str) -> list[dict[str, Any]]:
    _api_request("DELETE", f"/api/conversations/{convo_id}", email)
    convos = _sort_conversations([c for c in _load_conversations_for(email) if c["id"] != convo_id])
    _save_conversations_local(email, convos)
    return convos


def _clear_conversations(email: str) -> None:
    _api_request("DELETE", "/api/conversations", email)
    _save_conversations_local(email, [])


def _load_settings_for(email: str, name: str = "") -> dict[str, Any]:
    defaults = _default_settings(email, name)
    ok, data = _api_request("GET", "/api/settings", email)
    loaded = data if (ok and isinstance(data, dict)) else {}
    if not loaded:
        path = _user_settings_file(email)
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                loaded = {}

    merged = defaults.copy()
    for section in (
        "account",
        "billing",
        "appearance",
        "agent",
        "capabilities",
        "notifications",
        "privacy",
        "wellbeing",
        "code",
    ):
        if isinstance(loaded.get(section), dict):
            merged[section] = {**defaults[section], **loaded[section]}
    if isinstance(loaded.get("language"), str):
        merged["language"] = loaded["language"]
    if isinstance(loaded.get("plugins"), list):
        merged["plugins"] = loaded["plugins"]
    return merged


def _save_settings_for(email: str, settings_obj: dict[str, Any]) -> bool:
    path = _user_settings_file(email)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    ok, _ = _api_request("PUT", "/api/settings", email, settings_obj)
    return ok


def _load_projects_for(email: str) -> list[dict]:
    path = _user_projects_file(email)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def _save_projects_for(email: str, projects: list[dict]) -> None:
    path = _user_projects_file(email)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(projects, indent=2), encoding="utf-8")


def _apply_design_system(theme_name: str, accent: str = "blue", font_size: int = 15) -> None:
    accents = {
        "blue": "#38bdf8",
        "purple": "#a78bfa",
        "green": "#34d399",
        "orange": "#fb923c",
        "rose": "#fb7185",
    }
    accent_hex = accents.get(accent, "#38bdf8")
    themes = {
        "Clean Dark": {
            "bg": "#121212",
            "surface": "#1c1c1e",
            "text": "#f3f4f6",
            "muted": "#9ca3af",
            "border": "#2e2e32",
        },
        "Minimal Light": {
            "bg": "#f8fafc",
            "surface": "#ffffff",
            "text": "#0f172a",
            "muted": "#475569",
            "border": "#cbd5e1",
        },
        "High Contrast": {
            "bg": "#000000",
            "surface": "#0b0b0b",
            "text": "#ffffff",
            "muted": "#fde047",
            "border": "#ffffff",
        },
    }
    t = themes.get(theme_name, themes["Clean Dark"])
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {t["bg"]};
            color: {t["text"]};
            font-size: {font_size}px;
        }}
        [data-testid="stSidebar"] {{
            background-color: {t["surface"]};
            border-right: 1px solid {t["border"]};
        }}
        [data-testid="stPopoverBody"] {{
            min-width: 300px;
            max-height: 75vh;
            overflow-y: auto;
            background-color: {t["surface"]};
            border: 1px solid {t["border"]};
        }}
        .lucide-row {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.88rem;
            font-weight: 500;
            color: {t["text"]};
            margin: 6px 0 3px 0;
        }}
        .lucide-row svg {{
            flex-shrink: 0;
            color: {accent_hex};
        }}
        .menu-section-title {{
            font-weight: 600;
            font-size: 0.8rem;
            color: {t["muted"]};
            letter-spacing: 0.04em;
            text-transform: uppercase;
            margin: 4px 0 6px 0;
        }}
        .history-header-bar {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.82rem;
            font-weight: 600;
            color: {t["muted"]};
            margin: 4px 0 6px 0;
            padding: 0 2px;
        }}
        .history-scroll {{
            max-height: 340px;
            overflow-y: auto;
            padding-right: 4px;
        }}
        .history-scroll [data-testid="stButton"] > button {{
            text-align: left;
            justify-content: flex-start;
            border-radius: 10px;
            border: 1px solid transparent;
            background: transparent;
            padding: 0.42rem 0.65rem;
            font-weight: 400;
        }}
        .history-scroll [data-testid="stButton"] > button:hover {{
            background: rgba(255, 255, 255, 0.06);
            border-color: {t["border"]};
        }}
        .history-active-wrap [data-testid="stButton"] > button {{
            background: rgba(255, 255, 255, 0.10) !important;
            border-color: {t["border"]} !important;
            font-weight: 600 !important;
        }}
        .project-empty-card {{
            border: 1px solid {t["border"]};
            background-color: {t["surface"]};
            border-radius: 14px;
            padding: 36px 24px;
            text-align: center;
            margin-top: 12px;
        }}
        .project-empty-icon {{
            font-size: 36px;
            line-height: 1.2;
            margin-bottom: 10px;
            color: {accent_hex};
        }}
        .project-muted {{
            color: {t["muted"]};
            font-size: 0.95rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------- 3D ANIMATION HELPERS (PROMPT PARSING + THREE.JS + BLENDER/API MP4) ----------
# ---------- UNIVERSAL PROMPT-DRIVEN 3D + VIDEO HELPERS ----------
_COLOR_WORDS = {
    "cream": "#f5e6cc",
    "gold": "#fbbf24",
    "golden": "#fbbf24",
    "pink": "#f472b6",
    "rose": "#fb7185",
    "emerald": "#34d399",
    "green": "#22c55e",
    "purple": "#a78bfa",
    "violet": "#8b5cf6",
    "orange": "#fb923c",
    "red": "#ef4444",
    "cyan": "#22d3ee",
    "blue": "#38bdf8",
    "white": "#f8fafc",
    "silver": "#cbd5e1",
    "neon": "#22d3ee",
    "sunset": "#fb7185",
    "ocean": "#0ea5e9",
}


def _parse_animation_prompt(prompt: str, fallback_accent: str = "#38bdf8") -> dict[str, Any]:
    text = (prompt or "").strip()
    lower = text.lower()

    # 1. Extract color tint from anywhere in the prompt
    color_hex = fallback_accent
    for word, hex_val in _COLOR_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", lower):
            color_hex = hex_val
            break

    # 2. Detect composition / layout for arbitrary subjects
    if any(k in lower for k in ("couple", "pair", "two people", "duet", "lovers", "friends together", "side by side")):
        layout = "duo"
    elif any(k in lower for k in ("crowd", "city", "swarm", "flock", "galaxy", "constellation", "army", "forest")):
        layout = "cluster"
    elif any(k in lower for k in ("solar system", "planets", "saturn", "orbiting", "rings", "moon and")):
        layout = "system"
    elif any(k in lower for k in ("wave", "ocean", "sea", "water", "river", "ripple", "terrain", "mountain", "landscape")):
        layout = "wave"
    elif any(k in lower for k in ("room", "stage", "tunnel", "corridor", "portal", "arch")):
        layout = "stage"
    elif any(k in lower for k in ("kitten", "cat", "puppy", "dog", "character", "person", "man", "woman", "robot", "mascot", "creature")):
        layout = "character"
    elif any(k in lower for k in ("sphere", "orb", "ball", "globe", "earth", "sun")):
        layout = "sphere"
    elif any(k in lower for k in ("cube", "box", "block", "building", "tower")):
        layout = "cube"
    elif any(k in lower for k in ("cone", "pyramid", "rocket", "crystal", "spire")):
        layout = "cone"
    else:
        layout = "sculpt"

    # 3. Detect motion style
    if any(k in lower for k in ("bounce", "hop", "jump", "skip", "playful")):
        motion = "bounce"
    elif any(k in lower for k in ("wave", "ripple", "flow", "breathe", "float", "drift")):
        motion = "wave"
    elif any(k in lower for k in ("orbit", "revolve", "circle", "around")):
        motion = "orbit"
    elif any(k in lower for k in ("zoom", "dolly", "push in", "flythrough", "cinematic")):
        motion = "dolly"
    else:
        motion = "spin"

    # 4. Detect mood / lighting
    if any(k in lower for k in ("cyber", "neon", "synth", "matrix", "wireframe")):
        mood = "cyber"
    elif any(k in lower for k in ("romantic", "warm", "sunset", "golden hour", "candle", "love")):
        mood = "warm"
    elif any(k in lower for k in ("horror", "dark", "noir", "fog", "eerie")):
        mood = "noir"
    else:
        mood = "cinematic"

    # 5. Deterministic seed so different prompts produce distinct variations
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(lower)) % 100000
    has_scarf = any(k in lower for k in ("scarf", "collar", "ribbon", "cape"))

    return {
        "prompt": text,
        "layout": layout,
        "shape": layout,  # keeps backward compatibility with HUD/captions
        "motion": motion,
        "mood": mood,
        "color_hex": color_hex,
        "has_scarf": has_scarf,
        "seed": seed,
    }


def _find_blender_executable() -> str | None:
    env_path = os.environ.get("BLENDER_PATH", "").strip()
    if env_path and Path(env_path).exists():
        return env_path
    found = shutil.which("blender")
    if found:
        return found
    for candidate in (
        r"D:\Blender\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def _build_threejs_animation_html(prompt: str, preset: str, speed: float, accent_hex: str) -> str:
    spec = _parse_animation_prompt(prompt, fallback_accent=accent_hex)
    hud_text = f"{spec['layout']} · {spec['motion']} · {spec['mood']} · {preset}"
    safe_prompt = json.dumps(prompt or "Cinematic 3D Scene")
    safe_hud = json.dumps(hud_text)
    preset_mode = json.dumps(preset)
    scene_spec_json = json.dumps(spec)
    accent_int = int(spec["color_hex"].lstrip("#"), 16)
    return f"""
    <!doctype html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        html, body {{ margin: 0; padding: 0; overflow: hidden; background: #07090f; color: #e5e7eb; font-family: sans-serif; }}
        #hud {{
          position: fixed; top: 12px; left: 12px; z-index: 10; max-width: 85%;
          background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(255,255,255,0.16);
          padding: 8px 12px; border-radius: 10px; font-size: 12px; backdrop-filter: blur(6px);
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
        }}
      </style>
    </head>
    <body>
      <div id="hud">Preview · {hud_text} · Drag to orbit</div>
      <script type="module">
        import * as THREE from 'https://unpkg.com/three@0.160.0/build/three.module.js';

        const spec = {scene_spec_json};
        const scene = new THREE.Scene();
        const fogColor = spec.mood === 'warm' ? 0x1a0d14 : spec.mood === 'noir' ? 0x050507 : 0x07090f;
        scene.background = new THREE.Color(fogColor);
        scene.fog = new THREE.FogExp2(fogColor, 0.035);

        const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 0.1, 120);
        camera.position.set(0, 1.8, 6.8);

        const renderer = new THREE.WebGLRenderer({{ antialias: true, powerPreference: 'high-performance' }});
        renderer.setSize(window.innerWidth, window.innerHeight);
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.25;
        document.body.appendChild(renderer.domElement);

        const keyLight = new THREE.DirectionalLight(spec.mood === 'warm' ? 0xffedd5 : 0xffffff, 2.5);
        keyLight.position.set(5, 7, 5);
        scene.add(keyLight);

        const rimLight = new THREE.PointLight({accent_int}, 20, 30);
        rimLight.position.set(-4, 2, 4);
        scene.add(rimLight);
        scene.add(new THREE.AmbientLight(0x475569, 1.3));

        const primaryColor = new THREE.Color(spec.color_hex);
        const secondaryColor = primaryColor.clone().offsetHSL(0.12, 0.15, 0.05);
        const isWire = {preset_mode} === 'Wireframe Cyber' || spec.mood === 'cyber';

        const matMain = new THREE.MeshStandardMaterial({{
          color: primaryColor,
          metalness: spec.layout === 'character' || spec.layout === 'duo' ? 0.15 : 0.65,
          roughness: spec.layout === 'character' || spec.layout === 'duo' ? 0.55 : 0.25,
          wireframe: isWire
        }});
        const matAlt = new THREE.MeshStandardMaterial({{
          color: secondaryColor,
          metalness: 0.35,
          roughness: 0.4,
          wireframe: isWire
        }});

        function makeFigure(matA, matB, withScarf) {{
          const fig = new THREE.Group();
          const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.45, 0.85, 8, 16), matA);
          body.position.y = 0.2;
          fig.add(body);
          const head = new THREE.Mesh(new THREE.SphereGeometry(0.42, 24, 24), matB);
          head.position.y = 1.15;
          fig.add(head);
          if (withScarf) {{
            const scarf = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.1, 12, 28), matB);
            scarf.rotation.x = Math.PI / 2;
            scarf.position.y = 0.72;
            fig.add(scarf);
          }}
          return fig;
        }}

        const group = new THREE.Group();
        let hero;

        if (spec.layout === 'duo') {{
          const duo = new THREE.Group();
          const left = makeFigure(matMain, matAlt, spec.has_scarf);
          left.position.set(-1.05, -0.4, 0);
          const right = makeFigure(matAlt, matMain, spec.has_scarf);
          right.position.set(1.05, -0.4, 0);
          const heart = new THREE.Mesh(new THREE.OctahedronGeometry(0.32, 1), new THREE.MeshBasicMaterial({{ color: 0xfb7185 }}));
          heart.position.set(0, 1.35, 0.3);
          duo.add(left, right, heart);
          hero = duo;
        }} else if (spec.layout === 'character') {{
          hero = makeFigure(matMain, matAlt, spec.has_scarf);
          hero.position.y = -0.35;
        }} else if (spec.layout === 'cluster' || spec.layout === 'system') {{
          const sys = new THREE.Group();
          const core = new THREE.Mesh(new THREE.IcosahedronGeometry(1.1, 2), matMain);
          sys.add(core);
          for (let i = 0; i < 14; i++) {{
            const angle = (i / 14) * Math.PI * 2;
            const node = new THREE.Mesh(new THREE.SphereGeometry(0.18 + (i % 3) * 0.08, 16, 16), i % 2 ? matAlt : matMain);
            const r = spec.layout === 'system' ? 2.1 + (i % 3) * 0.55 : 1.7 + Math.sin(i * 2.1) * 0.6;
            node.position.set(Math.cos(angle) * r, Math.sin(i * 1.7) * 0.9, Math.sin(angle) * r);
            sys.add(node);
          }}
          hero = sys;
        }} else if (spec.layout === 'wave') {{
          hero = new THREE.Mesh(new THREE.PlaneGeometry(6.2, 4.0, 56, 36), matMain);
          hero.rotation.x = -Math.PI / 3.2;
        }} else if (spec.layout === 'stage') {{
          const stage = new THREE.Group();
          for (let i = 0; i < 6; i++) {{
            const ring = new THREE.Mesh(new THREE.TorusGeometry(1.2 + i * 0.35, 0.04, 12, 64), i % 2 ? matMain : matAlt);
            ring.position.z = -i * 1.1;
            stage.add(ring);
          }}
          hero = stage;
        }} else if (spec.layout === 'sphere') {{
          hero = new THREE.Mesh(new THREE.SphereGeometry(1.45, 48, 48), matMain);
        }} else if (spec.layout === 'cube') {{
          hero = new THREE.Mesh(new THREE.BoxGeometry(2.0, 2.0, 2.0), matMain);
        }} else if (spec.layout === 'cone') {{
          hero = new THREE.Mesh(new THREE.ConeGeometry(1.35, 2.5, 32), matMain);
        }} else {{
          hero = new THREE.Mesh(new THREE.TorusKnotGeometry(1.15, 0.34, 220, 32), matMain);
        }}
        group.add(hero);

        const halo = new THREE.Mesh(
          new THREE.TorusGeometry(2.4, 0.03, 16, 120),
          new THREE.MeshBasicMaterial({{ color: primaryColor, transparent: true, opacity: 0.4 }})
        );
        halo.rotation.x = Math.PI / 3;
        group.add(halo);

        let rng = (spec.seed % 2147483647) || 1;
        const nextRand = () => (rng = (rng * 16807) % 2147483647) / 2147483647;
        const count = 800;
        const positions = new Float32Array(count * 3);
        for (let i = 0; i < count * 3; i++) positions[i] = (nextRand() - 0.5) * 16;
        const particlesGeo = new THREE.BufferGeometry();
        particlesGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
        const particles = new THREE.Points(
          particlesGeo,
          new THREE.PointsMaterial({{ color: primaryColor, size: 0.045, transparent: true, opacity: 0.72 }})
        );
        scene.add(particles);
        scene.add(group);

        let isDragging = false, prevX = 0, prevY = 0, rotY = 0, rotX = 0;
        renderer.domElement.addEventListener('pointerdown', (e) => {{ isDragging = true; prevX = e.clientX; prevY = e.clientY; }});
        window.addEventListener('pointerup', () => {{ isDragging = false; }});
        window.addEventListener('pointermove', (e) => {{
          if (!isDragging) return;
          rotY += (e.clientX - prevX) * 0.008;
          rotX += (e.clientY - prevY) * 0.008;
          prevX = e.clientX; prevY = e.clientY;
        }});

        const clock = new THREE.Clock();
        const speed = {speed};
        function animate() {{
          requestAnimationFrame(animate);
          const t = clock.getElapsedTime() * speed;
          if (spec.motion === 'bounce') {{
            hero.position.y = Math.abs(Math.sin(t * 2.2)) * 0.9 - 0.35;
            hero.rotation.y = t * 0.5 + rotY;
          }} else if (spec.motion === 'wave') {{
            hero.position.y = Math.sin(t * 1.5) * 0.35;
            hero.rotation.z = Math.sin(t * 1.1) * 0.12;
          }} else if (spec.motion === 'orbit') {{
            hero.position.x = Math.cos(t * 1.0) * 0.7;
            hero.position.z = Math.sin(t * 1.0) * 0.7;
            hero.rotation.y = t * 0.9 + rotY;
          }} else if (spec.motion === 'dolly') {{
            camera.position.z = 6.8 - Math.sin(t * 0.7) * 1.8;
            hero.rotation.y = t * 0.35 + rotY;
          }} else {{
            hero.rotation.x = t * 0.35 + rotX;
            hero.rotation.y = t * 0.6 + rotY;
          }}
          halo.rotation.z = -t * 0.3;
          particles.rotation.y = t * 0.05;
          camera.position.x = Math.sin(t * 0.22) * 0.9;
          camera.lookAt(0, 0.35, 0);
          renderer.render(scene, camera);
        }}
        animate();

        window.addEventListener('resize', () => {{
          camera.aspect = window.innerWidth / window.innerHeight;
          camera.updateProjectionMatrix();
          renderer.setSize(window.innerWidth, window.innerHeight);
        }});
        console.log('3D scene prompt:', {safe_prompt}, 'hud:', {safe_hud});
      </script>
    </body>
    </html>
    """


def _build_blender_script(prompt: str, output_mp4_path: str, fps: int = 24, frames: int = 72) -> str:
    spec = _parse_animation_prompt(prompt)
    safe_comment = prompt.replace('"', "'")
    safe_mp4 = output_mp4_path.replace("\\", "/")

    if spec["layout"] == "duo":
        shape_code = """
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=(-1.05, 0, 1.15))
left_fig = bpy.context.active_object
left_fig.name = "Hero_Left"

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, location=(1.05, 0, 1.15))
right_fig = bpy.context.active_object
right_fig.name = "Hero_Right"

bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 1.15))
hero = bpy.context.active_object
hero.name = "Hero_3D_Subject"
left_fig.parent = hero
right_fig.parent = hero
"""
    else:
        primitive = {
            "sphere": "bpy.ops.mesh.primitive_uv_sphere_add(radius=1.35, location=(0, 0, 1.2))",
            "cube": "bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 1.2))",
            "cone": "bpy.ops.mesh.primitive_cone_add(radius1=1.3, depth=2.3, location=(0, 0, 1.2))",
            "wave": "bpy.ops.mesh.primitive_grid_add(x_subdivisions=32, y_subdivisions=32, size=4.5, location=(0, 0, 1.0))",
            "character": "bpy.ops.mesh.primitive_uv_sphere_add(radius=1.15, location=(0, 0, 1.2))",
            "cluster": "bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.2, location=(0, 0, 1.2))",
            "system": "bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.1, location=(0, 0, 1.2))",
            "stage": "bpy.ops.mesh.primitive_torus_add(major_radius=1.6, minor_radius=0.12, location=(0, 0, 1.2))",
        }.get(spec["layout"], "bpy.ops.mesh.primitive_torus_add(major_radius=1.35, minor_radius=0.35, location=(0, 0, 1.2))")
        shape_code = f"""
{primitive}
hero = bpy.context.active_object
hero.name = "Hero_3D_Subject"
"""

    return f'''import bpy
import math

bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.fps = {fps}
scene.frame_start = 1
scene.frame_end = {frames}

# Prompt: {safe_comment} | layout={spec["layout"]} | motion={spec["motion"]} | mood={spec["mood"]}
{shape_code}

bpy.ops.object.camera_add(location=(0, -6.4, 2.5))
cam = bpy.context.active_object
scene.camera = cam
constraint = cam.constraints.new(type='TRACK_TO')
constraint.target = hero
constraint.track_axis = 'TRACK_NEGATIVE_Z'
constraint.up_axis = 'UP_Y'

bpy.ops.object.light_add(type='AREA', location=(4, -4, 6))
key = bpy.context.active_object
key.data.energy = 1400

for f in range(1, {frames} + 1, 6):
    t = (f / {frames}) * math.tau
    if "{spec["motion"]}" == "bounce":
        hero.location.z = 1.1 + abs(math.sin(t * 2.0)) * 1.1
        hero.rotation_euler = (0, 0, t * 0.5)
    elif "{spec["motion"]}" == "dolly":
        cam.location.y = -6.4 + math.sin(t) * 1.6
        hero.rotation_euler = (0, 0, t * 0.35)
    else:
        hero.rotation_euler = (0, 0, t)
    hero.keyframe_insert(data_path="location", frame=f)
    hero.keyframe_insert(data_path="rotation_euler", frame=f)
    cam.keyframe_insert(data_path="location", frame=f)

scene.render.filepath = "{safe_mp4}"
img_settings = scene.render.image_settings
fmt_prop = img_settings.bl_rna.properties.get("file_format")
supported_fmts = [i.identifier for i in fmt_prop.enum_items] if fmt_prop else []

if hasattr(img_settings, "media_type"):
    img_settings.media_type = 'VIDEO'
    if hasattr(scene.render, "ffmpeg"):
        scene.render.ffmpeg.format = 'MPEG4'
        scene.render.ffmpeg.codec = 'H264'
        scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    bpy.ops.render.render(animation=True)
elif "FFMPEG" in supported_fmts:
    img_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    bpy.ops.render.render(animation=True)
else:
    img_settings.file_format = 'PNG'
    bpy.ops.render.render(animation=True)
'''


def _generate_video_via_api(prompt: str, preset: str, speed: float, accent: str) -> bytes | None:
    if not VIDEO_GEN_API_URL:
        return None
    payload = json.dumps(
        {"prompt": prompt, "preset": preset, "speed": speed, "accent": accent}
    ).encode("utf-8")
    req = url_request.Request(
        VIDEO_GEN_API_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with url_request.urlopen(req, timeout=180) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        raw = resp.read()
        if "video/" in ctype or raw[:4] == b"\x00\x00\x00\x18" or b"ftyp" in raw[:16]:
            return raw
        data = json.loads(raw.decode("utf-8"))
        video_url = data.get("video_url") or data.get("url")
        if video_url:
            with url_request.urlopen(video_url, timeout=180) as vresp:
                return vresp.read()
    return None


RAW_TASK_IDEAS = [
    "Draft a 7-day launch checklist for a FastAPI + React app",
    "Make a 2-week revision plan for DSA trees, graphs, and DP",
    "Build a FastAPI search endpoint with Redis caching",
    "Create a Postgres migration and rollback runbook",
    "Design a microservices monitoring setup with alerts",
    "Review my API auth flow for edge cases and rate limits",
    "Break down a system design answer for a URL shortener",
    "Plan a clean refactor for a slow SQL query",
    "A new thought could change everything.",
    "Enter with a question. Leave with clarity.",
    "The possibilities are still loading.",
    "One thought away from something brilliant.",
    "Curiosity has a new destination.",
    "Let's see where your thoughts take us.",
    "Your imagination has entered the chat.",
    "Think. Ask. Discover.",
    "Ideas live here.",
    "Start somewhere extraordinary.",
    "Make your curiosity count.",
    "Beyond the ordinary.",
    "What's your next move?",
    "Think without limits.",
    "Plot twist: You have a great idea.",
    "Let's make your brainwaves useful.",
    "Questions welcome. Boring answers aren't.",
    "A blank space full of possibilities.",
    "Hmm... what are we figuring out?",
    "Your curiosity called. I answered.",
    "Where thoughts become possibilities.",
    "The space between curious and creative.",
    "Every great thing starts with a thought.",
    "A quieter space for bigger ideas.",
    "Your mind. Your next masterpiece.",
    "Less searching. More discovering.",
    "A blank space. Endless possibilities.",
    "Something interesting starts with you.",
    "Let's make your next thought count.",
    "The floor is yours.",
    "What are we making possible today?",
    "Beyond the obvious.",
    "Enter your thinking space.",
    "A smarter way to explore.",
    "Your imagination, amplified.",
    "Discover what comes next.",
    "One question. Endless directions.",
    "A space for what's possible.",
    "Think without boundaries.",
    "What's cooking in your brain?",
    "Got a thought to unpack?",
    "Tell me where we're going.",
    "What are we figuring out?",
    "Throw an idea my way.",
    "What caught your curiosity?",
    "Let's untangle something.",
    "Not all answers start with a question.",
    "Make room for better ideas.",
    "Your mind called. Let's get started.",
    "Start with a thought, see where it goes.",
    "There's always another way to think.",
]
TASK_IDEAS = list(dict.fromkeys(item.rstrip(",").strip() for item in RAW_TASK_IDEAS))


def _pick_next_idea(previous: str = "") -> str:
    pool = [x for x in TASK_IDEAS if x != previous] or TASK_IDEAS
    return random.choice(pool)


def _slugify_task(text: str, max_len: int = 36) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return (slug[:max_len].rstrip("_")) or "agent_output"


def _split_options(text: str) -> dict[str, str]:
    if not text.strip():
        return {}
    pattern = re.compile(
        r"(?im)^(?:#{1,4}\s*|\*{0,2})?(?:option|layout)\s*([123])\s*[:\-–—]?\s*([^\n*]*)\*{0,2}\s*$"
    )
    matches = list(pattern.finditer(text))
    if len(matches) < 2:
        return {"Option 1": text.strip()}
    options: dict[str, str] = {}
    seen: set[str] = set()
    for i, match in enumerate(matches):
        num = match.group(1)
        if num in seen:
            continue
        seen.add(num)
        title = match.group(2).strip()
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        label = f"Option {num}" + (f" · {title}" if title else "")
        options[label] = text[start:end].strip()
    return options or {"Option 1": text.strip()}


def _is_greeting_or_thanks(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").strip().lower())
    return cleaned in {"hi", "hello", "hey", "vanakkam", "thanks", "thank you", "thx", "ty"}


def _greeting_reply(text: str, preferred_name: str = "", greet_by_name: bool = False) -> str:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").strip().lower())
    suffix = f", {preferred_name}" if (greet_by_name and preferred_name) else ""
    if cleaned in {"thanks", "thank you", "thx", "ty"}:
        return f"You're welcome{suffix}! What can I help you with next?"
    if cleaned == "vanakkam":
        return f"Vanakkam{suffix}! How can I help you today?"
    return f"Hi{suffix}! How can I help you today?"


def _is_simple_prompt(text: str) -> bool:
    t = text.strip().lower()
    simple_starts = ("hi", "hello", "hey", "vanakkam", "translate", "define", "what is")
    return len(t) < 90 and (t.startswith(simple_starts) or len(t.split()) <= 4)


def render_projects_view(user_email: str) -> None:
    st.session_state.setdefault("projects", [])
    st.session_state.setdefault("show_new_project", False)
    st.session_state.setdefault("active_project_instructions", "")

    header_left, search_col, sort_col, btn_col = st.columns([3.2, 2.2, 1.3, 1.8], vertical_alignment="center")
    with header_left:
        st.markdown("## Projects")
    with search_col:
        query = st.text_input("Search projects", placeholder="Search projects...", label_visibility="collapsed", key="proj_search")
    with sort_col:
        sort_by = st.selectbox("Sort projects", ["Newest", "Name (A–Z)"], label_visibility="collapsed", key="proj_sort")
    with btn_col:
        if st.button("New project", type="primary", use_container_width=True, key="proj_top_new"):
            st.session_state.show_new_project = True

    if st.session_state.show_new_project:
        with st.form("new_project_form", clear_on_submit=True):
            st.markdown("### Create a project")
            name = st.text_input("Project name", placeholder="e.g., Backend API")
            instructions = st.text_area("Custom instructions", placeholder="Stack, architecture rules, formatting preferences...", height=110)
            c_save, c_cancel = st.columns(2)
            submitted = c_save.form_submit_button("Create project", type="primary", use_container_width=True)
            cancelled = c_cancel.form_submit_button("Cancel", use_container_width=True)
            if cancelled:
                st.session_state.show_new_project = False
                st.rerun()
            if submitted:
                clean_name = name.strip()
                if not clean_name:
                    st.warning("Please enter a project name.")
                else:
                    existing = next((p for p in st.session_state.projects if p["name"].lower() == clean_name.lower()), None)
                    if existing:
                        existing["instructions"] = instructions.strip()
                    else:
                        st.session_state.projects.append(
                            {
                                "id": str(uuid.uuid4()),
                                "name": clean_name,
                                "instructions": instructions.strip(),
                                "created_at": datetime.now().isoformat(timespec="seconds"),
                            }
                        )
                    _save_projects_for(user_email, st.session_state.projects)
                    st.session_state.project_name = clean_name
                    st.session_state.active_project_instructions = instructions.strip()
                    st.session_state.show_new_project = False
                    st.rerun()

    filtered = [p for p in st.session_state.projects if not query.strip() or query.strip().lower() in p["name"].lower()]
    filtered = sorted(filtered, key=lambda p: p["name"].lower()) if sort_by == "Name (A–Z)" else list(reversed(filtered))

    if not filtered:
        st.markdown(
            """
            <div class="project-empty-card">
                <div class="project-empty-icon">⊞</div>
                <h3 style="margin:0 0 8px 0;">Looking to start a project?</h3>
                <div class="project-muted">Upload materials, set custom instructions, and organize conversations in one space.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _, mid, _ = st.columns([4, 2, 4])
        with mid:
            if st.button("New project", use_container_width=True, key="proj_empty_new"):
                st.session_state.show_new_project = True
                st.rerun()
        return

    for idx, proj in enumerate(filtered):
        with st.container(border=True):
            c_info, c_actions = st.columns([7, 3], vertical_alignment="center")
            with c_info:
                st.markdown(f"**{proj['name']}**")
                st.caption(proj.get("instructions") or "No custom instructions set.")
            with c_actions:
                b1, b2 = st.columns(2)
                if b1.button("Use", key=f"use_proj_{proj.get('id', idx)}", use_container_width=True):
                    st.session_state.project_name = proj["name"]
                    st.session_state.active_project_instructions = proj.get("instructions", "")
                    st.session_state.active_view = "Chat"
                    st.rerun()
                if b2.button("Delete", key=f"del_proj_{proj.get('id', idx)}", use_container_width=True):
                    st.session_state.projects = [
                        p for p in st.session_state.projects if p.get("id") != proj.get("id") and p["name"] != proj["name"]
                    ]
                    _save_projects_for(user_email, st.session_state.projects)
                    if st.session_state.project_name == proj["name"]:
                        st.session_state.project_name = "Default"
                        st.session_state.active_project_instructions = ""
                    st.rerun()


def render_settings_dashboard(user_email: str) -> None:
    s: dict[str, Any] = st.session_state.user_settings
    st.markdown("## Settings")
    st.caption("Persisted per account via backend API + local fallback.")

    search_q = st.text_input("Search settings", placeholder="Search account, language, theme, capabilities, code...", key="settings_search")
    sections = [
        "Account",
        "Billing",
        "Appearance",
        "Your Agent",
        "Capabilities",
        "Notifications",
        "Privacy",
        "Wellbeing",
        "Plugins",
        "Code",
    ]
    if search_q.strip():
        q = search_q.strip().lower()
        keywords = {
            "Account": "profile name security 2fa",
            "Billing": "plan invoice payment subscription",
            "Appearance": "dark light theme accent language",
            "Your Agent": "personality memory tone creativity",
            "Capabilities": "image video voice search upload",
            "Notifications": "alerts email updates",
            "Privacy": "export delete history data",
            "Wellbeing": "breaks quiet session",
            "Plugins": "mcp connector api",
            "Code": "python java tab wrap",
        }
        matches = [sec for sec in sections if q in sec.lower() or q in keywords.get(sec, "")]
        if matches:
            st.session_state.settings_tab = matches[0]

    tab = st.radio(
        "Settings categories",
        sections,
        index=sections.index(st.session_state.settings_tab) if st.session_state.settings_tab in sections else 0,
        horizontal=True,
        label_visibility="collapsed",
    )
    st.session_state.settings_tab = tab
    st.divider()

    if tab == "Account":
        c1, c2 = st.columns(2)
        s["account"]["fullName"] = c1.text_input("Full name", value=s["account"].get("fullName", ""))
        s["account"]["preferredName"] = c2.text_input("Preferred name", value=s["account"].get("preferredName", ""))
        s["account"]["profession"] = st.text_input("Work or profession", value=s["account"].get("profession", ""))
        s["account"]["greetByName"] = st.toggle("Greet me by name", value=bool(s["account"].get("greetByName", True)))
        s["account"]["twoFactorEnabled"] = st.toggle("Two-step verification", value=bool(s["account"].get("twoFactorEnabled", False)))
    elif tab == "Billing":
        st.info("Billing provider is not configured in this environment. No synthetic invoices or charges are displayed.")
    elif tab == "Appearance":
        lang_codes = [code for code, _ in SUPPORTED_LANGUAGES]
        lang_labels = {code: label for code, label in SUPPORTED_LANGUAGES}
        cur_lang = s.get("language", "en")
        chosen_lang = st.selectbox(
            "Language (10 supported)",
            lang_codes,
            index=lang_codes.index(cur_lang) if cur_lang in lang_codes else 0,
            format_func=lambda c: lang_labels.get(c, c),
        )
        s["language"] = chosen_lang
        st.session_state.target_language = chosen_lang
        c1, c2 = st.columns(2)
        themes = ["Clean Dark", "Minimal Light", "High Contrast"]
        s["appearance"]["theme"] = c1.selectbox(
            "Theme",
            themes,
            index=themes.index(s["appearance"].get("theme", "Clean Dark")) if s["appearance"].get("theme") in themes else 0,
        )
        accents = ["blue", "purple", "green", "orange", "rose"]
        s["appearance"]["accent"] = c2.selectbox(
            "Color accent",
            accents,
            index=accents.index(s["appearance"].get("accent", "blue")) if s["appearance"].get("accent") in accents else 0,
        )
        s["appearance"]["fontSize"] = st.slider("Font size", 13, 20, int(s["appearance"].get("fontSize", 15)))
    elif tab == "Your Agent":
        c1, c2 = st.columns(2)
        personas = ["friendly", "professional", "creative", "concise", "detailed", "technical"]
        s["agent"]["personality"] = c1.selectbox(
            "Agent personality",
            personas,
            index=personas.index(s["agent"].get("personality", "friendly")) if s["agent"].get("personality") in personas else 0,
        )
        lengths = ["short", "balanced", "detailed"]
        s["agent"]["responseLength"] = c2.selectbox(
            "Response length",
            lengths,
            index=lengths.index(s["agent"].get("responseLength", "balanced")) if s["agent"].get("responseLength") in lengths else 1,
        )
        s["agent"]["memoryEnabled"] = st.toggle("Enable conversation memory", value=bool(s["agent"].get("memoryEnabled", True)))
        s["agent"]["savedPreferences"] = st.text_area("Custom instructions", value=s["agent"].get("savedPreferences", ""), height=100)
    elif tab == "Capabilities":
        caps = s["capabilities"]
        for key in list(caps.keys()):
            unavailable = key in {"image_generation", "image_editing", "video_generation", "code_execution"}
            label = f"{key.replace('_', ' ').title()} {'(Unavailable — not connected)' if unavailable else ''}"
            caps[key] = st.toggle(label, value=False if unavailable else bool(caps.get(key, False)), disabled=unavailable, key=f"cap_{key}")
        st.session_state.web_search = bool(caps.get("web_search", True))
    elif tab == "Notifications":
        notifs = s["notifications"]
        for key in ["enabled", "announcements", "product_updates", "usage", "security", "email", "in_app"]:
            notifs[key] = st.toggle(key.replace("_", " ").title(), value=bool(notifs.get(key, True)), key=f"notif_{key}")
    elif tab == "Privacy":
        s["privacy"]["historyEnabled"] = st.toggle("Save conversation history", value=bool(s["privacy"].get("historyEnabled", True)))
        s["privacy"]["memoryEnabled"] = st.toggle("Allow memory personalization", value=bool(s["privacy"].get("memoryEnabled", True)))
        export_payload = {
            "user": user_email,
            "exported_at": _now_iso(),
            "settings": s,
            "conversations": st.session_state.conversations,
        }
        st.download_button(
            "Download my data (.json)",
            data=json.dumps(export_payload, indent=2, ensure_ascii=False),
            file_name=f"agent_export_{_user_slug(user_email)}.json",
            mime="application/json",
        )
        if st.button("Clear all conversation history", type="secondary"):
            _clear_conversations(user_email)
            st.session_state.conversations = []
            st.session_state.messages = []
            st.toast("Conversation history cleared.")
            st.rerun()
    elif tab == "Wellbeing":
        s["wellbeing"]["breakReminders"] = st.toggle("Break reminders", value=bool(s["wellbeing"].get("breakReminders", False)))
        s["wellbeing"]["sessionMinutes"] = st.slider("Session reminder (minutes)", 15, 180, int(s["wellbeing"].get("sessionMinutes", 60)))
        c1, c2 = st.columns(2)
        s["wellbeing"]["quietStart"] = c1.text_input("Quiet hours start", value=s["wellbeing"].get("quietStart", "22:00"))
        s["wellbeing"]["quietEnd"] = c2.text_input("Quiet hours end", value=s["wellbeing"].get("quietEnd", "07:00"))
    elif tab == "Plugins":
        for p in s["plugins"]:
            p["enabled"] = st.toggle(f"{p['name']} ({p['status']})", value=bool(p.get("enabled", False)), key=f"plug_{p['id']}")
    elif tab == "Code":
        c1, c2 = st.columns(2)
        langs = ["python", "java", "javascript", "typescript", "c", "cpp"]
        s["code"]["defaultLang"] = c1.selectbox(
            "Default programming language",
            langs,
            index=langs.index(s["code"].get("defaultLang", "python")) if s["code"].get("defaultLang") in langs else 0,
        )
        s["code"]["tabSize"] = c2.number_input("Tab size", min_value=2, max_value=8, value=int(s["code"].get("tabSize", 4)))
        s["code"]["wordWrap"] = st.toggle("Word wrap", value=bool(s["code"].get("wordWrap", True)))
        s["code"]["copyButton"] = st.toggle("Copy code button", value=bool(s["code"].get("copyButton", True)))

    c_save, c_back = st.columns([2, 1])
    if c_save.button("Save settings", type="primary", use_container_width=True):
        synced = _save_settings_for(user_email, s)
        st.toast("Settings saved" + (" to backend." if synced else " locally."))
        st.rerun()
    if c_back.button("Back to Chat", use_container_width=True):
        st.session_state.active_view = "Chat"
        st.rerun()


@st.cache_resource
def get_persisted_graph():
    db_url = (os.environ.get("DATABASE_URL") or "").strip()
    if not db_url:
        return build_graph(), None

    pool = None
    try:
        pool = ConnectionPool(
            conninfo=db_url,
            min_size=0,
            max_size=5,
            open=False,
            timeout=10,
            max_idle=120,
            max_lifetime=900,
            reconnect_timeout=10,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "keepalives": 1,
                "connect_timeout": 8,
            },
        )
        pool.open(wait=True, timeout=10)
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        return build_graph(checkpointer=checkpointer), pool
    except Exception as exc:
        if pool is not None:
            try:
                pool.close()
            except Exception:
                pass
        print(f"[WARN] Postgres checkpointer unavailable, using in-memory graph: {exc}")
        return build_graph(), None

def _is_pg_drop_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        k in msg
        for k in (
            "10053",
            "ssl syscall",
            "connection abort",
            "consuming input failed",
            "server closed the connection",
            "closed the connection",
        )
    )


def _reset_graph_pool() -> None:
    global graph, _pg_pool
    if _pg_pool is not None:
        try:
            _pg_pool.check()
        except Exception:
            pass
    get_persisted_graph.clear()
    graph, _pg_pool = get_persisted_graph()


def _invoke_graph_resilient(payload: dict, config: dict, is_resume: bool = False):
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            target = Command(resume=payload) if is_resume else payload
            return graph.invoke(target, config=config)
        except Exception as exc:
            last_err = exc
            if not _is_pg_drop_error(exc) or attempt == 1:
                raise
            _reset_graph_pool()
    assert last_err is not None
    raise last_err


def _get_state_resilient(config: dict):
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            return graph.get_state(config)
        except Exception as exc:
            last_err = exc
            if not _is_pg_drop_error(exc) or attempt == 1:
                raise
            _reset_graph_pool()
    assert last_err is not None
    raise last_err


# ---------- SESSION STATE DEFAULTS ----------
for k, v in {
    "username": "",
    "login_alert_sent": False,
    "thread_id": str(uuid.uuid4()),
    "paused": False,
    "draft": "",
    "critique": "",
    "route": "",
    "cache_status": "",
    "provider_used": "",
    "latency_ms": 0,
    "final_output": "",
    "status": "",
    "last_task": "",
    "last_idea": "",
    "task_placeholder": "",
    "think_mode": False,
    "web_search": True,
    "project_name": "Default",
    "active_project_instructions": "",
    "projects": [],
    "show_new_project": False,
    "active_view": "Chat",
    "settings_tab": "Account",
    "quick_mode": "",
    "target_language": "en",
    "show_artifacts_drawer": False,
    "show_response_actions": False,
    "plugins": ["3D Animation Studio"],
    "conversations": [],
    "renaming_convo_id": "",
    "user_settings": _default_settings(),
    "messages": [],
    "approval_policy": "Smart (High-stakes only)",
    "anim_prompt": "Hyper-detailed neon torus sculpture orbiting in deep space with volumetric rim light",
    "anim_preset": "Cinematic Sci-Fi",
    "anim_speed": 1.0,
    "anim_accent": "#38bdf8",
    "last_rendered_mp4": "",
    "last_generated_image": "",
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Ensure image generation capability is enabled by default
st.session_state.user_settings.setdefault("capabilities", {}).setdefault("image_generation", True)

if not st.session_state.task_placeholder:
    idea = _pick_next_idea(st.session_state.last_idea)
    st.session_state.task_placeholder = idea
    st.session_state.last_idea = idea

app_cfg = st.session_state.user_settings.get("appearance", {})
_apply_design_system(
    theme_name=app_cfg.get("theme", "Clean Dark"),
    accent=app_cfg.get("accent", "blue"),
    font_size=int(app_cfg.get("fontSize", 15)),
)

# ---------- NATIVE GOOGLE LOGIN GATE ----------
is_logged_in = bool(getattr(st.user, "is_logged_in", False))
if not is_logged_in:
    st.title("Agent Orchestrator")
    st.caption("Sign in with Google to access your workspace, Brainstorm Bar, and history.")
    if "auth" not in st.secrets:
        st.warning("Missing `[auth]` in `.streamlit/secrets.toml`. Check the file path and restart Streamlit.")
        st.stop()
    st.button("Continue with Google", on_click=st.login, type="primary", use_container_width=True)
    st.stop()

user_email = (getattr(st.user, "email", None) or "").strip().lower()
user_name = getattr(st.user, "name", None) or user_email
if not user_email.endswith(("@gmail.com", "@googlemail.com")):
    st.error("Please sign in with a @gmail.com account.")
    st.button("Log out", on_click=st.logout)
    st.stop()

if not st.session_state.login_alert_sent:
    ok_mail, mail_msg = send_auth_notification(user_email, "Google Sign-In")
    st.toast(f"Welcome, {user_name}! {mail_msg}")
    st.session_state.user_settings = _load_settings_for(user_email, user_name)
    st.session_state.target_language = st.session_state.user_settings.get("language", "en")
    st.session_state.web_search = bool(st.session_state.user_settings.get("capabilities", {}).get("web_search", True))
    st.session_state.conversations = _load_conversations_for(user_email)
    st.session_state.projects = _load_projects_for(user_email)
    next_idea = _pick_next_idea(st.session_state.last_idea)
    st.session_state.task_placeholder = next_idea
    st.session_state.last_idea = next_idea
    st.session_state.login_alert_sent = True

st.session_state.username = user_email
graph, _pg_pool = get_persisted_graph()

# ---------- SIDEBAR: ACCOUNT, NAVIGATION, CHATGPT-STYLE HISTORY, SETTINGS ----------
with st.sidebar:
    st.markdown(f"**Signed in as:** `{st.session_state.username}`")
    if st.button("Log out", use_container_width=True):
        st.session_state.login_alert_sent = False
        st.session_state.username = ""
        st.session_state.conversations = []
        st.session_state.projects = []
        st.logout()
    st.divider()
    views = ["Chat", "Projects", "3D Animation Studio", "Settings"]
    st.session_state.active_view = st.radio(
        "Workspace",
        views,
        index=views.index(st.session_state.active_view) if st.session_state.active_view in views else 0,
    )

    st.divider()
    with st.expander("History", expanded=True):
        if st.button("+ New Chat", use_container_width=True, key="sidebar_new_chat"):
            st.session_state.thread_id = str(uuid.uuid4())
            st.session_state.final_output = ""
            st.session_state.messages = []
            st.session_state.paused = False
            st.session_state.draft = ""
            st.session_state.critique = ""
            st.session_state.status = ""
            st.session_state.active_view = "Chat"
            next_idea = _pick_next_idea(st.session_state.last_idea)
            st.session_state.task_placeholder = next_idea
            st.session_state.last_idea = next_idea
            st.rerun()

        st.markdown(
            '<div class="history-header-bar"><span>All</span><span title="Pinned first">📌</span></div>',
            unsafe_allow_html=True,
        )
        show_pinned_only = st.checkbox("Pinned only", value=False, key="hist_pinned_only")

        ordered_convos = _sort_conversations(st.session_state.conversations)
        if show_pinned_only:
            ordered_convos = [c for c in ordered_convos if c.get("pinned")]

        st.markdown('<div class="history-scroll">', unsafe_allow_html=True)
        for convo in ordered_convos[:40]:
            cid = convo["id"]
            title = convo.get("title") or "New Chat"
            is_active = cid == st.session_state.thread_id
            is_pinned = bool(convo.get("pinned", False))

            row_l, row_pin, row_act = st.columns([5.6, 0.9, 1.1], vertical_alignment="center")
            prefix = "● " if is_active else ""
            label = f"{prefix}{title}"
            wrap_cls = "history-active-wrap" if is_active else ""
            with row_l:
                st.markdown(f'<div class="{wrap_cls}">', unsafe_allow_html=True)
                if st.button(label, key=f"convo_open_{cid}", use_container_width=True):
                    st.session_state.thread_id = cid
                    msgs = convo.get("messages") or []
                    st.session_state.messages = msgs
                    last_assistant = next((m.get("content", "") for m in reversed(msgs) if m.get("role") == "assistant"), "")
                    last_user = next((m.get("content", "") for m in reversed(msgs) if m.get("role") == "user"), "")
                    st.session_state.last_task = last_user
                    st.session_state.final_output = last_assistant
                    st.session_state.status = "done" if last_assistant else ""
                    st.session_state.paused = False
                    st.session_state.active_view = "Chat"
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

            with row_pin:
                pin_icon = "📌" if is_pinned else "📍"
                if st.button(pin_icon, key=f"pin_btn_{cid}", help="Pin / Unpin", use_container_width=True):
                    st.session_state.conversations = _toggle_pin_conversation(user_email, cid)
                    st.rerun()

            with row_act:
                with st.popover("▾"):
                    renamed = st.text_input("Rename", value=title, key=f"rename_inp_{cid}")
                    if st.button("Save title", key=f"rename_btn_{cid}", use_container_width=True):
                        st.session_state.conversations = _rename_conversation(user_email, cid, renamed)
                        st.rerun()
                    if st.button("Delete", key=f"del_btn_{cid}", use_container_width=True):
                        st.session_state.conversations = _delete_conversation(user_email, cid)
                        if st.session_state.thread_id == cid:
                            st.session_state.thread_id = str(uuid.uuid4())
                            st.session_state.messages = []
                            st.session_state.final_output = ""
                        st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("Quick Model Controls", expanded=False):
        version_tier = st.selectbox(
            "Version Tier",
            ["Haiku 5.5", "Sonnet 5.6", "Opus 5.6", "Fable 5.2"],
            index=1,
        )
        model_id = st.selectbox(
            "Model",
            ["openai/gpt-oss-20b", "gemini-2.5-flash", "openai/gpt-oss-120b", "gemini-2.5-pro"],
            index=1,
        )
        style = st.selectbox("Behavior Preset", ["Structured", "Direct", "Concise"])
        policies = ["Smart (High-stakes only)", "Never", "Always"]
        st.session_state.approval_policy = st.selectbox(
            "Approval Gate",
            policies,
            index=policies.index(st.session_state.approval_policy)
            if st.session_state.approval_policy in policies
            else 0,
        )

tier = f"{version_tier} · {model_id}"

if st.session_state.active_view == "Projects":
    render_projects_view(st.session_state.username)
    st.stop()

if st.session_state.active_view == "Settings":
    render_settings_dashboard(st.session_state.username)
    st.stop()

if st.session_state.active_view == "3D Animation Studio":
    st.title("3D Animation Studio")
    st.caption("Prompt-driven Three.js preview + Blender CLI / API MP4 video generation.")
    c_p, c_s = st.columns([3, 1])
    with c_p:
        st.session_state.anim_prompt = st.text_input("Scene / Animation Prompt", value=st.session_state.anim_prompt)
    with c_s:
        st.session_state.anim_preset = st.selectbox(
            "Look Preset",
            ["Cinematic Sci-Fi", "Wireframe Cyber"],
            index=0 if st.session_state.anim_preset == "Cinematic Sci-Fi" else 1,
        )
    c_sp, c_col = st.columns([2, 1])
    with c_sp:
        st.session_state.anim_speed = st.slider("Motion Speed", 0.2, 3.0, float(st.session_state.anim_speed), 0.1)
    with c_col:
        st.session_state.anim_accent = st.color_picker("Rim Light Color", value=st.session_state.anim_accent)

    parsed = _parse_animation_prompt(st.session_state.anim_prompt, fallback_accent=st.session_state.anim_accent)
    st.caption(
        f"Parsed scene → Subject: `{parsed['shape']}` · Motion: `{parsed['motion']}` · "
        f"Tint: `{parsed['color_hex']}` · Scarf: `{'yes' if parsed['has_scarf'] else 'no'}`"
    )

    components.html(
        _build_threejs_animation_html(
            st.session_state.anim_prompt,
            st.session_state.anim_preset,
            st.session_state.anim_speed,
            st.session_state.anim_accent,
        ),
        height=440,
    )

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    slug = _slugify_task(st.session_state.anim_prompt)
    mp4_path = out_dir / f"{slug}_3d.mp4"
    blender_exe = _find_blender_executable()
    blender_code = _build_blender_script(st.session_state.anim_prompt, str(mp4_path.resolve()))

    col_gen, col_dl_py = st.columns([2, 1])
    with col_gen:
        if st.button("Generate MP4 Video", type="primary", use_container_width=True, key="gen_3d_mp4"):
            try:
                if VIDEO_GEN_API_URL:
                    with st.spinner("Generating MP4 video via VIDEO_GEN_API_URL..."):
                        video_bytes = _generate_video_via_api(
                            st.session_state.anim_prompt,
                            st.session_state.anim_preset,
                            float(st.session_state.anim_speed),
                            st.session_state.anim_accent,
                        )
                        if video_bytes:
                            mp4_path.write_bytes(video_bytes)
                            st.session_state.last_rendered_mp4 = str(mp4_path)
                            st.toast(f"Saved video to {mp4_path}")
                        else:
                            st.warning("Video API returned no video payload.")
                elif blender_exe:
                    script_path = out_dir / f"{slug}_blender.py"
                    script_path.write_text(blender_code, encoding="utf-8")
                    with st.spinner(f"Rendering MP4 with Blender ({blender_exe})..."):
                        proc = subprocess.run(
                            [blender_exe, "--background", "--python", str(script_path)],
                            capture_output=True,
                            text=True,
                            timeout=300,
                        )
                        if proc.returncode == 0 and mp4_path.exists():
                            st.session_state.last_rendered_mp4 = str(mp4_path)
                            st.toast(f"Rendered {mp4_path}")
                        else:
                            st.error(f"Blender render failed (code {proc.returncode}).")
                            if proc.stderr:
                                st.code(proc.stderr[-1200:])
                else:
                    st.info(
                        "No MP4 renderer configured yet. Set `VIDEO_GEN_API_URL` in `.env` for cloud video generation, "
                        "or install Blender and set `BLENDER_PATH` to render `.mp4` locally. You can still download the `.py` script below."
                    )
            except Exception as exc:
                st.error(f"Video generation error: {exc}")

    with col_dl_py:
        st.download_button(
            "Download Blender Script (.py)",
            data=blender_code,
            file_name=f"{slug}_render.py",
            mime="text/x-python",
            use_container_width=True,
        )

    active_mp4 = Path(st.session_state.last_rendered_mp4) if st.session_state.last_rendered_mp4 else mp4_path
    if active_mp4.exists():
        st.video(str(active_mp4))
        st.download_button(
            "Download MP4 Video",
            data=active_mp4.read_bytes(),
            file_name=active_mp4.name,
            mime="video/mp4",
        )
    st.stop()

# ---------- MAIN HEADER ----------
st.title("Agent Orchestrator")
mode_tag = f" · Mode: {st.session_state.quick_mode}" if st.session_state.quick_mode else ""
st.caption(
    f"Project: {st.session_state.project_name} · Lang: {st.session_state.target_language} · "
    f"Gate: {st.session_state.approval_policy}{mode_tag}"
)

# ---------- COMPOSER TOOLBAR: '+' MENU, THINK, VOICE MODE ----------
col_plus, col_think, col_voice, col_spacer = st.columns([0.12, 0.22, 0.28, 0.38])

uploaded_from_menu = None
screenshot_file = None
voice_mode_clip = None

design_options = ["Clean Dark", "Minimal Light", "High Contrast"]
plugin_options = ["3D Animation Studio", "Postgres Inspector", "Redis Cache Viewer", "Markdown Exporter"]
lang_codes = [code for code, _ in SUPPORTED_LANGUAGES]
lang_labels = {code: label for code, label in SUPPORTED_LANGUAGES}

with col_plus:
    with st.popover("+", help="Create, Work smarter, Tools"):
        st.markdown('<div class="menu-section-title">Create</div>', unsafe_allow_html=True)

        _lucide_row("Upload", "Upload files")
        uploaded_from_menu = st.file_uploader(
            "Upload files",
            accept_multiple_files=True,
            label_visibility="collapsed",
            key="menu_upload",
        )

        _lucide_row("FilePlus2", "Create document")
        if st.button("Open Document Mode", use_container_width=True, key="menu_create_doc"):
            st.session_state.quick_mode = "Create document"
            st.session_state.task_placeholder = "Draft a structured document about..."
            st.rerun()

        _lucide_row("Image", "Create 3D animation video")
        if st.button("Launch 3D Animation Studio", use_container_width=True, key="menu_create_3d"):
            st.session_state.quick_mode = "3D Animation Video"
            st.session_state.active_view = "3D Animation Studio"
            st.rerun()

        _lucide_row("PanelsTopLeft", "Your artifacts")
        if st.button("Toggle Artifacts", use_container_width=True, key="menu_artifacts"):
            st.session_state.show_artifacts_drawer = not st.session_state.show_artifacts_drawer
        if st.session_state.show_artifacts_drawer:
            out_files = sorted(Path("outputs").glob("*.md")) if Path("outputs").exists() else []
            st.caption(f"{len(out_files)} saved artifact(s) in outputs/")
            for f in out_files[-5:]:
                st.caption(f"• {f.name}")

        st.divider()
        st.markdown('<div class="menu-section-title">Work smarter</div>', unsafe_allow_html=True)

        _lucide_row("Languages", "Translate")
        with st.expander("Language options", expanded=False):
            cur_lang = st.session_state.target_language if st.session_state.target_language in lang_codes else "en"
            selected_lang = st.selectbox(
                "Target language",
                lang_codes,
                index=lang_codes.index(cur_lang),
                format_func=lambda c: lang_labels.get(c, c),
                key="menu_translate_lang",
            )
            if selected_lang != st.session_state.target_language:
                st.session_state.target_language = selected_lang
                st.session_state.user_settings["language"] = selected_lang
                _save_settings_for(user_email, st.session_state.user_settings)
            if st.button("Set Translate mode", use_container_width=True, key="menu_set_translate"):
                st.session_state.quick_mode = f"Translate ({lang_labels[selected_lang]})"
                st.session_state.task_placeholder = f"Translate this into {lang_labels[selected_lang]}..."
                st.rerun()

        _lucide_row("FileSearch", "Summarize")
        if st.button("Set Summarize mode", use_container_width=True, key="menu_summarize"):
            st.session_state.quick_mode = "Summarize"
            st.session_state.task_placeholder = "Summarize the key points and action items from..."
            st.rerun()

        _lucide_row("Lightbulb", "Brainstorm")
        if st.button("Set Brainstorm mode", use_container_width=True, key="menu_brainstorm"):
            st.session_state.quick_mode = "Brainstorm"
            st.session_state.task_placeholder = "Brainstorm 5 creative options for..."
            st.rerun()

        _lucide_row("Mic", "Voice input")
        with st.expander("Record audio", expanded=False):
            voice_mode_clip = st.audio_input("Record voice prompt", key="menu_voice_input")
            if voice_mode_clip:
                st.session_state.quick_mode = "Voice input"
                st.audio(voice_mode_clip)

        st.divider()
        st.markdown('<div class="menu-section-title">Tools</div>', unsafe_allow_html=True)

        _lucide_row("Camera", "Take a screenshot")
        with st.expander("Camera capture", expanded=False):
            screenshot_file = st.camera_input("Capture image", key="cam_shot")

        _lucide_row("Palette", "Design system")
        cur_theme = st.session_state.user_settings.get("appearance", {}).get("theme", "Clean Dark")
        selected_design = st.selectbox(
            "Design system",
            design_options,
            index=design_options.index(cur_theme) if cur_theme in design_options else 0,
            key="menu_design_system",
        )
        if selected_design != cur_theme:
            st.session_state.user_settings["appearance"]["theme"] = selected_design
            _save_settings_for(user_email, st.session_state.user_settings)
            st.rerun()

        _lucide_row("Plug", "Plugins")
        st.session_state.plugins = st.multiselect(
            "Active plugins",
            plugin_options,
            default=[p for p in st.session_state.plugins if p in plugin_options],
            key="menu_plugins",
        )

        _lucide_row("Globe", "Web search")
        web_on = st.checkbox("Enable web search", value=st.session_state.web_search, key="menu_web_search")
        if web_on != st.session_state.web_search:
            st.session_state.web_search = web_on
            st.session_state.user_settings["capabilities"]["web_search"] = web_on
            _save_settings_for(user_email, st.session_state.user_settings)

        st.divider()
        if st.button("Open Full Settings", use_container_width=True, key="menu_open_settings"):
            st.session_state.active_view = "Settings"
            st.rerun()



def _extract_image_source(msg: dict) -> str | None:
    for key in ("image_url", "image_path", "image"):
        val = msg.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    content = msg.get("content")
    if isinstance(content, str):
        md_match = re.search(r"!\[[^\]]*\]\(([^)\s]+)\)", content)
        if md_match:
            return md_match.group(1)
        url_match = re.search(
            r"(https?://\S+\.(?:png|jpe?g|webp)|(?:outputs|data)[\\/]\S+\.(?:png|jpe?g|webp))",
            content,
            re.I,
        )
        if url_match:
            return url_match.group(1)
    return None

def _extract_image_from_payload(payload: dict | None) -> str:
    if not isinstance(payload, dict):
        return ""
    for key in ("image_url", "image_path", "image"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    out_text = payload.get("final_output")
    if isinstance(out_text, str):
        match = _extract_image_source({"content": out_text})
        if match:
            return match
    return ""

def _render_chat_message(msg: dict) -> None:
    with st.chat_message(msg.get("role", "assistant")):
        content = msg.get("content")
        if content:
            st.markdown(content)
        img_src = _extract_image_source(msg)
        if img_src:
            st.image(img_src, caption="Generated Visual Output", use_container_width=True)

with col_think:
    st.session_state.think_mode = st.toggle("Think", value=st.session_state.think_mode, key="composer_think")

with col_voice:
    with st.popover("Voice mode", use_container_width=True):
        st.caption("Speak directly to record a prompt.")
        voice_mode_clip_pop = st.audio_input("Record", key="voice_mode_rec")
        if voice_mode_clip_pop:
            voice_mode_clip = voice_mode_clip_pop
            st.audio(voice_mode_clip)
            st.success("Audio captured — ready to transcribe/send.")

# ---------- CHAT FEED ----------
for msg in st.session_state.messages:
    _render_chat_message(msg)

# ---------- CHAT INPUT (TEXT + MIC + ATTACHMENTS + SEND ARROW) ----------
submission = st.chat_input(
    st.session_state.task_placeholder,
    accept_file="multiple",
    accept_audio=True,
)

pending_followup = st.session_state.pop("pending_followup", None)
if pending_followup and not submission:
    clean_task = pending_followup
    attached_names: list[str] = []
    has_audio = False
    submission_audio = None
    run_turn = True
elif submission:
    clean_task = (submission.text or "").strip()
    attached_names = [f.name for f in (submission.files or [])]
    if uploaded_from_menu:
        attached_names.extend([f.name for f in uploaded_from_menu])
    if screenshot_file:
        attached_names.append("screenshot.png")
    if voice_mode_clip:
        attached_names.append("voice_mode_clip.wav")
    submission_audio = getattr(submission, "audio", None)
    has_audio = submission_audio is not None or voice_mode_clip is not None
    if has_audio and not clean_task:
        clean_task = "Process my recorded voice prompt."
    run_turn = bool(clean_task)
else:
    run_turn = False

acct = st.session_state.user_settings.get("account", {})

if run_turn:
    st.session_state.last_task = clean_task
    st.session_state.final_output = ""
    st.session_state.status = ""
    st.session_state.show_response_actions = False
    st.session_state.messages.append({"role": "user", "content": clean_task})
    with st.chat_message("user"):
        st.markdown(clean_task)

    if st.session_state.user_settings.get("privacy", {}).get("historyEnabled", True):
        st.session_state.conversations = _upsert_conversation(
            user_email, st.session_state.thread_id, st.session_state.messages
        )

    has_active_mode = bool((st.session_state.quick_mode or "").strip())
    if _is_greeting_or_thanks(clean_task) and not attached_names and not has_audio and not has_active_mode:
        reply = _greeting_reply(
            clean_task,
            preferred_name=acct.get("preferredName", ""),
            greet_by_name=bool(acct.get("greetByName", False)),
        )
        st.session_state.paused = False
        st.session_state.final_output = reply
        st.session_state.status = "done"
        st.session_state.route = "greeting"
        st.session_state.provider_used = "shortcut"
        st.session_state.cache_status = "BYPASS"
        st.session_state.latency_ms = 0
        assistant_msg = {"role": "assistant", "content": reply}
        st.session_state.messages.append(assistant_msg)
        _render_chat_message(assistant_msg)
        if st.session_state.user_settings.get("privacy", {}).get("historyEnabled", True):
            st.session_state.conversations = _upsert_conversation(
                user_email, st.session_state.thread_id, st.session_state.messages
            )
        next_idea = _pick_next_idea(st.session_state.last_idea)
        st.session_state.task_placeholder = next_idea
        st.session_state.last_idea = next_idea
        run_turn = False

if run_turn:
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    prefs_parts = [
        f"Mode: {st.session_state.quick_mode or 'Standard'}",
        f"Project: {st.session_state.project_name}",
        f"Plugins: {', '.join(st.session_state.plugins) if st.session_state.plugins else 'None'}",
    ]
    if st.session_state.active_project_instructions:
        prefs_parts.append(f"Project instructions: {st.session_state.active_project_instructions}")

    recent_turns = st.session_state.messages[-7:-1]
    if recent_turns and st.session_state.user_settings.get("agent", {}).get("memoryEnabled", True):
        convo_lines = [f"{m['role']}: {(m['content'] or '').strip()[:240]}" for m in recent_turns]
        prefs_parts.append("Recent conversation:\n" + "\n".join(convo_lines))

    try:
        status_label = "Thinking..." if st.session_state.think_mode else "Running agents..."
        with st.status(status_label, expanded=st.session_state.think_mode):
            if submission_audio is not None:
                st.audio(submission_audio)
            elif voice_mode_clip is not None:
                st.audio(voice_mode_clip)
            result = _invoke_graph_resilient(
                {
                    "task": clean_task,
                    "preferences": " | ".join(prefs_parts),
                    "tier": tier,
                    "style": style,
                    "language": st.session_state.target_language,
                    "memory_enabled": bool(st.session_state.user_settings.get("agent", {}).get("memoryEnabled", True)),
                    "agent_prefs": st.session_state.user_settings.get("agent", {}),
                    "capabilities": st.session_state.user_settings.get("capabilities", {}),
                    "think_mode": st.session_state.think_mode,
                    "web_search": st.session_state.web_search,
                    "attachments": attached_names,
                },
                config=config,
            )
        snap = _get_state_resilient(config)
        vals = snap.values if snap and isinstance(snap.values, dict) else {}

        st.session_state.route = vals.get("route", "")
        st.session_state.cache_status = vals.get("cache_status", "")
        st.session_state.provider_used = vals.get("provider_used", "")
        st.session_state.latency_ms = vals.get("latency_ms", 0)
        st.session_state.critique = vals.get("critique", "")

        if snap.next:
            draft_text = vals.get("draft", "")
            should_auto_approve = (
                st.session_state.approval_policy == "Never"
                or (
                    st.session_state.approval_policy == "Smart (High-stakes only)"
                    and not st.session_state.think_mode
                    and _is_simple_prompt(clean_task)
                )
            )
            if should_auto_approve:
                resumed = _invoke_graph_resilient(
                    {"approved": True, "draft": draft_text},
                    config=config,
                    is_resume=True,
                )
                snap2 = _get_state_resilient(config)
                vals2 = snap2.values if snap2 and isinstance(snap2.values, dict) else {}
                out_text = (resumed.get("final_output") if isinstance(resumed, dict) else None) or vals2.get("final_output", draft_text)
                img_src = (
                    _extract_image_from_payload(resumed if isinstance(resumed, dict) else None)
                    or _extract_image_from_payload(vals2)
                    or _extract_image_from_payload(vals)
                )
                st.session_state.paused = False
                st.session_state.final_output = out_text
                st.session_state.status = "done"
                if img_src:
                    st.session_state.last_generated_image = img_src
                assistant_msg = {"role": "assistant", "content": out_text}
                if img_src:
                    assistant_msg["image_path"] = img_src
                st.session_state.messages.append(assistant_msg)
                _render_chat_message(assistant_msg)
                if st.session_state.user_settings.get("privacy", {}).get("historyEnabled", True):
                    st.session_state.conversations = _upsert_conversation(
                        user_email, st.session_state.thread_id, st.session_state.messages
                    )
            else:
                st.session_state.paused = True
                st.session_state.draft = draft_text
        else:
            st.session_state.paused = False
            out_text = (result.get("final_output") if isinstance(result, dict) else None) or vals.get("final_output", "")
            img_src = (
                _extract_image_from_payload(result if isinstance(result, dict) else None)
                or _extract_image_from_payload(vals)
            )
            st.session_state.final_output = out_text
            st.session_state.status = "done"
            if img_src:
                st.session_state.last_generated_image = img_src
            assistant_msg = {"role": "assistant", "content": out_text}
            if img_src:
                assistant_msg["image_path"] = img_src
            st.session_state.messages.append(assistant_msg)
            _render_chat_message(assistant_msg)
            if st.session_state.user_settings.get("privacy", {}).get("historyEnabled", True):
                st.session_state.conversations = _upsert_conversation(
                    user_email, st.session_state.thread_id, st.session_state.messages
                )

        next_idea = _pick_next_idea(st.session_state.last_idea)
        st.session_state.task_placeholder = next_idea
        st.session_state.last_idea = next_idea
    except Exception as e:
        st.session_state.paused = False
        st.session_state.status = "error"
        err_text = f"{type(e).__name__}: {e}"
        st.session_state.final_output = err_text
        err_msg = {"role": "assistant", "content": err_text}
        st.session_state.messages.append(err_msg)
        with st.chat_message("assistant"):
            st.error(err_text)

# ---------- COMPACT APPROVAL GATE ----------
config = {"configurable": {"thread_id": st.session_state.thread_id}}
if st.session_state.paused:
    with st.container(border=True):
        st.markdown("**Review before sending**")
        if st.session_state.critique:
            with st.expander("Quality note", expanded=False):
                st.write(st.session_state.critique)
        edited_draft = st.text_area("Draft", value=st.session_state.draft, height=140, label_visibility="collapsed")
        c_ok, c_apply, c_no = st.columns([2, 2, 1])
        if c_ok.button("Approve & Send", type="primary", use_container_width=True):
            out = _invoke_graph_resilient(
                {"approved": True, "draft": edited_draft},
                config=config,
                is_resume=True,
            )
            snap = _get_state_resilient(config)
            vals = snap.values if snap and isinstance(snap.values, dict) else {}
            out_text = (out.get("final_output") if isinstance(out, dict) else None) or vals.get("final_output", edited_draft)
            img_src = (
                _extract_image_from_payload(out if isinstance(out, dict) else None)
                or _extract_image_from_payload(vals)
            )
            st.session_state.paused = False
            st.session_state.status = "approved"
            st.session_state.final_output = out_text
            if img_src:
                st.session_state.last_generated_image = img_src
            assistant_msg = {"role": "assistant", "content": out_text}
            if img_src:
                assistant_msg["image_path"] = img_src
            st.session_state.messages.append(assistant_msg)
            if st.session_state.user_settings.get("privacy", {}).get("historyEnabled", True):
                st.session_state.conversations = _upsert_conversation(
                    user_email, st.session_state.thread_id, st.session_state.messages
                )
            st.rerun()
        if c_apply.button("Apply critique tips", use_container_width=True):
            critique_text = (st.session_state.critique or "").strip()
            if critique_text and not critique_text.lower().startswith(("fast mode:", "served from cache", "critique unavailable")):
                revise_prompt = (
                    "Revise the draft below to address the critique feedback while keeping the original intent.\n\n"
                    f"Critique:\n{critique_text}\n\n"
                    f"Draft:\n{edited_draft}"
                )
                try:
                    revised, _ = _invoke_with_fallback(revise_prompt, tier=tier, prefer_groq=False)
                    st.session_state.draft = revised.strip()
                except Exception:
                    st.session_state.draft = edited_draft
            st.rerun()
        if c_no.button("Skip", use_container_width=True):
            _invoke_graph_resilient({"approved": False}, config=config, is_resume=True)
            st.session_state.paused = False
            st.rerun()
# ---------- FINAL OUTPUT + GATED FOLLOW-UPS ----------
if st.session_state.final_output and not st.session_state.paused:
    if st.session_state.status == "error":
        st.error(st.session_state.final_output)
    else:
        options = _split_options(st.session_state.final_output)
        if len(options) > 1:
            chosen = st.radio(
                "Choose 1 option to view, download, or save",
                list(options.keys()),
                horizontal=True,
                key=f"opt_{st.session_state.thread_id}",
            )
            selected_output = options[chosen]
            opt_match = re.search(r"Option\s*([123])", chosen)
            opt_num = opt_match.group(1) if opt_match else "1"
        else:
            selected_output = st.session_state.final_output
            opt_num = "1"

        toggle_label = "Hide actions" if st.session_state.show_response_actions else "Actions"
        if st.button(toggle_label, key=f"toggle_actions_{st.session_state.thread_id}"):
            st.session_state.show_response_actions = not st.session_state.show_response_actions
            st.rerun()

        if st.session_state.show_response_actions:
            f1, f2, f3, f4, f5 = st.columns([1.4, 1.8, 1.6, 2.0, 2.0])
            if f1.button("Shorter", use_container_width=True, key=f"fu_short_{st.session_state.thread_id}"):
                st.session_state.pending_followup = f"Make this shorter and clearer:\n\n{selected_output}"
                st.rerun()
            if f2.button("More examples", use_container_width=True, key=f"fu_ex_{st.session_state.thread_id}"):
                st.session_state.pending_followup = f"Add practical examples to this:\n\n{selected_output}"
                st.rerun()
            if f3.button("Translate", use_container_width=True, key=f"fu_tr_{st.session_state.thread_id}"):
                st.session_state.pending_followup = (
                    f"Translate this into {st.session_state.target_language}:\n\n{selected_output}"
                )
                st.rerun()

            file_slug = f"{_slugify_task(st.session_state.last_task)}_option_{opt_num}"
            with f4:
                st.download_button(
                    label="Download (.md)",
                    data=selected_output,
                    file_name=f"{file_slug}.md",
                    mime="text/markdown",
                    use_container_width=True,
                    key=f"dl_{st.session_state.thread_id}",
                )
            with f5:
                if st.button("Save artifact", use_container_width=True, key=f"save_{st.session_state.thread_id}"):
                    out_dir = Path("outputs")
                    out_dir.mkdir(exist_ok=True)
                    saved_path = out_dir / f"{file_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
                    saved_path.write_text(selected_output, encoding="utf-8")
                    st.toast(f"Saved to {saved_path}")

# ---------- COLLAPSED DETAILS (TELEMETRY HIDDEN BY DEFAULT) ----------
if st.session_state.route or st.session_state.provider_used:
    with st.expander("Details", expanded=False):
        st.caption(
            f"Route: `{st.session_state.route or '-'}` · "
            f"Provider: `{st.session_state.provider_used or '-'}` · "
            f"Cache: `{st.session_state.cache_status or '-'}` · "
            f"Latency: `{st.session_state.latency_ms} ms` · "
            f"Think: `{'ON' if st.session_state.think_mode else 'OFF'}`"
        )