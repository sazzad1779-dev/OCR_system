import json
import logging
from typing import Any

from invoice_intake.domain.models import ExtractedInvoice
from invoice_intake.extraction.prompts import INVOICE_EXTRACTION_PROMPT
from invoice_intake.extraction.schemas import RawExtractedInvoice, RawExtractedLine

logger = logging.getLogger(__name__)


class LiteLLMExtractionProvider:
    def __init__(self, model: str, *, temperature: float = 0.0, timeout: float = 60.0, max_retries: int = 2, debug_logger: logging.Logger | None = None):
        self.model_name = model
        self._temperature = temperature
        self._timeout = timeout
        self._max_retries = max_retries
        self._logger = debug_logger or logger
        try:
            from langchain_litellm import ChatLiteLLM
        except ImportError as error:
            raise RuntimeError("Install langchain-litellm to use the litellm provider") from error
        self._model = ChatLiteLLM(model=model, temperature=temperature, timeout=timeout, max_retries=max_retries)
        try:
            self._structured = self._model.with_structured_output(RawExtractedInvoice)
        except (AttributeError, NotImplementedError):
            self._structured = None

    def extract(self, document, *, correlation_id: str) -> ExtractedInvoice:
        messages = [{"role": "system", "content": INVOICE_EXTRACTION_PROMPT}, {"role": "user", "content": self._image_content(document)}]
        if self._structured is not None:
            result = self._structured.invoke(messages)
            raw = result if isinstance(result, RawExtractedInvoice) else RawExtractedInvoice(**result)
        else:
            result = self._model.invoke(messages)
            content = result.content if hasattr(result, "content") else str(result)
            raw = self._parse_json(content)
        self._logger.debug("invoice extraction completed correlation_id=%s model=%s", correlation_id, self.model_name)
        return raw.to_domain(self.model_name)

    @staticmethod
    def _image_content(document) -> list[dict[str, Any]]:
        content = [{"type": "text", "text": "Extract all invoice pages."}]
        for page in document.pages:
            if isinstance(page, str):
                content.append({"type": "image_url", "image_url": {"url": page}})
            elif hasattr(page, "data_url"):
                content.append({"type": "image_url", "image_url": {"url": page.data_url}})
        return content

    @staticmethod
    def _parse_json(content: str) -> RawExtractedInvoice:
        data = json.loads(content)
        lines = [RawExtractedLine(**line) for line in data.pop("lines", [])]
        return RawExtractedInvoice(lines=lines, **data)
