"""Signup + bring-your-own-API-key gate for Ahmad Bukhari's live tools.

Tiers
-----
public  : sample-data demo. No signup, no key, limited rows, no export.
full    : unlocked by (a) signup + own API key, or (b) the owner passphrase
          (Streamlit secret AHMAD_FULL) — Ahmad's own live version.

Lead capture
------------
On signup we collect: name, email, company, role, what the business does,
and what they want to use the tool for. The lead is delivered to the first
configured sink:
  1. st.secrets["LEADS_WEBHOOK_URL"]  -> JSON POST (n8n / Make / Zapier ready)
  2. st.secrets["SUPABASE_URL"] + ["SUPABASE_SERVICE_KEY"] -> insert into
     table `tool_leads`
  3. fallback: appended to a local CSV on the app container (ephemeral on
     Streamlit Cloud — configure a sink for production).

API keys are held ONLY in st.session_state for the browser session.
They are never written to disk, never logged, never sent anywhere except
the provider the user selects. That is a feature — say it out loud.
"""
from __future__ import annotations

import csv
import datetime as _dt
import json
import os
import re
import urllib.request

import streamlit as st

ROLES = [
    "Founder / Owner", "C-level (CEO/CFO/CTO/CMO)", "VP / Director",
    "Sales / RevOps", "Marketing", "Support / Success", "Engineering / Data",
    "Operations / Finance", "Consultant / Agency", "Other",
]

PROVIDERS = {
    "Groq (free tier — Llama 3.1)": {"id": "groq", "env": "GROQ_API_KEY",
                                     "url": "https://api.groq.com/openai/v1/chat/completions",
                                     "model": "llama-3.1-8b-instant"},
    "OpenAI": {"id": "openai", "env": "OPENAI_API_KEY",
               "url": "https://api.openai.com/v1/chat/completions",
               "model": "gpt-4o-mini"},
    "Anthropic": {"id": "anthropic", "env": "ANTHROPIC_API_KEY",
                  "url": "https://api.anthropic.com/v1/messages",
                  "model": "claude-haiku-4-5"},
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LEADS_CSV = os.environ.get("LEADS_CSV", "/tmp/tool_leads.csv")


# ---------------------------------------------------------------- lead sinks
def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 6) -> bool:
    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", **(headers or {})}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def _store_lead(lead: dict) -> str:
    """Deliver the lead to the first configured sink. Returns sink name."""
    lead = {**lead, "ts": _dt.datetime.utcnow().isoformat() + "Z"}
    hook = st.secrets.get("LEADS_WEBHOOK_URL", "") if hasattr(st, "secrets") else ""
    if hook and _post_json(hook, lead):
        return "webhook"
    sb_url = st.secrets.get("SUPABASE_URL", "") if hasattr(st, "secrets") else ""
    sb_key = st.secrets.get("SUPABASE_SERVICE_KEY", "") if hasattr(st, "secrets") else ""
    if sb_url and sb_key and _post_json(
        f"{sb_url.rstrip('/')}/rest/v1/tool_leads", lead,
        headers={"apikey": sb_key, "Authorization": f"Bearer {sb_key}",
                 "Prefer": "return=minimal"}):
        return "supabase"
    try:
        new = not os.path.exists(_LEADS_CSV)
        with open(_LEADS_CSV, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=sorted(lead))
            if new:
                w.writeheader()
            w.writerow(lead)
        return "csv"
    except Exception:
        return "none"


# ------------------------------------------------------------------- tiers
def current_tier(tool: str) -> str:
    if st.session_state.get(f"{tool}::tier") == "full":
        return "full"
    return "public"


def _owner_unlock(tool: str):
    """Sidebar owner unlock — Ahmad's live full version via AHMAD_FULL secret."""
    with st.sidebar.expander("Owner access"):
        pw = st.text_input("Passphrase", type="password", key=f"{tool}::ownerpw")
        if pw:
            expected = st.secrets.get("AHMAD_FULL", "") if hasattr(st, "secrets") else ""
            if expected and pw == expected:
                st.session_state[f"{tool}::tier"] = "full"
                st.session_state[f"{tool}::owner"] = True
                st.success("Full version unlocked.")
            else:
                st.error("Wrong passphrase.")


def signup_and_key_gate(tool: str, why_key: str) -> dict | None:
    """Render the unlock flow. Returns {'provider':..., 'key':..., 'model':...}
    when the user is signed up + keyed (or owner), else None (public tier).
    """
    _owner_unlock(tool)
    if st.session_state.get(f"{tool}::owner"):
        return {"provider": "owner", "key": "", "model": ""}

    st.markdown("---")
    st.markdown("### 🔓 Unlock the full version — free, bring your own key")
    st.caption(
        f"{why_key} Your key lives only in this browser session — never stored, "
        "never logged, never sent anywhere except the AI provider you choose."
    )

    signed = st.session_state.get(f"{tool}::signed", False)
    if not signed:
        with st.form(f"{tool}::signup"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Name *")
            email = c2.text_input("Work email *")
            c3, c4 = st.columns(2)
            company = c3.text_input("Company")
            role = c4.selectbox("Role", ROLES)
            about = st.text_input("What does your business do?")
            goal = st.text_input("What do you want to use this tool for?")
            ok = st.form_submit_button("Create free access")
        if ok:
            if not name.strip() or not _EMAIL_RE.match(email.strip()):
                st.error("Name and a valid email are required.")
                return None
            sink = _store_lead({
                "tool": tool, "name": name.strip(), "email": email.strip().lower(),
                "company": company.strip(), "role": role,
                "about": about.strip(), "goal": goal.strip(),
            })
            st.session_state[f"{tool}::signed"] = True
            st.session_state[f"{tool}::email"] = email.strip().lower()
            st.success("You're in. Add an API key below — Groq keys are free.")
            if sink == "csv":
                st.caption("(Lead stored locally — configure LEADS_WEBHOOK_URL for production.)")
        else:
            return None

    prov_name = st.selectbox("AI provider", list(PROVIDERS), key=f"{tool}::prov")
    prov = PROVIDERS[prov_name]
    key = st.text_input(
        f"{prov_name} API key", type="password", key=f"{tool}::key",
        help="Free Groq keys: console.groq.com — takes 60 seconds.")
    if key.strip():
        st.session_state[f"{tool}::tier"] = "full"
        return {"provider": prov["id"], "key": key.strip(), "model": prov["model"],
                "url": prov["url"]}
    return None


# ---------------------------------------------------------------- LLM call
def call_llm(cfg: dict, system: str, user: str, max_tokens: int = 600) -> str:
    """Single-turn completion against the user's own provider/key."""
    if cfg["provider"] == "anthropic":
        payload = {"model": cfg["model"], "max_tokens": max_tokens,
                   "system": system, "messages": [{"role": "user", "content": user}]}
        headers = {"x-api-key": cfg["key"], "anthropic-version": "2023-06-01"}
        req = urllib.request.Request(cfg["url"], data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        return data["content"][0]["text"]
    payload = {"model": cfg["model"], "max_tokens": max_tokens,
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": user}]}
    headers = {"Authorization": f"Bearer {cfg['key']}"}
    req = urllib.request.Request(cfg["url"], data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"]
