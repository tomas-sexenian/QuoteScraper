import json
import sys
from pathlib import Path
from pprint import pprint

import pytest
from requests.exceptions import HTTPError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.models import Quote, Tag
from src.scraper import scraper_runner
from src.scraper.utils.scraper_utils import append_page_data
from tests import qa as qa_module


def build_quote(text, author):
    return Quote(
        text=text,
        author=author,
        author_url=f"https://quotes.toscrape.com/author/{author.replace(' ', '-')}",
        tags=[
            Tag(
                name="demo",
                url="https://quotes.toscrape.com/tag/demo/page/1/",
            )
        ],
        goodreads_url=f"https://www.goodreads.com/author/show/{author.replace(' ', '_')}",
    )


def test_unit_append_page_data_creates_expected_json(tmp_path):
    print("\n[ORADOR 3] Prueba unitaria sobre persistencia JSON")
    output_file = tmp_path / "unit_output.json"
    quote = build_quote("Testing shows what the code really does.", "Kent Beck")

    append_page_data("https://quotes.toscrape.com/page/7/", [quote], str(output_file))
    stored = json.loads(output_file.read_text(encoding="utf-8"))
    pprint(stored)

    assert stored[0]["page"] == 7
    assert stored[0]["quotes"][0]["author"] == "Kent Beck"


def test_integration_process_single_page_retries_after_rate_limit(tmp_path, monkeypatch):
    print("\n[ORADOR 3] Prueba de integracion con retry automatico")
    output_file = tmp_path / "integration_output.json"
    quote = build_quote("Make it work, make it right, make it fast.", "Kent Beck")

    class FakeParser:
        def __init__(self):
            self.calls = 0

        def parse_quotes_from_page(self, current_url):
            self.calls += 1
            if self.calls == 1:
                response = type("Response", (), {"status_code": 429})()
                error = HTTPError("Too many requests")
                error.response = response
                raise error
            return [quote]

    parser = FakeParser()
    monkeypatch.setattr(scraper_runner.time, "sleep", lambda _: None)

    success = scraper_runner.process_single_page(
        parser,
        "https://quotes.toscrape.com/page/1/",
        str(output_file),
    )
    stored = json.loads(output_file.read_text(encoding="utf-8"))
    pprint(stored)

    assert success is True
    assert parser.calls == 2
    assert stored[0]["quotes"][0]["text"] == "Make it work, make it right, make it fast."


def test_system_scrape_all_pages_and_run_qa(tmp_path, monkeypatch):
    print("\n[ORADOR 3] Prueba de sistema end-to-end con QA automatizado")
    output_file = tmp_path / "system_output.json"
    report_file = tmp_path / "system_qa_report.txt"
    first_page = "https://quotes.toscrape.com/page/1/"
    second_page = "https://quotes.toscrape.com/page/2/"

    page_quotes = {
        first_page: [build_quote("Programs must be written for people to read.", "Harold Abelson")],
        second_page: [build_quote("Code is like humor. When you have to explain it, it is bad.", "Cory House")],
    }

    class FakeCrawlerParser:
        def parse_quotes_from_page(self, current_url):
            return page_quotes[current_url]

        def get_next_page_url(self, current_url, seen_urls):
            if current_url == first_page:
                return second_page
            return ""

    monkeypatch.setattr(scraper_runner.time, "sleep", lambda _: None)
    scraper_runner.scrape_all_quote_pages(FakeCrawlerParser(), first_page, str(output_file))

    data = json.loads(output_file.read_text(encoding="utf-8"))
    monkeypatch.setattr(qa_module, "DATA_FILE", output_file)
    monkeypatch.setattr(qa_module, "QA_REPORT_FILE", report_file)
    qa_module.run_qa()
    report = report_file.read_text(encoding="utf-8")

    pprint(data)
    print(report)

    assert [page["page"] for page in data] == [1, 2]
    assert "Valid records: 2" in report
    assert "All pages are unique." in report


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-s", str(Path(__file__).resolve())]))
