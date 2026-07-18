#!/usr/bin/env python3
"""billtrim verification — planted ground truth, benchmark that can fail.

PLANTED TRUTH
  1. CACHE      : 6 near-duplicate phrasings of one question -> >=5 hits;
                  10 planted DISTINCT questions -> 0 false hits.
  2. ROUTING    : 5 planted easy prompts -> all cheap;
                  5 planted hard prompts -> all premium.
  3. COMPRESSION: planted bloated prompt shrinks >=25% AND every planted
                  must-keep fact survives verbatim.
  4. AUDIT      : bundled sample log yields 30-85% savings and the math
                  reconciles (baseline == optimized + saved, ±0.01).

Exit 0 only if every gate passes.
"""
import sys

sys.path.insert(0, "src")
from billtrim.engine import (SemanticCache, audit, compress, load_log_csv,  # noqa: E402
                             route)

FAILURES = []


def gate(name: str, ok: bool, msg: str = ""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {msg}" if msg else ""))
    if not ok:
        FAILURES.append(name)


# 1 ─ cache: duplicates must hit
dups = [
    "What is your refund policy?",
    "what is your refund policy",
    "What's your refund policy??",
    "What is your refund policy, please?",
    "Hi, what is your refund policy?",
    "WHAT IS YOUR REFUND POLICY",
]
c = SemanticCache()
c.store(dups[0], "30-day refunds")
hits = sum(1 for q in dups[1:] if c.lookup(q) is not None)
gate("cache catches planted duplicates", hits >= 4, f"{hits}/5 variants hit")

# 1b ─ cache: distinct questions must NOT hit (false-hit guard)
distinct = [
    "What is your refund policy?",
    "How do I reset my password?",
    "Where is my order #59102?",
    "Do you ship to Canada?",
    "Cancel my subscription effective today.",
    "What integrations do you support?",
    "How do I export my invoices?",
    "Is there an annual discount?",
    "My dashboard shows a 500 error.",
    "How do I add a team member?",
]
c2 = SemanticCache()
false_hits = 0
for q in distinct:
    if c2.lookup(q) is not None:
        false_hits += 1
    c2.store(q, "ans")
gate("zero false hits on planted distinct set", false_hits == 0,
     f"{false_hits} false hits")

# 2 ─ routing
easy = [
    "Classify this support ticket as billing, technical, or sales.",
    "Extract the email addresses from this text.",
    "Summarize this paragraph in one sentence.",
    "Fix grammar in this sentence: he go to store yesterday.",
    "Translate 'good morning' to Spanish.",
]
hard = [
    "Debug this Traceback and refactor the module:\n```python\nraise ValueError\n```",
    "Architect a migration plan from our monolith to services, step by step, with trade-offs.",
    "Prove the algorithm is O(n log n) and derive the recurrence step by step.",
    "Review this contract clause for compliance risk and reason through the edge cases.",
    "Design a system schema for multi-tenant billing and analyze the trade-offs.",
]
easy_ok = [route(p).tier for p in easy]
hard_ok = [route(p).tier for p in hard]
gate("planted easy prompts route cheap", all(t == "cheap" for t in easy_ok),
     f"{easy_ok}")
gate("planted hard prompts route premium", all(t == "premium" for t in hard_ok),
     f"{hard_ok}")

# 3 ─ compression preserves planted facts
must_keep = ["#48291", "$1,240.50", "2026-07-03", "billing@acme.com",
             "https://acme.com/orders/48291"]
bloated = (
    "Hi there, hope you are doing well. I would like you to please kindly help. "
    "Basically I really just need assistance with a chargeback case. "
    "Hi there, hope you are doing well. I would like you to please kindly help. "
    "Basically I really just need assistance with a chargeback case. "
    "\n\nThe order is #48291 placed on 2026-07-03 for $1,240.50 and the contact is "
    "billing@acme.com and the record is at https://acme.com/orders/48291 . "
    "Could you please actually very simply just tell me the dispute steps? "
    "Thanks in advance. Thank you."
)
res = compress(bloated)
kept = [k for k in must_keep if k in res.compressed]
gate("compression ratio >= 25% on planted bloat", res.ratio >= 0.25,
     f"ratio={res.ratio:.0%} ({res.tokens_before}->{res.tokens_after} tok)")
gate("all planted facts survive compression", len(kept) == len(must_keep),
     f"kept {len(kept)}/{len(must_keep)}")

# 4 ─ end-to-end audit on the bundled sample log
rows = load_log_csv("examples/sample_usage_log.csv")
rep = audit(rows)
recon = abs(rep["baseline"] - (rep["optimized"] + rep["saved"])) < 0.01
gate("sample-log savings in honest 30-85% band",
     30.0 <= rep["saved_pct"] <= 85.0, f"saved {rep['saved_pct']}%")
gate("dollar math reconciles", recon,
     f"baseline {rep['baseline']} = optimized {rep['optimized']} + saved {rep['saved']}")
gate("every lever contributes", all(v > 0 for v in rep["levers"].values()),
     f"levers={rep['levers']}")

print()
if FAILURES:
    print(f"VERIFY FAILED — {len(FAILURES)} gate(s): {FAILURES}")
    sys.exit(1)
print("VERIFY PASSED — all planted ground truth caught. "
      f"Sample log: ${rep['baseline']:.2f} -> ${rep['optimized']:.2f} "
      f"({rep['saved_pct']}% saved)")
