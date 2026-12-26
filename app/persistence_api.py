import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api", tags=["persistence"])
DATA_DIR = Path(os.environ.get("APP_DATA_DIR", "data"))

GREETINGS = {
    "hi", "hello", "hey", "vanakkam", "namaste", "yo", "sup",
    "thanks", "thank you", "thx", "ty", "ok", "okay", "what is your name",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug_user(user_id: str) -> str:
    return re.sub(r"[^a-z0-9@._-]+", "_", user_id.strip().lower()) or "guest"


def _user_file(user_id: str, kind: str) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / f"{kind}_{_slug_user(user_id)}.json"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def get_current_user(x_user_email: Optional[str] = Header(default=None)) -> str:
    if not x_user_email or "@" not in x_user_email:
        raise HTTPException(status_code=401, detail="Authenticated user header required.")
    return x_user_email.strip().lower()


def is_meaningful_message(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").strip().lower())
    return bool(cleaned) and cleaned not in GREETINGS and len(cleaned.split()) >= 1 and not (
        len(cleaned.split()) == 1 and cleaned in {"hi", "hello", "hey", "yo", "ok", "thanks"}
    )


def generate_chat_title(first_meaningful_message: str) -> str:
    text = re.sub(r"\s+", " ", (first_meaningful_message or "").strip())
    lower = text.lower()
    if lower.startswith("explain "):
        topic = text[8:].strip().rstrip("?.!")
        words = topic.split()[:5]
        return f"Learn {' '.join(w.capitalize() for w in words)}" if words else "New Chat"
    if lower.startswith(("what is ", "what are ")):
        topic = re.sub(r"^(what is|what are)\s+", "", text, flags=re.I).strip().rstrip("?.!")
        words = topic.split()[:4]
        return f"{' '.join(w.capitalize() for w in words)} Explained" if words else "New Chat"
    if lower.startswith(("give me ", "suggest ", "ideas for ")):
        topic = re.sub(r"^(give me|suggest|ideas for)\s+", "", text, flags=re.I).strip().rstrip("?.!")
        words = topic.split()[:5]
        return " ".join(w.capitalize() for w in words) if words else "New Chat"
    words = [w.strip("?.!,") for w in text.split() if w.strip("?.!,")][:6]
    return " ".join(w.capitalize() for w in words) if words else "New Chat"


class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    role: str
    content: str
    created_at: str = Field(default_factory=_now_iso)


class UpsertConversationRequest(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = None
    messages: list[ChatMessage] = Field(default_factory=list)


class RenameConversationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


class SettingsPayload(BaseModel):
    account: dict[str, Any] = Field(default_factory=dict)
    language: str = "en"
    billing: dict[str, Any] = Field(default_factory=dict)
    appearance: dict[str, Any] = Field(default_factory=dict)
    agent: dict[str, Any] = Field(default_factory=dict)
    capabilities: dict[str, bool] = Field(default_factory=dict)
    notifications: dict[str, bool] = Field(default_factory=dict)
    privacy: dict[str, Any] = Field(default_factory=dict)
    wellbeing: dict[str, Any] = Field(default_factory=dict)
    plugins: list[dict[str, Any]] = Field(default_factory=list)
    code: dict[str, Any] = Field(default_factory=dict)


@router.get("/conversations")
def list_conversations(user: str = Depends(get_current_user)):
    convos = _load_json(_user_file(user, "conversations"), [])
    convos.sort(key=lambda c: c.get("updated_at", ""), reverse=True)
    return {"conversations": convos}


@router.post("/conversations")
def upsert_conversation(req: UpsertConversationRequest, user: str = Depends(get_current_user)):
    path = _user_file(user, "conversations")
    convos: list[dict[str, Any]] = _load_json(path, [])
    now = _now_iso()
    convo_id = req.id or str(uuid.uuid4())
    existing = next((c for c in convos if c["id"] == convo_id), None)

    msgs = [m.model_dump() for m in req.messages]
    first_meaningful = next(
        (m["content"] for m in msgs if m.get("role") == "user" and is_meaningful_message(m.get("content", ""))),
        None,
    )

    if existing:
        existing["messages"] = msgs
        existing["updated_at"] = now
        if not existing.get("title_locked") and first_meaningful:
            existing["title"] = generate_chat_title(first_meaningful)
            existing["title_locked"] = True
        record = existing
    else:
        title = req.title.strip() if req.title else (generate_chat_title(first_meaningful) if first_meaningful else "New Chat")
        record = {
            "id": convo_id,
            "title": title,
            "title_locked": bool(first_meaningful or req.title),
            "messages": msgs,
            "created_at": now,
            "updated_at": now,
        }
        convos.append(record)

    _save_json(path, convos)
    return record


@router.patch("/conversations/{convo_id}")
def rename_conversation(convo_id: str, req: RenameConversationRequest, user: str = Depends(get_current_user)):
    path = _user_file(user, "conversations")
    convos: list[dict[str, Any]] = _load_json(path, [])
    record = next((c for c in convos if c["id"] == convo_id), None)
    if not record:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    record["title"] = req.title.strip()
    record["title_locked"] = True
    record["updated_at"] = _now_iso()
    _save_json(path, convos)
    return record


@router.delete("/conversations/{convo_id}")
def delete_conversation(convo_id: str, user: str = Depends(get_current_user)):
    path = _user_file(user, "conversations")
    convos: list[dict[str, Any]] = _load_json(path, [])
    next_convos = [c for c in convos if c["id"] != convo_id]
    if len(next_convos) == len(convos):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    _save_json(path, next_convos)
    return {"deleted": convo_id}


@router.delete("/conversations")
def clear_conversations(user: str = Depends(get_current_user)):
    _save_json(_user_file(user, "conversations"), [])
    return {"cleared": True}


@router.get("/settings")
def get_settings(user: str = Depends(get_current_user)):
    return _load_json(_user_file(user, "settings"), SettingsPayload().model_dump())


@router.put("/settings")
def save_settings(payload: SettingsPayload, user: str = Depends(get_current_user)):
    data = payload.model_dump()
    # Never echo raw secret API keys back in stored settings metadata
    for plugin in data.get("plugins", []):
        if isinstance(plugin, dict):
            plugin.pop("secret_key", None)
    _save_json(_user_file(user, "settings"), data)
    return {"saved": True, "settings": data}


@router.get("/privacy/export")
def export_user_data(user: str = Depends(get_current_user)):
    return {
        "user": user,
        "exported_at": _now_iso(),
        "settings": _load_json(_user_file(user, "settings"), {}),
        "conversations": _load_json(_user_file(user, "conversations"), []),
    }


@router.delete("/account")
def delete_account_data(user: str = Depends(get_current_user)):
    for kind in ("settings", "conversations"):
        p = _user_file(user, kind)
        if p.exists():
            p.unlink()
    return {"deleted": True, "user": user}