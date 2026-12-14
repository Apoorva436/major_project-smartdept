"""
SMARTDEPT - Optional AI Explanation & Deterministic Operational Intelligence Layer
- If GEMINI_API_KEY or OPENAI_API_KEY is configured, enriches conflict explanations
  strictly from real database fields without fabricating records.
- Otherwise operates 100% deterministically and reports itself honestly as
  'Rule-Based Operational Analytics (Deterministic)'.
"""
import asyncio
import json
import logging
from typing import Dict, Any, Optional
import urllib.request

from config import get_settings

logger = logging.getLogger("smartdept.ai_explainer")


def get_intelligence_mode() -> Dict[str, Any]:
    settings = get_settings()
    if settings.GEMINI_API_KEY:
        return {
            "mode": "AI-Assisted Rule Engine (Gemini)",
            "provider_configured": True,
            "provider": "gemini",
        }
    if settings.OPENAI_API_KEY:
        return {
            "mode": "AI-Assisted Rule Engine (OpenAI)",
            "provider_configured": True,
            "provider": "openai",
        }
    return {
        "mode": "Rule-Based Operational Analytics (Deterministic)",
        "provider_configured": False,
        "provider": None,
    }


def build_deterministic_explanation(conflict_data: Dict[str, Any]) -> str:
    """Builds a traceable, database-grounded operational explanation."""
    ctype = conflict_data.get("conflict_type", "OPERATIONAL")
    sev = conflict_data.get("severity", "MEDIUM")
    desc = conflict_data.get("description", "")
    rec = conflict_data.get("recommended_action", "")
    acts = ", ".join(conflict_data.get("affected_activity_ids") or [])
    return (
        f"[{sev} {ctype}] Grounded in live PostgreSQL records ({acts or 'Departmental Scope'}). "
        f"Issue: {desc} Recommended next step: {rec}"
    )


def _post_json_sync(url: str, body: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=req_headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=6.0) as resp:
        if resp.status == 200:
            return json.loads(resp.read().decode("utf-8"))
    return None


async def generate_optional_ai_summary(conflict_data: Dict[str, Any]) -> Optional[str]:
    """
    Optionally calls configured LLM provider to generate a concise explanation
    based ONLY on the verified database conflict payload. Fails safely to None.
    """
    settings = get_settings()
    prompt = (
        "You are an academic department operations assistant. Summarize why this verified "
        "database conflict matters and suggest one practical corrective action in 2 sentences. "
        "Do NOT invent any names, dates, or numbers not present below.\n"
        f"Type: {conflict_data.get('conflict_type')}\n"
        f"Severity: {conflict_data.get('severity')}\n"
        f"Description: {conflict_data.get('description')}\n"
        f"Rule Recommendation: {conflict_data.get('recommended_action')}"
    )

    try:
        if settings.GEMINI_API_KEY:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-1.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
            )
            data = await asyncio.to_thread(_post_json_sync, url, {"contents": [{"parts": [{"text": prompt}]}]})
            if data:
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        elif settings.OPENAI_API_KEY:
            data = await asyncio.to_thread(
                _post_json_sync,
                "https://api.openai.com/v1/chat/completions",
                {
                    "model": "gpt-4o-mini",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 120,
                },
                {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            )
            if data:
                return data["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        logger.debug("Optional AI explanation skipped: %s", exc)
    return None
