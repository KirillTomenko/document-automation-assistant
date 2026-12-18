import subprocess
from unittest.mock import patch

import pytest

from document_automation.multimodal.config import MultimodalConfig
from document_automation.multimodal.parsers.ocr import OcrError, recognize_image


@pytest.fixture
def image(tmp_path):
    path = tmp_path / "invoice.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n")
    return path


def test_recognize(image):
    config = MultimodalConfig()
    with patch(
        "document_automation.multimodal.parsers.ocr.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, stdout=" Invoice 123\n"),
    ) as run:
        result = recognize_image(image, config, page=2)
    assert result.text == "Invoice 123"
    assert result.source_id == "page_2"
    assert result.page == 2
    assert result.origin == "ocr"
    assert run.call_args.args[0] == [
        "tesseract",
        str(image.resolve()),
        "stdout",
        "-l",
        "eng+rus",
        "--psm",
        "6",
    ]
    assert run.call_args.kwargs["timeout"] == 30
    assert run.call_args.kwargs["shell"] is False
    assert run.call_args.kwargs["check"] is True


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (FileNotFoundError(), "executable_unavailable"),
        (subprocess.TimeoutExpired("tesseract", 30), "timeout"),
        (subprocess.CalledProcessError(1, "tesseract"), "recognition_failed"),
        (UnicodeError(), "recognition_failed"),
    ],
)
def test_process_errors(image, error, code):
    with (
        patch(
            "document_automation.multimodal.parsers.ocr.subprocess.run",
            side_effect=error,
        ),
        pytest.raises(OcrError) as caught,
    ):
        recognize_image(image, MultimodalConfig())
    assert caught.value.code == code


@pytest.mark.parametrize(
    ("output", "code"),
    [("  ", "empty_text"), ("a" * 200_001, "output_too_large")],
    ids=["empty-text", "oversized-output"],
)
def test_invalid_output(image, output, code):
    with (
        patch(
            "document_automation.multimodal.parsers.ocr.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, stdout=output),
        ),
        pytest.raises(OcrError) as caught,
    ):
        recognize_image(image, MultimodalConfig())
    assert caught.value.code == code


@pytest.mark.parametrize("kind", ["missing", "suffix", "signature", "size"])
def test_invalid_input(image, kind):
    config = MultimodalConfig()
    if kind == "missing":
        image.unlink()
    elif kind == "suffix":
        image = image.rename(image.with_suffix(".txt"))
    elif kind == "signature":
        image.write_bytes(b"not an image")
    else:
        config = MultimodalConfig(max_file_bytes=1)
    with (
        patch("document_automation.multimodal.parsers.ocr.subprocess.run") as run,
        pytest.raises(OcrError) as caught,
    ):
        recognize_image(image, config)
    assert caught.value.code == (
        "file_too_large" if kind == "size" else "invalid_image"
    )
    run.assert_not_called()


@pytest.mark.parametrize("page", [0, 6, True])
def test_invalid_page(image, page):
    with pytest.raises(ValueError):
        recognize_image(image, MultimodalConfig(), page=page)
