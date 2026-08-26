import unittest

from src.models import ExtractedInvoice, ExtractedLine
from src.normalizer import clean_amount, normalize_date
from src.validator import recalculate, validate


def invoice(lines, subtotal, tax, total):
    return ExtractedInvoice("Supplier", None, "INV-1", "2026-01-01", "2026-02-01", lines, subtotal, tax, total, 1.0)


class ValidatorTests(unittest.TestCase):
    def test_recalculate_mixed_tax_per_code(self):
        lines = [ExtractedLine("food", 24, "袋", 2800, 67200, 8), ExtractedLine("cups", 30, "箱", 1200, 36000, 10), ExtractedLine("water", 48, "本", 180, 8640, 8), ExtractedLine("freight", None, "式", None, 3500, 10)]
        self.assertEqual(recalculate(invoice(lines, 115340, 10017, 125357)), {"subtotal": 115340, "tax_amount": 10017, "tax_breakdown": {"T08": 6067, "T10": 3950}, "total_amount": 125357})

    def test_negative_discount_and_reiwa_date(self):
        self.assertEqual(clean_amount("△30,000"), -30000)
        self.assertEqual(normalize_date("令和8年2月5日"), "2026-02-05")

    def test_valid_invoice(self):
        value = invoice([ExtractedLine("x", None, "式", None, 100, 10)], 100, 10, 110)
        self.assertTrue(validate(value)["passed"])

    def test_amount_mismatch_fails(self):
        value = invoice([ExtractedLine("x", None, "式", None, 100, 10)], 99, 10, 109)
        result = validate(value)
        self.assertFalse(result["passed"])
        self.assertIn("subtotal_mismatch", result["errors"])


if __name__ == "__main__":
    unittest.main()
