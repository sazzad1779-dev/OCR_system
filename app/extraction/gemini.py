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


class GeminiExtractionProvider:
    def __init__(self, model: str, *, api_key: str | None = None, temperature: float = 0.0, timeout: float = 60.0, max_retries: int = 2, max_tokens: int = DEFAULT_MAX_TOKENS, debug_logger: logging.Logger | None = None):
        self.model_name = model
        self._api_key = api_key
        self._temperature = temperature
        self._timeout = timeout
        self._max_retries = max_retries
        self._max_tokens = max_tokens
        self._logger = debug_logger or logger
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as error:
            raise RuntimeError("Install langchain-google-genai to use the gemini provider") from error
        kwargs = {"model": model, "temperature": temperature, "max_retries": max_retries, "timeout": timeout, "max_output_tokens": max_tokens}
        if api_key:
            kwargs["api_key"] = api_key
        self._model = ChatGoogleGenerativeAI(**kwargs)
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
    def _image_content(document) -> list[dict[str, Any]]:
        content: list[dict[str, Any]] = [{"type": "text", "text": "Extract all invoice pages."}]
        for page in document.pages:
            if isinstance(page, str):
                if page.startswith("data:"):
                    content.append({"type": "image_url", "image_url": {"url": page}})
                else:
                    content.append({"type": "image_url", "image_url": {"url": _file_data_url(Path(page))}})
            elif isinstance(page, Path):
                content.append({"type": "image_url", "image_url": {"url": _file_data_url(page)}})
            elif hasattr(page, "data_url"):
                content.append({"type": "image_url", "image_url": {"url": page.data_url}})
            elif hasattr(page, "save"):
                content.append({"type": "image_url", "image_url": {"url": _pil_to_png_data_url(page)}})
        return content

    @staticmethod
    def _parse_json(content: str) -> RawExtractedInvoice:
        data = json.loads(content)
        lines = [RawExtractedLine(**line) for line in data.pop("lines", [])]
        return RawExtractedInvoice(lines=lines, **data)


def _pil_to_png_data_url(image) -> str:
    from io import BytesIO

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return _bytes_data_url(buffer.getvalue(), "image/png")


def _file_data_url(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return _bytes_data_url(path.read_bytes(), mime)


def _bytes_data_url(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
