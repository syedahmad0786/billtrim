# billtrim — the AI Bill Audit 💸

**Falsifiable claim, first line:** run `python verify.py` — planted duplicate
questions must be caught by the cache with **zero false hits** on a planted
distinct set, planted easy/hard prompts must route to the right model tier,
compression must cut **≥25%** while preserving **every** planted fact
(money, dates, order IDs, URLs, emails), and the end-to-end audit math must
reconcile to the cent — or the build fails.

**What it is:** a smart meter for AI spend. Upload your API usage log; three
deterministic levers put a dollar figure on the waste:

| Lever | Idea from | What it does here |
|---|---|---|
| Cache | GPTCache (2311.16035, up to 68.8% fewer calls) | repeat/near-repeat questions cost $0 |
| Routing | RouteLLM (2406.18665, >2× savings at 95% quality) | easy tasks move to the cheap model |
| Compression | LLMLingua (2310.05736, up to 20×) | prompts shrink; facts frozen verbatim |

Combined band from Local-Splitter (2604.12301): **45–79% of cloud tokens** on
their workloads. Your log is the only number that matters — that's why the
meter exists. **Zero model calls in the audit path**: math decides, your data
stays put.

## Run it

```bash
pip install -r requirements.txt
python verify.py                      # 9 planted-ground-truth gates
streamlit run demo/streamlit_app.py   # the dollar meter
```

Log format (CSV): `prompt, model, out_tokens, count`.

## Two tiers

- **Public demo** — bundled sample log, top-10 detail, no export.
- **Full (free, bring your own key)** — sign up (email + a little about your
  business), add your own Groq/OpenAI/Anthropic key, then: upload your real
  log, full detail, CSV report export, and a live *same-answer-cheaper* test.
  Keys live only in the browser session — never stored, never logged.

Streamlit secrets (owner): `AHMAD_FULL` unlock passphrase ·
`LEADS_WEBHOOK_URL` (n8n/Make) or `SUPABASE_URL`+`SUPABASE_SERVICE_KEY` for
lead capture.

## Honest limits

Lite, rules-first implementations — not the papers' trained routers or
compressors. Prices per 1M tokens are editable in `src/billtrim/engine.py`
and drift; verify against vendor pages. The 82.5% on the sample log is the
sample log, not your workload.

---
Built by [Ahmad Bukhari](https://ahmadbukhari.com) — Agentic AI & Enterprise
Automation Architect · [Book a call](https://calendly.com/ahmadbukhari4245)
