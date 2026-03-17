import sys
from pathlib import Path
from pprint import pprint

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.scraper.quote_parser import QuotePageParser


class FakeResponse:
    def __init__(self, text="", status_code=200):
        self.text = text
        self.content = text.encode("utf-8")
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self.responses = responses

    def get(self, url, timeout=None):
        if url not in self.responses:
            raise AssertionError(f"No fake response registered for {url}")
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        return response


class FakeAuth:
    def __init__(self, base_url, session):
        self.base_url = base_url
        self.session = session


def build_parser(page_html, author_html, page_url="https://quotes.toscrape.com/page/1/"):
    author_url = "https://quotes.toscrape.com/author/Albert-Einstein"
    responses = {
        page_url: FakeResponse(page_html),
        author_url: FakeResponse(author_html),
    }
    auth = FakeAuth("https://quotes.toscrape.com/", FakeSession(responses))
    return QuotePageParser(auth), page_url


def test_parser_extracts_a_valid_quote():
    print("\n[ORADOR 2] Cuando no hay defectos, el parser construye el producto correctamente")
    page_html = """
    <html><body>
        <div class="quote">
            <span class="text">Simplicity is the ultimate sophistication.</span>
            <small class="author">Albert Einstein</small>
            <a href="/author/Albert-Einstein">about</a>
            <div class="tags">
                <a class="tag" href="/tag/simplicity/page/1/">simplicity</a>
                <a class="tag" href="/tag/design/page/1/">design</a>
            </div>
        </div>
    </body></html>
    """
    author_html = '<html><body><a href="https://www.goodreads.com/author/show/9810.Albert_Einstein">Goodreads</a></body></html>'

    parser, page_url = build_parser(page_html, author_html)
    quotes = parser.parse_quotes_from_page(page_url)
    pprint([quote.model_dump(mode="json") for quote in quotes])

    assert len(quotes) == 1
    assert quotes[0].author == "Albert Einstein"
    assert str(quotes[0].goodreads_url) == "https://www.goodreads.com/author/show/9810.Albert_Einstein"


def test_parser_skips_a_defective_quote_and_keeps_processing():
    print("\n[ORADOR 2] Error, defecto y falla en una sola demostracion")
    page_html = """
    <html><body>
        <div class="quote">
            <span class="text">A broken quote without author.</span>
            <a href="/author/Albert-Einstein">about</a>
            <div class="tags">
                <a class="tag" href="/tag/broken/page/1/">broken</a>
            </div>
        </div>
        <div class="quote">
            <span class="text">In the middle of difficulty lies opportunity.</span>
            <small class="author">Albert Einstein</small>
            <a href="/author/Albert-Einstein">about</a>
            <div class="tags">
                <a class="tag" href="/tag/opportunity/page/1/">opportunity</a>
            </div>
        </div>
    </body></html>
    """
    author_html = '<html><body><a href="https://www.goodreads.com/author/show/9810.Albert_Einstein">Goodreads</a></body></html>'

    parser, page_url = build_parser(page_html, author_html)
    quotes = parser.parse_quotes_from_page(page_url)
    pprint([quote.model_dump(mode="json") for quote in quotes])

    assert len(quotes) == 1
    assert quotes[0].text == "In the middle of difficulty lies opportunity."


def test_parser_prevents_pagination_loops():
    print("\n[ORADOR 2] Verificacion dinamica de navegacion segura entre paginas")
    page_url = "https://quotes.toscrape.com/page/1/"
    next_url = "https://quotes.toscrape.com/page/2/"
    page_html = '<html><body><li class="next"><a href="/page/2/">Next</a></li></body></html>'
    responses = {page_url: FakeResponse(page_html)}
    parser = QuotePageParser(FakeAuth("https://quotes.toscrape.com/", FakeSession(responses)))

    loop_detected = parser.get_next_page_url(page_url, {next_url})
    print({"current_page": page_url, "candidate_next_page": next_url, "result": loop_detected})

    assert loop_detected == ""


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-s", str(Path(__file__).resolve())]))
