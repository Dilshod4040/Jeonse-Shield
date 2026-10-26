# 6-Week Plan

**D** = Dilshodbek · **R** = Rustambek · **G** = Gofir. Tick boxes as you finish (edit on GitHub → commit).

## Week 0 — Setup (by Oct 27)
- [ ] D: Get an Anthropic or OpenAI API key; create a LangSmith account
- [ ] R: Apply for data.go.kr keys: 국토교통부 연립다세대/오피스텔/아파트 **매매 실거래가** APIs + 건축물대장 API; create a Kakao Developers REST key
- [ ] D, R, G: Install Python, Git, VS Code; clone the repo; run the tests (see README)

## Week 1 — Data & rules (Oct 26 – Nov 1)
- [ ] D: Write `docs/risk_rules_table.md` — every rule, threshold and its official source (HUG / MOLIT)
- [ ] R: Get ~20 real registries from IROS (iros.go.kr) for Seoul villas / officetels → `data/registries/` (private)
- [ ] G: Collect legal sources into `data/legal/` and fill `data/legal/sources.csv`
- [ ] D + G: Create 20 synthetic fraud cases in `data/synthetic/`
- **Result:** data folder complete, rule table, 40 cases listed in `eval/cases.csv`

## Week 2 — Knowledge base & document extraction (Nov 2 – 8)
- [ ] D: Legal knowledge base (chunk → BGE-M3 → ChromaDB) + `legal_rag_agent.py`
- [ ] R: `document_agent.py`: registry PDF → `RegistryData`; measure field accuracy on the 20 real registries
- [ ] G: Label all 40 cases (safe / caution / danger) using the rule table
- **Result:** extraction accuracy number; labels done

## Week 3 — Tools & risk engine (Nov 9 – 15)
- [ ] D: Finalise `rules/risk_rules.py` thresholds + `risk_analyst.py`
- [ ] R: `real_transaction_api.py`, `building_register_api.py`, `geocode.py`, `market_agent.py`
- [ ] G: Write 30 legal test questions and check the RAG agent's answers
- **Result:** one case runs end-to-end from the command line

## Week 4 — Orchestration & app (Nov 16 – 22)
- [ ] D: `supervisor.py` LangGraph graph, parallel agents, verifier loop, PII masking
- [ ] R: Streamlit app: upload → confirm data → report → follow-up chat; PDF report
- [ ] G: Review Uzbek / Russian / English output; log translation errors
- **Result:** working prototype

## Week 5 — Evaluation (Nov 23 – 29)
- [ ] D: Run 40 cases vs. single-prompt LLM baseline; compute metrics
- [ ] R: Fix failures; clean code; complete README
- [ ] G: Results charts and tables; draft the report's method section
- **Result:** results table

## Week 6 — Final delivery (Nov 30 – Dec 6)
- [ ] D: Final report; lead the presentation
- [ ] R: 3–5 minute demo video
- [ ] G: Slides; proofread the report
- **Result:** submission
