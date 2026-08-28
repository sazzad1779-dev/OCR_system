import base64
import json
import logging
import mimetypes
from pathlib import Path
from typing import Any

from app.domain.models import ExtractedInvoice
from app.extraction.prompts import INVOICE_EXTRACTION_PROMPT
from app.extraction.schemas import RawExtractedInvoice, RawExtractedLine

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 8192


class LiteLLMExtractionProvider:
    def __init__(self, model: str, *, temperature: float = 0.0, timeout: float = 60.0, max_retries: int = 2, max_tokens: int = DEFAULT_MAX_TOKENS, debug_logger: logging.Logger | None = None):
        self.model_name = model
        self._temperature = temperature
        self._timeout = timeout
        self._max_retries = max_retries
        self._max_tokens = max_tokens
        self._logger = debug_logger or logger
        try:
            from langchain_litellm import ChatLiteLLM
        except ImportError as error:
            raise RuntimeError("Install langchain-litellm to use the litellm provider") from error
        self._model = ChatLiteLLM(model=model, temperature=temperature, timeout=timeout, max_retries=max_retries, max_tokens=max_tokens)
        try:
            self._structured = self._model.with_structured_output(RawExtractedInvoice)
        except (AttributeError, NotImplementedError):
            self._structured = None

    def extract(self, document, *, correlation_id: str) -> ExtractedInvoice:
        messages = [{"role": "system", "content": INVOICE_EXTRACTION_PROMPT}, {"role": "user", "content": self._image_content(document)}]
        if self._structured is not None:
            result = self._structured.invoke(messages)
            if isinstance(result, RawExtractedInvoice):
                raw = result
            elif isinstance(result, dict):
                raw = RawExtractedInvoice._from_dict(result)
            else:
                raw = self._parse_json(result.content if hasattr(result, "content") else str(result))
        else:
            result = self._model.invoke(messages)
            content = result.content if hasattr(result, "content") else str(result)
            raw = self._parse_json(content)
        self._logger.debug("invoice extraction completed correlation_id=%s model=%s", correlation_id, self.model_name)
        return raw.to_domain(self.model_name)

    @staticmethod
    def _page_data_url(page) -> str | None:
        if isinstance(page, str):
            if page.startswith("data:"):
                return page
            return _file_data_url(Path(page))
        if isinstance(page, Path):
            return _file_data_url(page)
        if hasattr(page, "data_url"):
            return page.data_url
        if hasattr(page, "save"):
            buffer = _pil_to_png_bytes(page)
            if buffer is not None:
                return _bytes_data_url(buffer, "image/png")
        return None

    @classmethod
    def _image_content(cls, document) -> list[dict[str, Any]]:
        pages = [cls._page_data_url(page) for page in document.pages]
        urls = [url for url in pages if url is not None]
        if not urls:
            raise ValueError("no usable invoice page images for the extraction provider")
        content: list[dict[str, Any]] = [{"type": "text", "text": "Extract all invoice pages."}]
        content.extend({"type": "image_url", "image_url": {"url": url}} for url in urls)
        return content

    @staticmethod
    def _parse_json(content: str) -> RawExtractedInvoice:
        data = json.loads(content)
        lines = [RawExtractedLine(**line) for line in data.pop("lines", [])]
        return RawExtractedInvoice(lines=lines, **data)


def _pil_to_png_bytes(image) -> bytes | None:
    try:
        from io import BytesIO

        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception:
        return None


def _file_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return _bytes_data_url(path.read_bytes(), mime)


def _bytes_data_url(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
