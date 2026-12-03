# Plan to the final presentation (deadline: 24 December 2026)

**D** = Dilshodbek · **R** = Rustambek · **G** = Gofir. Tick boxes on GitHub as you finish.
The prototype code is in the repo (see README → "Implemented vs. planned").

## Week A — Run it and get the AI working (Dec 4 – 10)
- [ ] D, R, G: Accept the GitHub invitation, `git pull`, install requirements, run `python -m unittest discover tests` (expect OK)
- [ ] D: Buy Anthropic API credit (~$10), create 3 keys (one per member), put yours in `.env`, run `python scripts/check_setup.py`
- [ ] D, R, G: Run the app (`streamlit run app/streamlit_app.py`) on cases S04, S05, S08, S16, V05; note anything confusing
- [ ] D: Run `python eval/run_eval.py` with the key → commit `eval/results/` (agent vs. baseline vs. rules)
- [ ] G: Verify every passage in `data/legal/kb.jsonl` against law.go.kr / khug.or.kr; correct numbers; fill the Source column in `docs/risk_rules_table.md`

## Week B — Improve and test (Dec 11 – 17)
- [ ] R: Get data.go.kr + Kakao keys; test `tools/real_transaction_api.py` with one real address; fix field names if needed
- [ ] R: App polish (clear labels, mobile check); add an OCR note or a scanned-PDF test
- [ ] D: Look at every wrong case in `eval/results/per_case.csv`; improve the Document agent prompt; re-run the evaluation
- [ ] G: Review Uzbek / Korean / Russian reports for 5 cases; list translation errors; ask 3 friends to try the app and note feedback
- [ ] D: `python scripts/analyze.py --backup --lang "O'zbekcha"` → backup reports for the presentation

## Week C — Presentation (Dec 18 – 24)
- [ ] D, R, G: Slides (problem & users · architecture & human review · demo · evaluation · limitations · team)
- [ ] R: 2–3 minute screen recording of the demo (backup if the network fails)
- [ ] D, R, G: Two full rehearsals; everyone can explain every part and answer questions
- [ ] Never show `.env` or keys on screen; use only synthetic cases
