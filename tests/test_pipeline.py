"""End-to-end tests that run without an API key or LangGraph (offline mode)."""
import json
import unittest
from datetime import date

from jeonse_shield import config
from jeonse_shield.agents import document_agent, legal_rag_agent, report_agent, verifier
from jeonse_shield.agents.supervisor import run_analysis
from jeonse_shield.rules.risk_rules import Finding

CASES = {c["case_id"]: c for c in json.loads((config.SYNTHETIC / "cases.json").read_text(encoding="utf-8"))}


def pdf(cid):
    return (config.SYNTHETIC / "pdf" / f"{cid}.pdf").read_bytes()


class DocumentTests(unittest.TestCase):
    def test_rules_parser_reads_standard_layout(self):
        for cid in [c for c in CASES if c.startswith("S")]:
            reg = document_agent.extract_with_rules(pdf(cid))
            self.assertEqual(reg.senior_debt_krw(), CASES[cid]["senior_debt_krw"], cid)

    def test_cancelled_mortgage_is_ignored(self):
        reg = document_agent.extract_with_rules(pdf("S08"))
        self.assertEqual(reg.senior_debt_krw(), 0)

    def test_pii_masked_before_llm(self):
        self.assertNotRegex(document_agent.mask(document_agent.extract_text(pdf("S04"))), r"\d{6}-[12]\*{6}")


class PipelineTests(unittest.TestCase):
    def test_all_standard_cases_offline(self):
        for cid, c in CASES.items():
            if not cid.startswith("S"):
                continue
            s = run_analysis(pdf(cid), c["deposit_krw"], today=date.fromisoformat(c["analysis_date"]))
            self.assertEqual(s["report"]["level"], c["expected_label"], cid)
            self.assertEqual(s["log"][-1]["agent"], "⑦ Report")

    def test_missing_inputs_stop_at_supervisor(self):
        s = run_analysis(None, 0)
        self.assertIn("deposit amount", s["missing"])
        self.assertNotIn("report", s)

    def test_report_renders(self):
        c = CASES["S05"]
        s = run_analysis(pdf("S05"), c["deposit_krw"], today=date.fromisoformat(c["analysis_date"]))
        self.assertIn("신탁", report_agent.to_html(s["report"]))
        self.assertTrue(s["report"]["escalate"])


class VerifierTests(unittest.TestCase):
    def test_hallucinated_number_triggers_recheck(self):
        f = [Finding("RATIO", "danger", "ratio = 116%", "을구 1")]
        v = verifier.verify(f, {"RATIO": "Your ratio is 95%."}, [], None, "rules", "danger")
        self.assertEqual(v["status"], "recheck")

    def test_unit_forms_allowed(self):
        f = [Finding("RATIO", "danger", "deposit ₩200,000,000 = 116%", "을구 1")]
        v = verifier.verify(f, {"RATIO": "A ₩200 million deposit gives 116%."}, [], None, "rules", "danger")
        self.assertEqual(v["status"], "pass")


class MarketTests(unittest.TestCase):
    def test_cancelled_deals_are_skipped(self):
        from jeonse_shield.tools.real_transaction_api import parse_items
        xml = ("<response><body><items>"
               "<item><dealAmount>16,500</dealAmount><excluUseAr>26.62</excluUseAr><umdNm>신림동</umdNm>"
               "<dealYear>2026</dealYear><dealMonth>11</dealMonth><dealDay>19</dealDay><cdealType> </cdealType></item>"
               "<item><dealAmount>99,000</dealAmount><excluUseAr>26.0</excluUseAr><umdNm>신림동</umdNm>"
               "<dealYear>2026</dealYear><dealMonth>11</dealMonth><dealDay>2</dealDay><cdealType>O</cdealType></item>"
               "</items></body></response>").encode()
        trades = parse_items(xml)
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades[0]["price_krw"], 165_000_000)

    def test_synthetic_addresses_use_sample_data(self):
        from jeonse_shield.agents import market_agent
        c = CASES["S04"]
        est, _ = market_agent.estimate(c["address"], c["area_m2"], c["building_type"])
        self.assertEqual(est.source, "sample_data")


class TracingTests(unittest.TestCase):
    def test_pdf_bytes_and_llm_never_sent(self):
        from jeonse_shield.tracing import _clean_inputs
        out = _clean_inputs({"pdf_bytes": b"x" * 10, "llm": object(), "deposit_krw": 1})
        self.assertEqual(out, {"pdf_bytes": "<10 bytes>", "deposit_krw": 1})

    def test_tracing_off_keeps_function_unchanged(self):
        from jeonse_shield import tracing
        def f(x):
            return x + 1
        if not tracing.enabled():
            self.assertIs(tracing.traced("t")(f), f)


class LegalTests(unittest.TestCase):
    def test_retrieves_trust_passage(self):
        self.assertEqual(legal_rag_agent.retrieve("신탁이 뭐예요?")[0]["id"], "RISK-TRUST")


if __name__ == "__main__":
    unittest.main()
