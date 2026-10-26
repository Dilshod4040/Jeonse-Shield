# Evaluation (Week 5)
- `cases.csv` — 40 cases (20 real `R…`, 20 synthetic `S…`). Labels: safe / caution / danger,
  assigned by Gofir using the rule table in `docs/risk_rules_table.md`.
- Metrics: extraction accuracy (≥95%), label agreement (≥85%), critical red-flag recall (100%),
  time per report (<2 min). Baseline: the same cases sent to a single-prompt LLM.
