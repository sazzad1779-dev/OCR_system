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
        self.extractor = FixtureExtractionProvider(fixtures or fixture_data()) if self.settings.provider == "fixture" else self._real_provider()
        self.graph = InvoiceGraph(self.preprocessor, self.extractor, self.normalizer, self.matcher, self.validator, self.accounting, False)

    def _real_provider(self):
        if self.settings.provider == "gemini":
            return self._gemini_provider()
        return self._litellm_provider()

    def _gemini_provider(self):
        from app.extraction.gemini import GeminiExtractionProvider
        model = self.settings.model
        if "/" in model:
            model = model.split("/", 1)[1]
        return GeminiExtractionProvider(model, api_key=self.settings.google_api_key or None, timeout=self.settings.llm_timeout, max_retries=self.settings.llm_max_retries, max_tokens=self.settings.llm_max_tokens)

    def _litellm_provider(self):
        from app.extraction.litellm import LiteLLMExtractionProvider
        model = self.settings.model
        if "/" not in model:
            model = f"{self.settings.provider}/{model}"
        return LiteLLMExtractionProvider(model, timeout=self.settings.llm_timeout, max_retries=self.settings.llm_max_retries, max_tokens=self.settings.llm_max_tokens)

    def batch_service(self):
        return InvoiceBatchService(self.graph, self.accounting, self.reporter)

    @classmethod
    def from_defaults(cls, fixtures, accounting):
        return cls(Settings.from_env(), fixtures, accounting)
