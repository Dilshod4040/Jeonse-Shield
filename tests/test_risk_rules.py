"""Run with:  python -m unittest discover tests"""
import unittest
from datetime import date

from jeonse_shield.rules.risk_rules import (
    CAUTION, DANGER, SAFE, assess, debt_to_value_ratio, ratio_level,
)

M = 1_000_000  # ₩1 million


class RatioTests(unittest.TestCase):
    def test_proposal_worked_example_is_danger(self):
        # Proposal Figure 1: ₩90M mortgage + ₩200M deposit on a ₩250M villa = 116%
        r = debt_to_value_ratio(90 * M, 200 * M, 250 * M)
        self.assertAlmostEqual(r, 1.16)
        self.assertEqual(ratio_level(r), DANGER)

    def test_levels(self):
        self.assertEqual(ratio_level(0.60), SAFE)
        self.assertEqual(ratio_level(0.75), CAUTION)
        self.assertEqual(ratio_level(0.81), DANGER)

    def test_invalid_market_value(self):
        with self.assertRaises(ValueError):
            debt_to_value_ratio(0, 100 * M, 0)


class AssessTests(unittest.TestCase):
    def test_safe_case(self):
        res = assess(deposit_krw=150 * M, market_value_krw=300 * M)
        self.assertEqual(res.level, SAFE)

    def test_trust_registration_overrides_safe_ratio(self):
        res = assess(deposit_krw=100 * M, market_value_krw=300 * M, entry_types=["신탁"])
        self.assertEqual(res.level, DANGER)

    def test_recent_owner_change_is_caution(self):
        res = assess(deposit_krw=100 * M, market_value_krw=300 * M,
                     last_owner_change=date(2026, 10, 1), today=date(2026, 10, 26))
        self.assertEqual(res.level, CAUTION)



class PiiMaskTests(unittest.TestCase):
    def test_masks_registration_number(self):
        from jeonse_shield.tools.pii_mask import mask
        self.assertNotIn("1234567", mask("소유자 홍길동 800101-1234567"))


if __name__ == "__main__":
    unittest.main()
