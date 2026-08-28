import unittest

from app.domain.calculations import calculate_totals
from app.domain.models import ExtractedInvoice, ExtractedLine, NormalizedInvoice, NormalizedLine
from app.pipeline.services import NormalizerService


def invoice(lines, subtotal, tax, total):
    return ExtractedInvoice("Supplier", None, "INV-1", "2026-01-01", "2026-02-01", lines, subtotal, tax, total, 1.0)


def normalized(lines, subtotal, tax, total):
    return NormalizedInvoice("Supplier", None, "INV-1", "2026-01-01", "2026-02-01", lines, subtotal, tax, total, 1.0, "test")


class ValidatorTests(unittest.TestCase):
    def test_recalculate_mixed_tax_per_code(self):
        lines = [NormalizedLine("food", 24, "袋", 2800, 67200, "T08"), NormalizedLine("cups", 30, "箱", 1200, 36000, "T10"), NormalizedLine("water", 48, "本", 180, 8640, "T08"), NormalizedLine("freight", None, "式", None, 3500, "T10")]
        totals = calculate_totals(normalized(lines, 115340, 10017, 125357))
        self.assertEqual(totals.subtotal, 115340)
        self.assertEqual(totals.tax_amount, 10017)
        self.assertEqual(totals.tax_breakdown, {"T08": 6067, "T10": 3950})
        self.assertEqual(totals.total_amount, 125357)

    def test_negative_discount_and_reiwa_date(self):
        normalizer = NormalizerService()
        self.assertEqual(normalizer.clean_amount("△30,000"), -30000)
        self.assertEqual(normalizer.normalize_date("令和8年2月5日"), "2026-02-05")

    def test_tax_code_mapping(self):
        normalizer = NormalizerService()
        self.assertEqual(normalizer.map_tax_code(8), "T08")
        self.assertEqual(normalizer.map_tax_code(10), "T10")
        with self.assertRaises(ValueError):
            normalizer.map_tax_code(None)

    def test_valid_invoice(self):
        from app.pipeline.services import InvoiceValidationService
        lines = [NormalizedLine("x", None, "式", None, 100, "T10")]
        result = InvoiceValidationService().validate(normalized(lines, 100, 10, 110))
        self.assertTrue(result.passed)
        self.assertEqual(result.calculated.total_amount, 110)

    def test_amount_mismatch_fails(self):
        from app.pipeline.services import InvoiceValidationService
        lines = [NormalizedLine("x", None, "式", None, 100, "T10")]
        result = InvoiceValidationService().validate(normalized(lines, 99, 10, 109))
        self.assertFalse(result.passed)
        self.assertIn("subtotal_mismatch", result.errors)


if __name__ == "__main__":
    unittest.main()
