"""billtrim — the AI Bill Audit. Public demo + full tier (signup + own key)."""
import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ab_brand import apply_brand, footer, hero  # noqa: E402
from billtrim.engine import (DEFAULT_PRICES, audit, compress, load_log_csv,  # noqa: E402
                             route)
from gatekit import call_llm, signup_and_key_gate  # noqa: E402

TOOL = "billtrim"

apply_brand("billtrim — AI Bill Audit", "💸")
hero(
    "billtrim — the AI Bill Audit",
    "A smart meter for your AI spend: same answers, smaller bill. "
    "Upload your usage log and watch three levers — cache, routing, compression — "
    "put a dollar figure on the waste. Rules decide; nothing here calls a model.",
    chips=["GPTCache 2311.16035", "RouteLLM 2406.18665", "LLMLingua 2310.05736",
           "45–79% combined savings band (Local-Splitter 2604.12301)"],
)

cfg = signup_and_key_gate(
    TOOL,
    "The free demo runs on a bundled sample log. Unlock to audit YOUR export "
    "and run the live same-answer-cheaper test with your own key.",
)
full = cfg is not None

st.markdown("---")
src = st.sidebar.radio("Data source", ["Sample log (demo)"] + (["Upload my log"] if full else []),
                       help="CSV columns: prompt, model, out_tokens, count")
st.sidebar.caption("Models priced (per 1M tokens, editable in src): "
                   + ", ".join(DEFAULT_PRICES))
mult = st.sidebar.number_input("Scale to monthly volume (×)", 1, 10000, 30,
                               help="Sample = one day of traffic? Set ×30 for the monthly meter.")

rows = None
if src == "Upload my log":
    up = st.file_uploader("Usage log CSV", type=["csv"])
    if up:
        rows = load_log_csv(io.StringIO(up.getvalue().decode("utf-8", "replace")))
if rows is None:
    rows = load_log_csv(str(ROOT / "examples" / "sample_usage_log.csv"))
    if src == "Upload my log":
        st.info("Waiting for upload — showing the sample meanwhile.")

rep = audit(rows)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Baseline spend", f"${rep['baseline']*mult:,.2f}")
c2.metric("After billtrim", f"${rep['optimized']*mult:,.2f}")
c3.metric("Saved", f"${rep['saved']*mult:,.2f}", f"{rep['saved_pct']}%")
c4.metric("Cache hit rate",
          f"{rep['cache_stats']['hits']}/{rep['cache_stats']['hits']+rep['cache_stats']['misses']}")

lv = rep["levers"]
st.markdown("#### Where the savings come from")
lever_df = pd.DataFrame({
    "lever": ["Cache (repeat questions)", "Routing (easy→cheap model)", "Compression (shorter prompts)"],
    "saved_usd": [lv["cache"]*mult, lv["routing"]*mult, lv["compression"]*mult],
}).set_index("lever")
st.bar_chart(lever_df, color="#8b5cf6")

st.markdown("#### Call-by-call detail" + ("" if full else " (top 10 — unlock for all)"))
det = pd.DataFrame(rep["detail"])
det["cost_before"] = (det["cost_before"]*mult).round(4)
det["cost_after"] = (det["cost_after"]*mult).round(4)
st.dataframe(det if full else det.head(10), use_container_width=True)

if full:
    st.download_button("⬇️ Download audit report (CSV)",
                       det.to_csv(index=False).encode(),
                       "billtrim_audit_report.csv", "text/csv")
    if cfg.get("provider") != "owner" and cfg.get("key"):
        st.markdown("#### 🔴 Live test — same answer, cheaper call")
        q = st.text_area("Try a prompt", "Summarize: our Q2 revenue grew 18% on upsells "
                                         "while churn fell to 2.1%.")
        if st.button("Run compressed + routed"):
            r = route(q)
            c = compress(q)
            with st.spinner(f"Routing to **{r.tier}** tier "
                            f"({', '.join(r.reasons) or 'no strong signals'}) · "
                            f"prompt {c.tokens_before}→{c.tokens_after} tokens"):
                try:
                    ans = call_llm(cfg, "Answer concisely.", c.compressed)
                    st.success(ans)
                    st.caption(f"Sent the {c.ratio:.0%}-smaller prompt to the "
                               f"{r.tier} tier — that is the whole trick.")
                except Exception as e:  # noqa: BLE001
                    st.error(f"Provider call failed: {e}")

with st.expander("Methodology & honest limits"):
    st.markdown(
        "- **Rules decide, models explain.** The audit itself makes zero AI calls; "
        "your data never leaves the app.\n"
        "- **Cache**: normalized + fuzzy match with a false-hit guard "
        "(ratio ≥ 0.93 AND token-overlap ≥ 0.60). Distinct questions must never merge — "
        "that's a verify.py gate.\n"
        "- **Routing**: weighted rule classifier (code, reasoning, stakes, length → premium; "
        "classify/extract/reformat → cheap). The 45–79% headline band is the papers' "
        "workload, not a promise — your log is the only number that matters.\n"
        "- **Compression**: deterministic shrink that freezes money, dates, IDs, URLs, "
        "emails, code and quotes verbatim (verify.py plants facts and fails if one is lost).\n"
        "- Prices per 1M tokens are editable and drift — re-check vendor pages.\n"
        "- Run `python verify.py` yourself: 9 planted-ground-truth gates."
    )

footer("billtrim")
