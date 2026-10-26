# 🛡️ Jeonse Shield

**A multilingual multi-agent AI system that detects jeonse fraud risk before tenants sign.**
Generative AI (생성형AI) course project — Sejong University.

| Member | Main responsibility |
|---|---|
| Juraev Dilshodbek | Supervisor, risk & verifier agents, legal RAG, evaluation |
| Rakhimov Rustambek | Document extraction, public-data API tools, Streamlit UI |
| Toshpulatov Gofir | Legal knowledge collection, test-case labelling, multilingual review |

📄 Proposal: [`docs/proposal.pdf`](docs/proposal.pdf) · 📅 Plan: [`docs/PLAN.md`](docs/PLAN.md)

![Architecture](docs/architecture.png)

## How it works
1. The tenant uploads the property registry (등기부등본) and the draft contract, and enters the address and deposit.
2. **Document agent** turns the registry into structured data; **Market agent** estimates the value from real transactions; **Legal RAG agent** finds the relevant law.
3. **Risk Analyst** computes the ratios in Python (`jeonse_shield/rules/risk_rules.py`) and explains them.
4. **Verifier** checks that every finding cites a source, then the report is produced in the tenant's language.

## Project structure
```
jeonse_shield/
  agents/      supervisor, document, market, legal_rag, risk_analyst, verifier
  tools/       data.go.kr APIs, Kakao geocoding, PII masking
  rules/       deterministic risk rules (no LLM math)
  schemas.py   shared Pydantic data models
app/           Streamlit web app
data/          legal sources, synthetic cases, private registries (git-ignored)
eval/          40-case evaluation set and metrics
tests/         unit tests
docs/          proposal, plan, architecture, risk-rule table
```

## Setup (each member, once)
1. Install **Python 3.11+**, **Git** and **VS Code**.
2. Clone and create a virtual environment:
   ```bash
   git clone https://github.com/Dilshod4040/jeonse-shield.git
   cd jeonse-shield
   python -m venv .venv
   # Windows:     .venv\Scripts\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and paste your API keys. **Never commit `.env`.**
4. Check that everything works:
   ```bash
   python -m unittest discover tests
   streamlit run app/streamlit_app.py
   ```

## Team workflow
- One branch per task: `git checkout -b rustam/document-agent`
- Commit small and often, push, then open a **Pull Request**; another member reviews before merging into `main`.
- Never push real registries or keys — `.gitignore` blocks them, so don't override it.
- Meetings: **Monday** (plan the week) and **Thursday** (demo progress).

## Disclaimer
Jeonse Shield gives decision support, not legal advice. High-risk results are referred to HUG or legal aid.
