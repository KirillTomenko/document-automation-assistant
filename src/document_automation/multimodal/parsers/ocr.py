"""Tesseract adapter for bounded, local image recognition."""

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from document_automation.multimodal.config import MultimodalConfig

ErrorCode = Literal[
    "invalid_image",
    "file_too_large",
    "executable_unavailable",
    "timeout",
    "recognition_failed",
    "empty_text",
    "output_too_large",
]


class OcrError(RuntimeError):
    def __init__(self, code: ErrorCode):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class OcrResult:
    text: str
    source_id: str
    page: int
    origin: Literal["ocr"] = "ocr"


def recognize_image(
    path: Path,
    config: MultimodalConfig,
    *,
    page: int = 1,
) -> OcrResult:
    """Recognize a local image without logging document content."""
    if type(page) is not int or not 1 <= page <= config.max_pdf_pages:
        raise ValueError("invalid page number")
    try:
        path = path.resolve(strict=True)
        if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise OcrError("invalid_image")
        if path.stat().st_size > config.max_file_bytes:
            raise OcrError("file_too_large")
        with path.open("rb") as stream:
            header = stream.read(8)
        if path.suffix.lower() == ".png":
            valid = header == b"\x89PNG\r\n\x1a\n"
        else:
            valid = header.startswith(b"\xff\xd8\xff")
        if not valid:
            raise OcrError("invalid_image")
    except OSError:
        raise OcrError("invalid_image") from None

    try:
        result = subprocess.run(
            [
                config.tesseract_executable,
                str(path),
                "stdout",
                "-l",
                config.ocr_languages,
                "--psm",
                "6",
            ],
            capture_output=True,
            encoding="utf-8",
            errors="strict",
            timeout=config.ocr_timeout,
            check=True,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        raise OcrError("timeout") from None
    except OSError:
        raise OcrError("executable_unavailable") from None
    except (subprocess.CalledProcessError, UnicodeError):
        raise OcrError("recognition_failed") from None

    text = result.stdout.strip()
    if not text:
        raise OcrError("empty_text")
    if len(text) > 200_000:
        raise OcrError("output_too_large")
    return OcrResult(text=text, source_id=f"page_{page}", page=page)
