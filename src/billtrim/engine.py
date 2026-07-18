"""billtrim engine — compress + route + cache, all deterministic.

Doctrine: math/rules decide, LLMs explain. Nothing in this module calls a model.
Lite, rules-first implementations of three published ideas:
  * prompt compression  (LLMLingua 2310.05736 — here: deterministic shrink rules)
  * model routing       (RouteLLM 2406.18665 — here: weighted rule classifier)
  * semantic caching    (GPTCache 2311.16035 — here: normalized + fuzzy match)
The point is not to beat the papers — it is to make their savings *measurable
on your own logs* with zero model calls and zero data leaving your machine.
"""
from __future__ import annotations

import difflib
import json
import os
import re
from collections import OrderedDict
from dataclasses import dataclass, field

# --------------------------------------------------------------------- prices
# USD per 1M tokens (input, output). Editable — check current vendor pages.
DEFAULT_PRICES = {
    "gpt-4o":            {"in": 2.50, "out": 10.00, "tier": "premium"},
    "gpt-4o-mini":       {"in": 0.15, "out": 0.60,  "tier": "cheap"},
    "claude-sonnet":     {"in": 3.00, "out": 15.00, "tier": "premium"},
    "claude-haiku":      {"in": 1.00, "out": 5.00,  "tier": "cheap"},
    "llama-3.1-8b-groq": {"in": 0.05, "out": 0.08,  "tier": "cheap"},
}
CHEAP_DEFAULT = "gpt-4o-mini"


def est_tokens(text: str) -> int:
    """Cheap token estimate (~chars/4, floor 1). Good enough for ratio math."""
    return max(1, round(len(text) / 4))


# ------------------------------------------------------------------ compress
_FILLER_PATTERNS = [
    r"\b(please|kindly|basically|actually|really|very|just|simply)\b",
    r"\bi (would like|want|need) you to\b",
    r"\bcould you (please )?\b",
    r"\bas an ai( language model)?,?\b",
    r"\bthank(s| you)( in advance)?[.!]?",
    r"\b(hi|hello|hey)( there)?[,.!]?\s",
    r"\bhope you('re| are) (doing )?well[.!]?",
]
_KEEP_RE = re.compile(
    r"(\$[\d,.]+|\d{4}-\d{2}-\d{2}|#\w+|https?://\S+|[\w.+-]+@[\w-]+\.\w+|`[^`]*`|\"[^\"]*\")"
)


@dataclass
class CompressResult:
    original: str
    compressed: str
    tokens_before: int
    tokens_after: int

    @property
    def ratio(self) -> float:
        return 1 - (self.tokens_after / self.tokens_before) if self.tokens_before else 0.0


def compress(text: str) -> CompressResult:
    """Deterministic prompt shrink. Preserves numbers, dates, money, IDs,
    URLs, emails, code spans and quoted strings verbatim (they are frozen
    before filler removal and restored after)."""
    original = text
    # 1. freeze must-keep spans
    frozen: list[str] = []

    def _freeze(m: re.Match) -> str:
        frozen.append(m.group(0))
        return f"\x00{len(frozen)-1}\x00"

    work = _KEEP_RE.sub(_freeze, text)
    # 2. drop exact-duplicate paragraphs (keep first occurrence)
    seen: set[str] = set()
    paras = []
    for p in work.split("\n\n"):
        key = re.sub(r"\s+", " ", p).strip().lower()
        if key and key in seen:
            continue
        seen.add(key)
        paras.append(p)
    work = "\n\n".join(paras)
    # 3. strip filler phrases
    for pat in _FILLER_PATTERNS:
        work = re.sub(pat, " ", work, flags=re.IGNORECASE)
    # 4. collapse whitespace
    work = re.sub(r"[ \t]{2,}", " ", work)
    work = re.sub(r"\n{3,}", "\n\n", work).strip()
    # 5. thaw frozen spans
    for i, span in enumerate(frozen):
        work = work.replace(f"\x00{i}\x00", span)
    return CompressResult(original, work, est_tokens(original), est_tokens(work))


# --------------------------------------------------------------------- route
_HARD_SIGNALS = [
    (r"```|\bTraceback\b|\bstack trace\b", 3, "contains code / stack trace"),
    (r"\b(architect|refactor|design a system|migration|schema)\b", 2, "architecture-level ask"),
    (r"\b(prove|derive|theorem|recurrence|big-?o|o\(n)\b", 2, "formal reasoning"),
    (r"\b(step[- ]by[- ]step|chain of thought|reason(s| through)?|in depth)\b", 2, "multi-step reasoning"),
    (r"\b(legal|contract|compliance|medical|diagnos)\w*\b", 2, "high-stakes domain"),
    (r"\b(analyze|compare and contrast|trade-?offs?)\b", 1, "analysis ask"),
]
_EASY_SIGNALS = [
    (r"\b(classify|categori[sz]e|tag|label)\b", 2, "classification"),
    (r"\b(extract|pull out|list the|parse)\b", 2, "extraction"),
    (r"\b(summari[sz]e|tl;?dr|shorten)\b", 1, "short summarization"),
    (r"\b(translate|reformat|rewrite|fix grammar|proofread)\b", 2, "mechanical transform"),
    (r"\b(what is|who is|when did|define)\b", 1, "simple lookup"),
]


@dataclass
class RouteResult:
    tier: str            # "cheap" | "premium"
    score: int
    reasons: list[str] = field(default_factory=list)


def route(prompt: str) -> RouteResult:
    """Weighted rule classifier. score >= 3 -> premium, else cheap.
    Long prompts and multi-question prompts push premium."""
    score, reasons = 0, []
    for pat, w, why in _HARD_SIGNALS:
        if re.search(pat, prompt, re.IGNORECASE):
            score += w
            reasons.append(f"+{w} {why}")
    for pat, w, why in _EASY_SIGNALS:
        if re.search(pat, prompt, re.IGNORECASE):
            score -= w
            reasons.append(f"-{w} {why}")
    if len(prompt) > 1200:
        score += 2
        reasons.append("+2 long prompt (>1200 chars)")
    if prompt.count("?") >= 3:
        score += 1
        reasons.append("+1 multiple questions")
    tier = "premium" if score >= 3 else "cheap"
    return RouteResult(tier, score, reasons)


# --------------------------------------------------------------------- cache
_COURTESY = {"hi", "hello", "hey", "please", "kindly", "thanks", "thank", "thx"}


def _norm(text: str) -> str:
    base = re.sub(r"[^a-z0-9 ]", "", text.lower().strip())
    toks = [t for t in base.split() if t not in _COURTESY]
    return " ".join(toks)


def _token_set(text: str) -> set[str]:
    return set(_norm(text).split())


class SemanticCache:
    """Normalized-exact + fuzzy match cache with a false-hit guard:
    fuzzy hits require BOTH SequenceMatcher ratio >= 0.93 AND Jaccard >= 0.60."""

    def __init__(self):
        self._store: "OrderedDict[str, str]" = OrderedDict()
        self.hits = 0
        self.misses = 0

    def lookup(self, prompt: str) -> str | None:
        key = _norm(prompt)
        if key in self._store:
            self.hits += 1
            return self._store[key]
        toks = _token_set(prompt)
        for k in self._store:
            ratio = difflib.SequenceMatcher(None, key, k).ratio()
            if ratio >= 0.93:
                kt = _token_set(k)
                jac = len(toks & kt) / max(1, len(toks | kt))
                if jac >= 0.60:
                    self.hits += 1
                    return self._store[k]
        self.misses += 1
        return None

    def store(self, prompt: str, response: str = "") -> None:
        self._store[_norm(prompt)] = response or "cached"


# --------------------------------------------------------------------- audit
@dataclass
class AuditRow:
    prompt: str
    model: str
    out_tokens: int = 300
    count: int = 1               # times this call was made


def _cost(tokens_in: int, tokens_out: int, model: str, prices: dict) -> float:
    p = prices.get(model) or prices[CHEAP_DEFAULT]
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1_000_000


def audit(rows: list[AuditRow], prices: dict | None = None) -> dict:
    """The dollar meter. Levers applied in order, no double counting:
    1) cache   — repeat calls beyond the first of a (fuzzy-)matching prompt
                 cost zero.
    2) route   — surviving calls on premium models that the classifier says
                 are cheap-safe move to the cheap model.
    3) compress— surviving calls pay input tokens on the compressed prompt.
    """
    prices = prices or DEFAULT_PRICES
    cache = SemanticCache()
    baseline = optimized = 0.0
    saved_cache = saved_route = saved_compress = 0.0
    detail = []

    for row in rows:
        tin = est_tokens(row.prompt)
        row_base = _cost(tin, row.out_tokens, row.model, prices) * row.count
        baseline += row_base

        hit = cache.lookup(row.prompt)
        if hit is not None:
            # every occurrence served from cache
            saved_cache += row_base
            detail.append({"prompt": row.prompt[:80], "model": row.model,
                           "action": "cache hit", "cost_before": row_base,
                           "cost_after": 0.0})
            continue
        cache.store(row.prompt)
        # first occurrence runs; repeats of THIS row beyond the first are cache
        run_count = 1
        if row.count > 1:
            saved_cache += row_base * (row.count - 1) / row.count
        r = route(row.prompt)
        model_after = row.model
        p_now = prices.get(row.model, prices[CHEAP_DEFAULT])
        if r.tier == "cheap" and p_now["tier"] == "premium":
            model_after = CHEAP_DEFAULT
        c = compress(row.prompt)
        cost_after = _cost(c.tokens_after, row.out_tokens, model_after, prices) * run_count
        cost_routed_only = _cost(tin, row.out_tokens, model_after, prices) * run_count
        cost_first = row_base / row.count
        saved_route += max(0.0, cost_first - cost_routed_only)
        saved_compress += max(0.0, cost_routed_only - cost_after)
        optimized += cost_after
        detail.append({"prompt": row.prompt[:80], "model": row.model,
                       "action": f"route→{model_after}" if model_after != row.model
                       else "compress only",
                       "cost_before": row_base, "cost_after": cost_after})

    saved = baseline - optimized
    return {
        "baseline": round(baseline, 4),
        "optimized": round(optimized, 4),
        "saved": round(saved, 4),
        "saved_pct": round(100 * saved / baseline, 1) if baseline else 0.0,
        "levers": {
            "cache": round(saved_cache, 4),
            "routing": round(saved_route, 4),
            "compression": round(saved_compress, 4),
        },
        "cache_stats": {"hits": cache.hits, "misses": cache.misses},
        "detail": detail,
    }


def load_log_csv(path_or_buf) -> list[AuditRow]:
    import csv as _csv
    rows = []
    if hasattr(path_or_buf, "read"):
        text = path_or_buf.read()
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        reader = _csv.DictReader(text.splitlines())
    else:
        reader = _csv.DictReader(open(path_or_buf, encoding="utf-8"))
    for r in reader:
        rows.append(AuditRow(
            prompt=r.get("prompt", ""),
            model=(r.get("model") or "gpt-4o").strip(),
            out_tokens=int(float(r.get("out_tokens") or 300)),
            count=int(float(r.get("count") or 1)),
        ))
    return [r for r in rows if r.prompt.strip()]
