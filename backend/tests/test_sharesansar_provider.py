from datetime import date

import httpx
import pytest

from app.ingestion.providers.sharesansar import (
    COMPANY_LIST_URL,
    PAGE_URL,
    SEARCH_URL,
    ShareSansarProvider,
)


PAGE_HTML = '<meta name="_token" content="test-csrf-token">'
RESULT_HTML = """
<table id="headFixed">
  <thead>
    <tr>
      <th>S.No</th><th>Symbol</th><th>Open</th><th>High</th><th>Low</th>
      <th>Close</th><th>Vol</th><th>Turnover</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>1</td><td>NABIL</td><td>500.00</td><td>520.00</td><td>495.00</td>
      <td>510.00</td><td>10,000.00</td><td>5,100,000.00</td>
    </tr>
  </tbody>
</table>
"""


@pytest.mark.asyncio
async def test_provider_uses_date_filter_and_parses_all_symbols():
    seen_posts = []

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and str(request.url) == PAGE_URL:
            return httpx.Response(200, text=PAGE_HTML)
        if request.method == "POST" and str(request.url) == SEARCH_URL:
            seen_posts.append(request)
            return httpx.Response(200, text=RESULT_HTML)
        return httpx.Response(404)

    provider = ShareSansarProvider(
        request_interval_seconds=0,
        transport=httpx.MockTransport(handler),
    )
    records = await provider.fetch_daily_ohlcv_bulk(
        date(2026, 1, 5), date(2026, 1, 5)
    )

    assert len(seen_posts) == 1
    assert "date=2026-01-05" in str(seen_posts[0].content)
    assert len(records) == 1
    assert records[0].symbol == "NABIL"
    assert str(records[0].close_price) == "510.00"
    assert records[0].volume == 10000
    assert str(records[0].turnover) == "5100000.00"
    assert provider.metadata.provider_name == "ShareSansar"


@pytest.mark.asyncio
async def test_provider_skips_nepse_weekend_dates():
    post_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal post_count
        if request.method == "GET":
            return httpx.Response(200, text=PAGE_HTML)
        if request.method == "POST":
            post_count += 1
        return httpx.Response(200, text=RESULT_HTML)

    provider = ShareSansarProvider(
        request_interval_seconds=0,
        transport=httpx.MockTransport(handler),
    )
    records = await provider.fetch_daily_ohlcv_bulk(
        date(2026, 1, 9), date(2026, 1, 10)
    )

    assert post_count == 0
    assert records == []


@pytest.mark.asyncio
async def test_provider_reads_company_symbol_name_and_listing_date():
    company_page = (
        '<select id="sector"><option value="1">Commercial Bank</option>'
        "</select>"
    )
    company_json = (
        '{"draw":1,"recordsTotal":1,"recordsFiltered":1,"data":['
        '{"symbol":"<a>NABIL</a>",'
        '"companyname":"<a>Nabil Bank Limited</a>",'
        '"listing_date":"1985-11-24"}]}'
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert str(request.url).startswith(COMPANY_LIST_URL)
        return httpx.Response(
            200,
            text=company_page if not request.url.query else company_json,
            headers={
                "content-type": (
                    "text/html" if not request.url.query else "application/json"
                )
            },
        )

    provider = ShareSansarProvider(
        request_interval_seconds=0,
        transport=httpx.MockTransport(handler),
    )
    records = await provider.fetch_company_master()

    assert len(records) == 1
    assert records[0].provider_symbol == "NABIL"
    assert records[0].company_name == "Nabil Bank Limited"
    assert records[0].sector_name == "Commercial Bank"
    assert records[0].sector_code == "1"
    assert records[0].listed_date == date(1985, 11, 24)


@pytest.mark.asyncio
async def test_provider_reports_bad_rows_and_keeps_valid_rows():
    invalid_row = """
      <tr>
        <td>2</td><td>BAD</td><td>500</td><td>490</td><td>480</td>
        <td>510</td><td>100</td><td>51000</td>
      </tr>
    """
    response_html = RESULT_HTML.replace("</tbody>", invalid_row + "</tbody>")

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, text=PAGE_HTML)
        return httpx.Response(200, text=response_html)

    provider = ShareSansarProvider(
        request_interval_seconds=0,
        transport=httpx.MockTransport(handler),
    )
    records = await provider.fetch_daily_ohlcv_bulk(
        date(2026, 1, 5), date(2026, 1, 5)
    )

    assert [record.symbol for record in records] == ["NABIL"]
    assert len(provider.last_errors) == 1
    assert provider.last_errors[0].provider_symbol == "BAD"
    assert provider.last_errors[0].trading_date == date(2026, 1, 5)
