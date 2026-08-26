import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from invoice_intake.domain.calculations import calculate_totals
from invoice_intake.domain.enums import ProcessingStatus
from invoice_intake.domain.models import ExtractedInvoice, ExtractedLine, NormalizedInvoice, NormalizedLine
from invoice_intake.extraction.fixture import FixtureExtractionProvider, fixture_data
from invoice_intake.infrastructure.documents import DocumentPreprocessorService
from invoice_intake.pipeline.graph import InvoiceGraph
from invoice_intake.pipeline.services import InvoiceValidationService, NormalizerService, SupplierMatcherService


class FakeAccounting:
    def list_partners(self):
        return [{"partner_code": "P-1001", "name": "株式会社山田製作所", "aliases": ["ヤマダ製作所"], "registration_no": "T1010001000101"}]

    def list_invoices(self):
        return []

    def register(self, payload):
        raise AssertionError("dry-run must not register")


class InvoiceIntakeTests(unittest.TestCase):
    def test_mixed_tax_calculation(self):
        invoice = NormalizedInvoice("x", None, "x", "2026-01-01", "2026-01-02", [NormalizedLine("a", None, "式", None, 100, "T08"), NormalizedLine("b", None, "式", None, 100, "T10")], 200, 18, 218, 1, "test")
        totals = calculate_totals(invoice)
        self.assertEqual(totals.tax_breakdown, {"T08": 8, "T10": 10})
        self.assertEqual(totals.total_amount, 218)

    def test_fixture_provider_preserves_invoice_09(self):
        provider = FixtureExtractionProvider(fixture_data())
        document = DocumentPreprocessorService().prepare(Path("take-home/invoices/invoice_09.pdf"))
        invoice = provider.extract(document, correlation_id="test")
        self.assertEqual(invoice.invoice_number, "OSK-26-0128")
        self.assertEqual(len(invoice.lines), 2)
        self.assertEqual(invoice.printed_total, 147497)

    def test_alias_match(self):
        result = SupplierMatcherService().match("ヤマダ製作所", "T1010001000101", FakeAccounting().list_partners())
        self.assertEqual(result.partner["partner_code"], "P-1001")
        self.assertEqual(result.confidence, 1.0)

    def test_graph_dry_run_does_not_register(self):
        accounting = FakeAccounting()
        graph = InvoiceGraph(DocumentPreprocessorService(), FixtureExtractionProvider(fixture_data()), NormalizerService(), SupplierMatcherService(), InvoiceValidationService(), accounting, True)
        state = graph.invoke(Path("take-home/invoices/invoice_01.pdf"), partners=accounting.list_partners(), existing=[])
        self.assertEqual(state["status"], "DRY_RUN")
        self.assertEqual(state["payload"].total_amount, 334400)


if __name__ == "__main__":
    unittest.main()
