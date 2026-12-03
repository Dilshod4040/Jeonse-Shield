"""① Supervisor: the LangGraph workflow that coordinates all agents.

    START → supervisor ─(missing inputs)→ END  (asks the user)
                │
            document ──┬──> market ──┐
                       └──> legal  ──┴──> risk ──> verifier ─(recheck, max 1)→ risk
                                                       │
                                                     report → END

Human-in-the-loop: in the app, the user reviews/corrects the extracted registry data
before this workflow runs (the document node then uses the confirmed data), and danger or
low-confidence results are escalated to HUG / legal aid.
If LangGraph is not installed, run_analysis() executes the same nodes sequentially.
"""
from __future__ import annotations

import operator
import time
from datetime import date
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from . import document_agent, legal_rag_agent, market_agent, report_agent, risk_analyst, verifier
from ..rules import risk_rules
from ..tracing import traced


class State(TypedDict, total=False):
    # inputs
    pdf_bytes: Optional[bytes]
    registry: Any                 # RegistryData (set by the document node or confirmed by the user)
    registry_confirmed: bool
    deposit_krw: int
    manual_value_krw: Optional[int]
    language: str
    today: date
    # produced by agents
    missing: List[str]
    extraction_method: str
    market: Any
    market_note: str
    legal_refs: List[Dict]
    risk: Any
    explanations: Dict[str, str]
    explain_method: str
    actions: List[str]
    clauses: List[Dict]
    verification: Dict
    attempts: int
    report: Dict
    log: Annotated[List[Dict], operator.add]   # agent trace (merged across parallel nodes)


def _log(agent: str, message: str, start: float) -> Dict:
    return {"log": [{"agent": agent, "message": message, "seconds": round(time.time() - start, 2)}]}


def make_nodes(llm=None):
    def supervisor(s: State):
        t = time.time()
        missing = []
        if not s.get("deposit_krw"):
            missing.append("deposit amount")
        if not s.get("registry") and not s.get("pdf_bytes"):
            missing.append("property registry (등기부등본) PDF")
        msg = f"missing: {', '.join(missing)} — asking the tenant" if missing else \
            "inputs complete; plan: document → (market ∥ legal) → risk → verifier → report"
        return {"missing": missing, **_log("① Supervisor", msg, t)}

    def document(s: State):
        t = time.time()
        if s.get("registry") is not None:
            how = "user-confirmed data" if s.get("registry_confirmed") else "provided data"
            return {"extraction_method": s.get("extraction_method", how),
                    **_log("② Document", f"using {how} ({len(s['registry'].entries)} entries)", t)}
        reg, method = document_agent.run(s["pdf_bytes"], llm)
        return {"registry": reg, "extraction_method": method,
                **_log("② Document", f"extracted {len(reg.entries)} entries with {method}", t)}

    def market(s: State):
        t = time.time()
        reg = s["registry"]
        est, note = market_agent.estimate(reg.address, reg.area_m2, reg.building_type, s.get("manual_value_krw"))
        return {"market": est, "market_note": note, **_log("③ Market", note, t)}

    def legal(s: State):
        t = time.time()
        reg = s["registry"]
        codes = ["RATIO"] + [f"FLAG_{k}" for k in reg.critical_flags()] + ["RECENT_OWNER_CHANGE"]
        refs = legal_rag_agent.refs_for_findings(codes)
        clauses = legal_rag_agent.get(risk_rules.clause_ids_for(reg))
        return {"legal_refs": refs, "clauses": clauses,
                **_log("④ Legal RAG", f"retrieved {len(refs)} passages and {len(clauses)} protective clauses", t)}

    def risk(s: State):
        t = time.time()
        market_value = s["market"].mid_krw if s.get("market") else None
        res = risk_rules.assess_registry(s["registry"], s["deposit_krw"], market_value, s.get("today"))
        retry = s.get("attempts", 0) > 0
        expl, method = risk_analyst.explain(res.findings, s["legal_refs"], llm, use_templates=retry)
        if retry:
            method += " (after verifier re-check)"
        ratio = f"{res.ratio:.0%}" if res.ratio is not None else "n/a"
        return {"risk": res, "explanations": expl, "explain_method": method,
                "actions": risk_rules.actions_for(res.findings),
                **_log("⑤ Risk Analyst", f"level={res.level}, ratio={ratio}, {len(res.findings)} findings; "
                                          f"explanations by {method}", t)}

    def verify(s: State):
        t = time.time()
        v = verifier.verify(s["risk"].findings, s["explanations"], s["legal_refs"], s.get("market"),
                            s.get("extraction_method", ""), s["risk"].level, llm)
        msg = v["status"] + (f" — {'; '.join(v['issues'])}" if v["issues"] else "") + \
            (f"; escalate ({', '.join(v['escalate_reasons'])})" if v["escalate"] else "")
        return {"verification": v, "attempts": s.get("attempts", 0) + 1, **_log("⑥ Verifier", msg, t)}

    def report(s: State):
        t = time.time()
        r = report_agent.translate(report_agent.build(s), s.get("language", "English"), llm)
        return {"report": r, **_log("⑦ Report", f"report ready in {r['language']}", t)}

    return {"supervisor": supervisor, "document": document, "market": market, "legal": legal,
            "risk": risk, "verifier": verify, "report": report}


def _after_supervisor(s: State) -> str:
    return "end" if s.get("missing") else "document"


def _after_verifier(s: State) -> str:
    return "risk" if s["verification"]["status"] == "recheck" and s.get("attempts", 0) < 2 else "report"


def build_graph(llm=None):
    from langgraph.graph import END, START, StateGraph

    n = make_nodes(llm)
    g = StateGraph(State)
    for name, fn in n.items():
        g.add_node(name, fn)
    g.add_edge(START, "supervisor")
    g.add_conditional_edges("supervisor", _after_supervisor, {"end": END, "document": "document"})
    g.add_edge("document", "market")
    g.add_edge("document", "legal")
    g.add_edge(["market", "legal"], "risk")       # waits for both parallel branches
    g.add_edge("risk", "verifier")
    g.add_conditional_edges("verifier", _after_verifier, {"risk": "risk", "report": "report"})
    g.add_edge("report", END)
    return g.compile()


def _run_sequential(state: State, llm=None) -> State:
    n = make_nodes(llm)
    s: Dict = dict(state)
    s.setdefault("log", [])

    def apply(update):
        for k, v in update.items():
            s[k] = s[k] + v if k == "log" else v

    apply(n["supervisor"](s))
    if _after_supervisor(s) == "end":
        return s
    for name in ("document", "market", "legal", "risk", "verifier"):
        apply(n[name](s))
    while _after_verifier(s) == "risk":
        apply(n["risk"](s))
        apply(n["verifier"](s))
    apply(n["report"](s))
    return s


@traced("Jeonse Shield analysis")
def run_analysis(pdf_bytes: Optional[bytes] = None, deposit_krw: int = 0, *, registry=None,
                 registry_confirmed: bool = False, manual_value_krw: Optional[int] = None,
                 language: str = "English", today: Optional[date] = None, llm=None,
                 use_langgraph: bool = True) -> State:
    state: State = {"pdf_bytes": pdf_bytes, "registry": registry, "registry_confirmed": registry_confirmed,
                    "deposit_krw": deposit_krw, "manual_value_krw": manual_value_krw, "language": language,
                    "today": today or date.today(), "attempts": 0, "log": []}
    if use_langgraph:
        try:
            graph = build_graph(llm)
        except ImportError:
            graph = None
            state["log"] = [{"agent": "① Supervisor", "message": "LangGraph not installed — sequential runner",
                             "seconds": 0.0}]
        if graph is not None:
            try:
                return graph.invoke(state)
            except Exception as exc:  # keep the demo alive; the trace shows what happened
                state["log"] = [{"agent": "① Supervisor", "seconds": 0.0,
                                 "message": f"LangGraph error ({exc.__class__.__name__}: {exc}) — sequential runner"}]
    return _run_sequential(state, llm)


def mermaid() -> str:
    """Workflow diagram as Mermaid text (for the app / slides)."""
    return """graph LR
  S[① Supervisor] -->|inputs complete| D[② Document]
  S -->|missing inputs| U([ask tenant])
  D --> M[③ Market]
  D --> L[④ Legal RAG]
  M --> R[⑤ Risk Analyst]
  L --> R
  R --> V[⑥ Verifier]
  V -->|recheck| R
  V -->|pass| P[⑦ Report]
  V -.->|danger / low confidence| H([HUG / legal aid])"""
