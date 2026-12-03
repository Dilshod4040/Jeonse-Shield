"""Jeonse Shield web app.   Run:  streamlit run app/streamlit_app.py

Flow: 1 Upload → 2 Review & approve extracted data (human-in-the-loop) → 3 Report → 4 Ask questions
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jeonse_shield import config  # noqa: E402
from jeonse_shield.agents import document_agent, legal_rag_agent, report_agent  # noqa: E402
from jeonse_shield.agents.supervisor import run_analysis  # noqa: E402
from jeonse_shield.llm import get_llm  # noqa: E402
from jeonse_shield.schemas import RegistryData  # noqa: E402
from jeonse_shield.tracing import status as tracing_status  # noqa: E402

st.set_page_config(page_title="Jeonse Shield", page_icon="🛡️", layout="wide")
ss = st.session_state


@st.cache_resource
def _cached_llm():
    return get_llm()


def _llm():
    llm = _cached_llm()
    if llm is None:  # never remember "offline": the key may have been added since the app started
        _cached_llm.clear()
    return llm


@st.cache_data
def _cases():
    path = config.SYNTHETIC / "cases.json"
    return {c["case_id"]: c for c in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {}


llm = _llm()
cases = _cases()

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    language = st.selectbox("Report language", list(config.LANGUAGES), index=1)
    st.divider()
    if llm:
        st.success(f"AI mode: Claude ({llm.model})")
    else:
        st.warning("Offline mode: no API key — rule-based extraction and template explanations")
    st.caption("Price data: " + ("live data.go.kr API" if config.key("DATA_GO_KR_API_KEY") and config.key("KAKAO_REST_API_KEY")
                                 else "simulated sample data / your estimate"))
    st.caption("LangSmith tracing: " + tracing_status())
    st.divider()
    st.subheader("🧪 Synthetic test cases")
    sample = st.selectbox("Load a sample registry", ["—"] + list(cases),
                          format_func=lambda c: c if c == "—" else f"{c} · {cases[c]['note']}")
    st.caption("All sample data is invented (가상 데이터).")

st.title("🛡️ Jeonse Shield")
st.caption("Pre-signing jeonse safety check — multi-agent AI. Decision support, not legal advice.")

# ---------------------------------------------------------------- step 1: upload
st.header("1 · Upload")
c1, c2 = st.columns(2)
with c1:
    upload = st.file_uploader("Property registry (등기부등본) PDF", type=["pdf"])
with c2:
    default_dep = cases[sample]["deposit_krw"] / 1e6 if sample != "—" else 0.0
    deposit_m = st.number_input("Jeonse deposit (₩ million)", min_value=0.0, step=10.0, value=default_dep)
    manual_m = st.number_input("Your estimate of the market value (₩ million, optional)", min_value=0.0, step=10.0)

pdf_bytes, source_name = None, None
if upload is not None:
    pdf_bytes, source_name = upload.getvalue(), upload.name
elif sample != "—":
    pdf_bytes, source_name = (config.SYNTHETIC / "pdf" / f"{sample}.pdf").read_bytes(), f"{sample}.pdf"
today = date.fromisoformat(cases[sample]["analysis_date"]) if (sample != "—" and upload is None) else date.today()

if source_name != ss.get("source_name"):  # new document -> reset the flow
    for k in ("registry", "method", "state", "chat"):
        ss.pop(k, None)
    ss.source_name = source_name

if pdf_bytes and st.button("📄 Read the registry", type="primary"):
    with st.spinner("Document agent is reading the registry…"):
        t = time.time()
        reg, method = document_agent.run(pdf_bytes, llm)
        ss.registry, ss.method, ss.extract_s = reg, method, round(time.time() - t, 1)
        ss.pop("state", None)

# ---------------------------------------------------------------- step 2: human review
if "registry" in ss:
    st.header("2 · Review the extracted data  👤")
    st.info(f"Extracted with **{ss.method}** in {ss.extract_s}s. Please compare with your registry and "
            "correct any mistakes before the analysis runs. Nothing is analysed until you approve.")
    reg: RegistryData = ss.registry
    a1, a2, a3 = st.columns([3, 1, 1])
    address = a1.text_input("Address", reg.address)
    btype = a2.text_input("Building type", reg.building_type or "")
    area = a3.number_input("Area (m²)", value=float(reg.area_m2 or 0.0), step=0.1)
    df = pd.DataFrame([{**e.model_dump(), "registered_on": str(e.registered_on or "")} for e in reg.entries],
                      columns=["section", "rank", "entry_type", "registered_on", "amount_krw", "holder", "cancelled"])
    edited = st.data_editor(df, num_rows="dynamic", width="stretch", key=f"editor_{ss.source_name}",
                            column_config={"section": st.column_config.SelectboxColumn(options=["표제부", "갑구", "을구"]),
                                           "amount_krw": st.column_config.NumberColumn("채권최고액 (₩)", format="%d"),
                                           "cancelled": st.column_config.CheckboxColumn("cancelled (말소)")})
    ok = st.checkbox("I have checked these entries against the registry")
    if st.button("✅ Approve & analyse", type="primary", disabled=not ok or deposit_m <= 0):
        rows = []
        for r in edited.to_dict("records"):
            r = {k: (None if (v is None or (isinstance(v, float) and pd.isna(v)) or v == "") else v) for k, v in r.items()}
            r["cancelled"] = bool(r.get("cancelled"))
            if r.get("rank") is not None:
                r["rank"] = str(r["rank"]).removesuffix(".0")
            if r.get("amount_krw") is not None:
                r["amount_krw"] = int(r["amount_krw"])
            if r.get("section") and r.get("entry_type"):
                rows.append(r)
        confirmed = RegistryData(address=address, building_type=btype or None, area_m2=area or None,
                                 current_owner=reg.current_owner, entries=rows)
        with st.spinner("Agents are working: market ∥ legal → risk → verifier → report…"):
            ss.state = run_analysis(registry=confirmed, registry_confirmed=True, deposit_krw=int(deposit_m * 1e6),
                                    manual_value_krw=int(manual_m * 1e6) or None, language=language,
                                    today=today, llm=llm)
            ss.state["extraction_method"] = f"{ss.method} + user review"
    if deposit_m <= 0:
        st.caption("Enter the deposit amount to enable the analysis.")

# ---------------------------------------------------------------- step 3: report
if "state" in ss and ss.state.get("report"):
    s, r = ss.state, ss.state["report"]
    st.header("3 · Report")
    {"danger": st.error, "caution": st.warning, "safe": st.success}[r["level"]](r["headline"])
    L = report_agent.labels(r.get("language", "English"))
    m1, m2, m3 = st.columns(3)
    m1.metric(L["ratio"], f"{r['ratio']:.0%}" if r["ratio"] is not None else "n/a")
    m2.metric(L["market"], f"₩{r['market']['mid_krw'] / 1e6:,.0f}M" if r["market"] else "n/a",
              help=s.get("market_note", ""))
    m3.metric("Senior debt (근저당)", f"₩{s['registry'].senior_debt_krw() / 1e6:,.0f}M")
    if r["escalate"]:
        st.warning("⚠️ " + r["escalation_text"])
    st.subheader(L["findings"])
    for f in r["findings"]:
        icon = {"danger": "🔴", "caution": "🟡", "safe": "🟢"}[f["level"]]
        with st.expander(f"{icon} {f['fact']}", expanded=f["level"] != "safe"):
            st.write(f["explanation"])
            st.caption(f"{L['evidence']}: {f['evidence']}")
    st.subheader(L["todo"])
    for i, a in enumerate(r["actions"], 1):
        st.write(f"{i}. {a}")
    st.subheader(L["clauses"])
    for c in r["clauses"]:
        with st.expander(c["title"]):
            st.write(c["text"])
    st.caption(L["sources"] + ": " + "; ".join(f"[{x['id']}] {x['source']}" for x in r["sources"]))
    st.caption(r["disclaimer"])
    d1, d2 = st.columns(2)
    d1.download_button("⬇️ Download report (HTML)", report_agent.to_html(r), "jeonse_shield_report.html", "text/html")
    d2.download_button("⬇️ Download report (JSON)", json.dumps(r, ensure_ascii=False, indent=1, default=str),
                       "jeonse_shield_report.json", "application/json")
    with st.expander("🔎 Agent trace (how the agents worked)"):
        st.table(pd.DataFrame(s["log"]).set_index("agent"))
        st.caption(f"Extraction: {s.get('extraction_method')} · explanations: {s.get('explain_method')} · "
                   f"verifier: {s['verification']['status']}")

    # ------------------------------------------------------------ step 4: follow-up Q&A
    st.header("4 · Ask a question")
    ss.setdefault("chat", [])
    for role, text in ss.chat:
        st.chat_message(role).write(text)
    q = st.chat_input("e.g. What is 신탁 and why is it dangerous for me?")
    if q:
        summary = f"Level {r['level']}; " + "; ".join(f["fact"] for f in r["findings"])
        with st.spinner("Legal RAG agent is searching…"):
            ans = legal_rag_agent.answer(q, llm, language, summary)
        text = ans["answer"]
        if not llm:
            text += "\n\n" + "\n\n".join(f"**[{p['id']}] {p['title']}** — {p['text']}" for p in ans["passages"])
        else:
            text += "\n\n_Sources: " + ", ".join(f"[{p['id']}]" for p in ans["passages"]) + "_"
        ss.chat += [("user", q), ("assistant", text)]
        st.rerun()
