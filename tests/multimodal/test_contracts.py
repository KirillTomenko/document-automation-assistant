from decimal import Decimal

import pytest
from pydantic import ValidationError

from document_automation.multimodal.config import MultimodalConfig
from document_automation.multimodal.schemas import Evidence, InvoiceData, InvoiceResult


def test_defaults():
    config = MultimodalConfig.from_env({})
    assert config.allow_paid is False
    assert config.num_ctx == 2048
    assert config.ocr_languages == "eng+rus"


@pytest.mark.parametrize(
    "env",
    [
        {"MDP_ALLOW_PAID": "true"},
        {"MDP_OLLAMA_URL": "https://example.com"},
        {"MDP_MODEL": "glm-5.3-flash:cloud"},
        {"MDP_MAX_CONCURRENCY": "2"},
        {"MDP_MAX_PDF_PAGES": "6"},
        {"MDP_AI_REPORTING": "true"},
    ],
)
def test_reject_unsafe_settings(env):
    with pytest.raises(ValidationError):
        MultimodalConfig.from_env(env)


def test_env_override():
    config = MultimodalConfig.from_env({"MDP_OCR_TIMEOUT": "20"})
    assert config.ocr_timeout == 20


def test_decimal_serialization():
    data = InvoiceData(total_amount=Decimal("2975.00"))
    assert data.model_dump(mode="json")["total_amount"] == "2975.00"


def test_reject_float():
    with pytest.raises(ValidationError):
        InvoiceData(total_amount=2975.0)


def test_reject_missing_evidence():
    with pytest.raises(ValidationError):
        InvoiceResult(
            status="needs_review", data=InvoiceData(supplier_name="Northlight")
        )


def test_ocr_candidate():
    evidence = Evidence(
        field="supplier_name",
        state="visual_candidate",
        raw_value="Northlight",
        source_id="page_1",
        page=1,
        excerpt="Supplier: Northlight",
        origin="ocr",
    )
    result = InvoiceResult(
        status="needs_review",
        data=InvoiceData(supplier_name="Northlight"),
        evidence=(evidence,),
    )
    assert result.status == "needs_review"


def test_reject_wrong_excerpt():
    with pytest.raises(ValidationError):
        Evidence(
            field="supplier_name",
            state="source_matched",
            raw_value="Northlight",
            source_id="page_1",
            page=1,
            excerpt="Supplier: Other",
            origin="pdf_text",
        )


def test_reject_ocr_as_electronic_text():
    with pytest.raises(ValidationError):
        Evidence(
            field="supplier_name",
            state="source_matched",
            raw_value="Northlight",
            source_id="page_1",
            page=1,
            excerpt="Supplier: Northlight",
            origin="ocr",
        )
