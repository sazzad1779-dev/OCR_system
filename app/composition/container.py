from pathlib import Path

from app.extraction.fixture import FixtureExtractionProvider, fixture_data
from app.infrastructure.config import Settings
from app.infrastructure.documents import DocumentPreprocessorService
from app.infrastructure.reporting import JsonReportWriter
from app.pipeline.graph import InvoiceBatchService, InvoiceGraph
from app.pipeline.services import InvoiceValidationService, NormalizerService, SupplierMatcherService


class ApplicationContainer:
    def __init__(self, settings: Settings | None = None, fixtures=None, accounting=None):
        self.settings = settings or Settings.from_env()
        self.accounting = accounting
        if self.accounting is None:
            from app.infrastructure.accounting import AccountingHttpClient
            self.accounting = AccountingHttpClient(self.settings.accounting_url, self.settings.accounting_api_key)
        self.reporter = JsonReportWriter()
        self.preprocessor = DocumentPreprocessorService(self.settings.pdf_dpi)
        self.normalizer = NormalizerService()
        self.matcher = SupplierMatcherService()
        self.validator = InvoiceValidationService()
        self.extractor = FixtureExtractionProvider(fixtures or fixture_data()) if self.settings.provider == "fixture" else self._litellm_provider()
        self.graph = InvoiceGraph(self.preprocessor, self.extractor, self.normalizer, self.matcher, self.validator, self.accounting, False)

    def _litellm_provider(self):
        from app.extraction.litellm import LiteLLMExtractionProvider
        return LiteLLMExtractionProvider(self.settings.model, timeout=self.settings.llm_timeout, max_retries=self.settings.llm_max_retries)

    def batch_service(self):
        return InvoiceBatchService(self.graph, self.accounting, self.reporter)

    @classmethod
    def from_defaults(cls, fixtures, accounting):
        return cls(Settings.from_env(), fixtures, accounting)
