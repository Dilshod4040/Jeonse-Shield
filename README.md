# 🛡️ Jeonse Shield

**A multilingual multi-agent AI system that detects jeonse fraud risk before tenants sign.**
Generative AI (생성형AI) course project — Sejong University.

| Member | Main responsibility |
|---|---|
| Juraev Dilshodbek | Supervisor workflow, risk & verifier agents, evaluation |
| Rakhimov Rustambek | Document extraction, public-data API tools, Streamlit UI |
| Toshpulatov Gofir | Legal knowledge base verification, test-case review, multilingual review |

📄 [Proposal](docs/proposal.pdf) · 📅 [Plan](docs/PLAN.md) · 📊 [Evaluation](eval/README.md)

![Architecture](docs/architecture.png)

## Requirements
- **Python 3.11 or newer** (tested with 3.13 on Windows 11) and Git.
- Dependencies are in `requirements.txt` (anthropic, langgraph, langsmith, pydantic, pdfplumber,
  scikit-learn, pandas, streamlit, requests, matplotlib, python-dotenv). No GPU and **no model or data
  downloads** are needed: the model runs through the Anthropic API, and the 30 synthetic test registries and
  the legal knowledge base are included in `data/`.
- **API keys** go in `.env` (copy `.env.example`; never commit `.env`):
  `ANTHROPIC_API_KEY` for AI mode; optional `DATA_GO_KR_API_KEY` + `KAKAO_REST_API_KEY` for live prices;
  optional `LANGSMITH_API_KEY` for tracing. With no keys at all the app still runs in offline mode.

## Quick start
```bash
git clone https://github.com/Dilshod4040/Jeonse-Shield.git
cd Jeonse-Shield
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env  → paste ANTHROPIC_API_KEY
python scripts/check_setup.py     # checks packages and the key
python -m unittest discover tests # 20 tests, all offline
python scripts/test_live_api.py   # optional: checks the data.go.kr + Kakao keys
streamlit run app/streamlit_app.py
```
In the app, pick a **synthetic test case** in the sidebar (e.g. `S05 · Trust registration`), click
**Read the registry**, review the table, tick the checkbox, click **Approve & analyse**.
Without an API key the app runs in **offline mode** (rule-based extraction, template explanations).

## Demo (about 3 minutes, synthetic case V05)
1. Start the app (`streamlit run app/streamlit_app.py`) and check the sidebar shows **AI mode: Claude**.
2. Sidebar: **Report language** = English; **Load a sample registry** = `V05 · Trust registration`
   (the deposit fills in automatically).
3. Click **📄 Read the registry**: Claude extracts the entries in a few seconds, including the **신탁** (trust)
   row that the rule-based parser misses in this layout.
4. Tick **"I have checked these entries…"** and click **✅ Approve & analyse** (human-in-the-loop step).
5. Report: **DANGER** although the debt ratio is only 42% — the trust registration is the risk. Open a finding
   to see its evidence (갑구 3), then the next steps and protective clauses (특약).
6. Open **🔎 Agent trace** to see each agent, the verifier's check and any re-check loop.
7. In **4 · Ask a question** type: *The landlord says the trust is just a formality. Can I still sign?* —
   the answer cites `[RISK-TRUST]`.
8. Optional: switch the language to **O'zbekcha** and click **Approve & analyse** again.

Backup if a service or the network fails: the 2-minute recording `docs/demo/JeonseShield_demo.mp4`, the
offline HTML reports in `docs/demo/`, or `python scripts/analyze.py --backup` to regenerate them.

## How it works
| # | Agent | What it does | Where |
|---|---|---|---|
| ① | Supervisor | Checks inputs, asks for what is missing, runs the LangGraph workflow | `agents/supervisor.py` |
| ② | Document | Claude reads the registry (PII masked) into structured data; rule parser as fallback | `agents/document_agent.py` |
| ③ | Market | Value range from comparable sales: real addresses use the live MOLIT API, synthetic test addresses their simulated sales | `agents/market_agent.py` |
| ④ | Legal RAG | Retrieves law & HUG/MOLIT passages, answers follow-up questions with citations | `agents/legal_rag_agent.py` |
| ⑤ | Risk Analyst | Python rules compute every number; Claude explains each finding | `rules/risk_rules.py`, `agents/risk_analyst.py` |
| ⑥ | Verifier | Rejects explanations with unverified numbers + LLM-as-judge; escalates danger/low confidence | `agents/verifier.py` |
| ⑦ | Report | Builds and translates the report (EN / UZ / KO / RU / VI); HTML download | `agents/report_agent.py` |

**Human in the loop:** (1) the tenant reviews and corrects the extracted registry data and must
approve before any analysis; (2) danger or low-confidence results are escalated to HUG (1566-9009)
or legal aid (132); (3) the supervisor asks the tenant for missing documents.

## Observability (LangSmith)
With `LANGSMITH_TRACING=true` and a free `LANGSMITH_API_KEY` in `.env`, every analysis appears in
[smith.langchain.com](https://smith.langchain.com) (project `jeonse-shield`) as a tree of named runs —
② Document → ③ Market ∥ ④ Legal RAG → ⑤ Risk rules + Risk Analyst → ⑥ Verifier (and the re-check loop) → ⑦ Report —
with every Claude prompt, answer, token count, latency and error. PDF bytes are never sent. Off by default;
use synthetic or anonymised registries while tracing is on (`jeonse_shield/tracing.py`).

![LangSmith trace of one analysis](docs/langsmith_trace.jpg)

*One real trace (synthetic registry): LangGraph nodes with our named agents inside; the Claude call took 3.1 s and 2.2K tokens.*

## Implemented vs. planned
| Feature | Status |
|---|---|
| LangGraph workflow (parallel market ∥ legal, verifier re-check loop) | ✅ implemented |
| Claude document extraction with structured output + PII masking | ✅ implemented (needs API key) |
| Rule-based extraction fallback / offline mode | ✅ implemented |
| Risk rules (ratio, 압류/가압류/가처분/신탁/경매, recent owner change) | ✅ implemented, 20 unit tests |
| Legal RAG (20 curated passages, TF-IDF + keyword hybrid) | ✅ implemented — passages to be verified by Gofir |
| Verifier (number check + LLM-as-judge) and escalation | ✅ implemented |
| Multilingual report + follow-up Q&A | ✅ implemented (needs API key) |
| Streamlit app with human review step | ✅ implemented |
| LangSmith tracing of every agent step and Claude call | ✅ implemented (optional, off by default) |
| Evaluation on 30 synthetic registries, 2 layouts, 3 methods | ✅ implemented and run with Claude |
| Live data.go.kr price API + Kakao geocoding | ✅ implemented and tested live (4 Dec 2026: 448 Gwanak-gu officetel sales; cancelled deals excluded) |
| BGE-M3 embeddings + ChromaDB | ⏳ planned (TF-IDF used now) |
| Real (anonymised) registries, OCR for scanned PDFs, building register check | ⏳ planned |

## Evaluation — 30 synthetic registries, 3 methods (Claude Sonnet, 3 Dec 2026)
| Method | Layout | Cases | Field acc. | Label acc. | Danger recall | Red-flag recall | s / case |
|---|---|---|---|---|---|---|---|
| **Jeonse Shield (agents)** | A — standard tables | 20 | **1.00** | **1.00** | **1.00** | **1.00** | 9.4 |
| **Jeonse Shield (agents)** | B — reformatted | 10 | **1.00** | **1.00** | **1.00** | **1.00** | 10.0 |
| Single-prompt LLM | A | 20 | 0.95* | 0.75 | 0.80 | 1.00 | 6.6 |
| Single-prompt LLM | B | 10 | 0.90* | 0.90 | 1.00 | 1.00 | 6.7 |
| Rules only (no AI) | A | 20 | 1.00 | 1.00 | 1.00 | 1.00 | 0.3 |
| Rules only (no AI) | B | 10 | 0.00 | 0.20 | **0.00** | 0.00 | 0.2 |

\* baseline scored on red flags only (it returns no structured fields).

![Danger recall](eval/results/danger_recall.png)

**Observations**
- The rules-only parser is perfect on the layout it was written for and fails completely on a new
  layout — dangerous registries look clean. The LLM Document agent handles both layouts.
- The single-prompt LLM finds the red flags but misjudges the **numbers and dates**: it missed a 가압류
  danger case (S07), a 깡통전세 ratio of 85% (S11), and rated recent owner changes (S09, S16) and a
  73% ratio (S19) as safe. Separating extraction (LLM) from calculation (code) fixes this.
- Cost of accuracy: ~10 s per case vs ~7 s for the single prompt.

**Limitations (be honest in the presentation):** the 30 cases are synthetic and written by the team,
and the labels follow the same HUG/MOLIT rules that the risk engine implements — so the evaluation
mainly measures *extraction robustness and reasoning reliability*, not whether the thresholds are right.
Next step: anonymised real registries labelled by a licensed agent.

## Project structure
```
jeonse_shield/   agents/, tools/, rules/, schemas.py, llm.py, config.py
app/             Streamlit app
data/            synthetic/ (30 test registries + ground truth), legal/kb.jsonl, registries/ (private, git-ignored)
eval/            run_eval.py, results/
scripts/         analyze.py (CLI + backup reports), check_setup.py, make_sample_registries.py
docs/            proposal, plan, architecture, demo/ backup reports
```

## Safety
All test data is synthetic (가상 데이터). Never commit `.env` or real registries. Jeonse Shield gives
decision support, not legal advice.
