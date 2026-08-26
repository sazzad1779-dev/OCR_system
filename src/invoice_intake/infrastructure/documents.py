from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PreparedDocument:
    source_path: Path
    pages: list[Any]
    mime_type: str

    @property
    def source_name(self) -> str:
        return self.source_path.name


class DocumentPreprocessorService:
    def __init__(self, pdf_dpi: int = 300):
        self.pdf_dpi = pdf_dpi

    def prepare(self, path: Path) -> PreparedDocument:
        suffix = path.suffix.lower()
        if suffix in {".jpg", ".jpeg", ".png"}:
            mime = "image/png" if suffix == ".png" else "image/jpeg"
            return PreparedDocument(path, [path], mime)
        if suffix == ".pdf":
            try:
                from pdf2image import convert_from_path
            except ImportError:
                return PreparedDocument(path, [path], "application/pdf")
            pages = convert_from_path(str(path), dpi=self.pdf_dpi)
            return PreparedDocument(path, pages, "application/pdf")
        
        raise ValueError(f"unsupported invoice file type: {suffix}")

    def prepare_for_provider(self, path: Path, requires_rendering: bool = False) -> PreparedDocument:
        if requires_rendering and path.suffix.lower() == ".pdf":
            try:
                from pdf2image import convert_from_path
            except ImportError as error:
                raise RuntimeError("PDF preprocessing requires pdf2image and Poppler") from error
            return PreparedDocument(path, convert_from_path(str(path), dpi=self.pdf_dpi), "application/pdf")
        return self.prepare(path)
