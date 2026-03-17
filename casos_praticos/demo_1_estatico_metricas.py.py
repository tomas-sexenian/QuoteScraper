import json
import sys
from pathlib import Path
from pprint import pprint

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.models import Quote, Tag
from tests import qa as qa_module


def build_valid_quote():
    return Quote(
        text="Quality is not an act, it is a habit.",
        author="Aristotle",
        author_url="https://quotes.toscrape.com/author/Aristotle",
        tags=[
            Tag(
                name="quality",
                url="https://quotes.toscrape.com/tag/quality/page/1/",
            )
        ],
        goodreads_url="https://www.goodreads.com/author/show/2192.Aristotle",
    )


def test_model_validation_accepts_well_formed_data():
    print("\n[ORADOR 1] Verificacion de requisitos estructurales")
    quote = build_valid_quote()
    pprint(quote.model_dump(mode="json"))
    assert quote.author == "Aristotle"
    assert quote.tags[0].name == "quality"


def test_model_validation_rejects_invalid_urls():
    print("\n[ORADOR 1] El modelo detecta un defecto antes de usar el dato")
    with pytest.raises(ValidationError) as error:
        Quote(
            text="This record should fail validation.",
            author="Broken Author",
            author_url="not-a-url",
            tags=[
                {
                    "name": "broken",
                    "url": "https://quotes.toscrape.com/tag/broken/page/1/",
                }
            ],
            goodreads_url="https://www.goodreads.com/author/show/1.Broken",
        )

    pprint(error.value.errors())
    assert "author_url" in str(error.value)


def test_qa_report_shows_metrics_and_invalid_records(tmp_path, monkeypatch):
    print("\n[ORADOR 1] QA y metricas sobre un dataset controlado")
    data_path = tmp_path / "demo_data.json"
    report_path = tmp_path / "demo_qa_report.txt"

    pages = [
        {
            "page": 1,
            "url": "https://quotes.toscrape.com/",
            "quotes": [
                build_valid_quote().model_dump(mode="json"),
            ],
        },
        {
            "page": 2,
            "url": "https://quotes.toscrape.com/page/2/",
            "quotes": [
                {
                    "text": "A record with poor quality data.",
                    "author": None,
                    "author_url": "https://quotes.toscrape.com/author/Unknown",
                    "tags": [],
                    "goodreads_url": "not-a-url",
                }
            ],
        },
    ]

    data_path.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    monkeypatch.setattr(qa_module, "DATA_FILE", data_path)
    monkeypatch.setattr(qa_module, "QA_REPORT_FILE", report_path)

    qa_module.run_qa()
    report = report_path.read_text(encoding="utf-8")
    print(report)

    assert "Valid records: 1" in report
    assert "Invalid records: 1" in report
    assert "Invalid goodreads_url: 1 occurrences" in report


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-s", str(Path(__file__).resolve())]))
