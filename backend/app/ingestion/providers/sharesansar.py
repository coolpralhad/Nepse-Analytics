"""ShareSansar date-filter provider for daily NEPSE market data."""

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from html import unescape
from html.parser import HTMLParser
import json
import re
from typing import Sequence

import httpx

from app.ingestion.providers.base import MarketDataProvider
from app.ingestion.schemas.market_data import (
    ProviderCompanyRecord,
    ProviderMetadata,
    ProviderOHLCVRecord,
    ProviderRecordError,
)
from pydantic import ValidationError


PAGE_URL = "https://www.sharesansar.com/today-share-price"
SEARCH_URL = "https://www.sharesansar.com/ajaxtodayshareprice"
COMPANY_LIST_URL = "https://www.sharesansar.com/company-list"


class _ShareTableParser(HTMLParser):
    """Read cell text from the page's date-filter result table."""

    def __init__(self, target_table_id: str | None = "headFixed") -> None:
        super().__init__(convert_charrefs=True)
        self.target_table_id = target_table_id
        self.in_target_table = False
        self.in_row = False
        self.in_cell = False
        self.rows: list[list[str]] = []
        self.current_row: list[str] = []
        self.current_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag == "table" and (
            attributes.get("id") == self.target_table_id
            or self.target_table_id is None
        ):
            self.in_target_table = True
        elif self.in_target_table and tag == "tr":
            self.in_row = True
            self.current_row = []
        elif self.in_row and tag in {"td", "th"}:
            self.in_cell = True
            self.current_cell = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self.in_cell and tag in {"td", "th"}:
            self.current_row.append(" ".join("".join(self.current_cell).split()))
            self.current_cell = []
            self.in_cell = False
        elif self.in_target_table and tag == "tr":
            if self.current_row:
                self.rows.append(self.current_row)
            self.current_row = []
            self.in_row = False
        elif tag == "table" and self.in_target_table:
            self.in_target_table = False


class _SectorOptionsParser(HTMLParser):
    """Read sector IDs and labels from the public company-list selector."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_sector_select = False
        self.current_value: str | None = None
        self.current_text: list[str] = []
        self.options: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag == "select" and attributes.get("id") == "sector":
            self.in_sector_select = True
        elif self.in_sector_select and tag == "option":
            self.current_value = attributes.get("value")
            self.current_text = []

    def handle_data(self, data: str) -> None:
        if self.current_value is not None:
            self.current_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self.in_sector_select and tag == "option":
            if self.current_value is not None:
                name = " ".join("".join(self.current_text).split())
                self.options.append((self.current_value, name))
            self.current_value = None
            self.current_text = []
        elif tag == "select" and self.in_sector_select:
            self.in_sector_select = False


class ShareSansarProvider(MarketDataProvider):
    """Fetch full daily tables through ShareSansar's visible date search."""

    def __init__(
        self,
        request_interval_seconds: float = 1.0,
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if request_interval_seconds < 0:
            raise ValueError("request_interval_seconds must not be negative")
        self.request_interval_seconds = request_interval_seconds
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self._retrieved_at: datetime | None = None
        self._last_errors: list[ProviderRecordError] = []

    @property
    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider_name="ShareSansar",
            source_url=PAGE_URL,
            retrieved_at=self._retrieved_at or datetime.now(timezone.utc),
        )

    @property
    def supports_bulk_daily_ohlcv(self) -> bool:
        return True

    @property
    def last_errors(self) -> Sequence[ProviderRecordError]:
        return tuple(self._last_errors)

    async def fetch_company_master(self) -> Sequence[ProviderCompanyRecord]:
        records: list[ProviderCompanyRecord] = []
        seen_symbols: set[str] = set()
        page_size = 50
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            transport=self.transport,
        ) as client:
            page = await client.get(COMPANY_LIST_URL)
            page.raise_for_status()
            sector_parser = _SectorOptionsParser()
            sector_parser.feed(page.text)
            if not sector_parser.options:
                raise ValueError("ShareSansar company-list page has no sector options")

            request_count = 0
            draw = 1
            for sector_code, sector_name in sector_parser.options:
                start = 0
                while True:
                    if request_count and self.request_interval_seconds:
                        await asyncio.sleep(self.request_interval_seconds)
                    response = await client.get(
                        COMPANY_LIST_URL,
                        params=self._company_list_params(
                            draw, start, page_size, sector_code
                        ),
                        headers={"X-Requested-With": "XMLHttpRequest"},
                    )
                    request_count += 1
                    draw += 1
                    response.raise_for_status()
                    page_records = self._parse_company_response(
                        response.text, sector_name, sector_code
                    )
                    if not page_records:
                        break
                    for record in page_records:
                        if record.provider_symbol not in seen_symbols:
                            records.append(record)
                            seen_symbols.add(record.provider_symbol)
                    if len(page_records) < page_size:
                        break
                    start += page_size
            if not records:
                raise ValueError("ShareSansar company list did not contain company rows")
        return records

    @staticmethod
    def _company_list_params(
        draw: int,
        start: int,
        length: int,
        sector_code: str,
    ) -> dict[str, str | int]:
        fields = [
            "DT_Row_Index",
            "symbol",
            "companyname",
            "shares",
            "prom_share",
            "public_share",
            "paidup",
            "paidupcap",
            "marketcap",
            "listing_date",
            "ltp",
            "date",
        ]
        params: dict[str, str | int] = {
            "draw": draw,
            "start": start,
            "length": length,
            "search[value]": "",
            "search[regex]": "false",
            "sector": sector_code,
        }
        for index, field in enumerate(fields):
            params[f"columns[{index}][data]"] = field
            params[f"columns[{index}][name]"] = ""
            params[f"columns[{index}][searchable]"] = (
                "true" if index in {1, 2} else "false"
            )
            params[f"columns[{index}][orderable]"] = (
                "false" if index == 0 else "true"
            )
            params[f"columns[{index}][search][value]"] = ""
            params[f"columns[{index}][search][regex]"] = "false"
        return params

    async def fetch_daily_ohlcv(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> Sequence[ProviderOHLCVRecord]:
        records = await self.fetch_daily_ohlcv_bulk(start_date, end_date)
        wanted = symbol.strip().upper()
        return [record for record in records if record.symbol.upper() == wanted]

    async def fetch_daily_ohlcv_bulk(
        self,
        start_date: date,
        end_date: date,
    ) -> Sequence[ProviderOHLCVRecord]:
        if start_date > end_date:
            raise ValueError("start_date must be on or before end_date")

        records: list[ProviderOHLCVRecord] = []
        self._last_errors = []
        last_request_at: float | None = None
        async with httpx.AsyncClient(
            timeout=self.timeout_seconds,
            follow_redirects=True,
            transport=self.transport,
        ) as client:
            page = await client.get(PAGE_URL)
            page.raise_for_status()
            token = self._extract_csrf_token(page.text)

            current = start_date
            while current <= end_date:
                # NEPSE's regular weekly closure is Friday and Saturday.
                if current.weekday() not in {4, 5}:
                    if last_request_at is not None:
                        elapsed = asyncio.get_running_loop().time() - last_request_at
                        delay = self.request_interval_seconds - elapsed
                        if delay > 0:
                            await asyncio.sleep(delay)

                    try:
                        response, token = await self._request_date(
                            client, token, current
                        )
                    except Exception as exc:
                        # A provider failure for one date must not discard data
                        # already fetched or prevent requests for later dates.
                        self._last_errors.append(
                            ProviderRecordError(
                                message=(
                                    f"ShareSansar request failed for {current}: {exc}"
                                ),
                                trading_date=current,
                            )
                        )
                    else:
                        records.extend(
                            self._parse_response(
                                response.text, current, self._last_errors
                            )
                        )
                    finally:
                        last_request_at = asyncio.get_running_loop().time()
                current = date.fromordinal(current.toordinal() + 1)

        self._retrieved_at = datetime.now(timezone.utc)
        return records

    async def _request_date(
        self,
        client: httpx.AsyncClient,
        token: str,
        trading_date: date,
    ) -> tuple[httpx.Response, str]:
        for attempt in range(3):
            try:
                response = await client.post(
                    SEARCH_URL,
                    data={
                        "_token": token,
                        "sector": "all_sec",
                        "date": trading_date.isoformat(),
                    },
                    headers={
                        "Referer": PAGE_URL,
                        "X-CSRF-TOKEN": token,
                        "X-Requested-With": "XMLHttpRequest",
                        "Accept": "text/html, */*; q=0.01",
                    },
                )
            except httpx.TransportError:
                if attempt == 2:
                    raise
                await asyncio.sleep(2**attempt)
                continue

            if response.status_code == 419:
                page = await client.get(PAGE_URL)
                page.raise_for_status()
                token = self._extract_csrf_token(page.text)
                if attempt == 2:
                    raise httpx.HTTPStatusError(
                        "ShareSansar rejected refreshed CSRF token",
                        request=response.request,
                        response=response,
                    )
                await asyncio.sleep(2**attempt)
                continue

            if response.status_code == 202:
                raise RuntimeError(
                    "ShareSansar returned HTTP 202 without completed date data"
                )

            if response.status_code == 429 or response.status_code >= 500:
                if attempt == 2:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else 2**attempt
                except ValueError:
                    delay = 2**attempt
                await asyncio.sleep(max(delay, 0))
                continue

            response.raise_for_status()
            return response, token

        raise RuntimeError("ShareSansar date request exhausted retries")

    @staticmethod
    def _extract_csrf_token(page_html: str) -> str:
        match = re.search(
            r'<meta\s+name=["\'](?:csrf-token|_token)["\']\s+'
            r'content=["\']([^"\']+)',
            page_html,
            re.IGNORECASE,
        )
        if match is None:
            raise ValueError("ShareSansar page did not contain a CSRF token")
        return match.group(1)

    @classmethod
    def _parse_response(
        cls,
        response_html: str,
        trading_date: date,
        errors: list[ProviderRecordError] | None = None,
    ) -> list[ProviderOHLCVRecord]:
        parser = _ShareTableParser()
        parser.feed(response_html)
        rows = parser.rows
        if not rows:
            if "no record" in response_html.lower():
                return []
            raise ValueError("ShareSansar response did not contain the result table")

        header = [cls._normalise_header(value) for value in rows[0]]
        indexes = cls._column_indexes(header)
        data_rows = rows[1:] if "symbol" in header else rows
        records: list[ProviderOHLCVRecord] = []
        for row in data_rows:
            if len(row) <= max(indexes.values()):
                if errors is not None:
                    errors.append(
                        ProviderRecordError(
                            trading_date=trading_date,
                            message="ShareSansar row has too few columns",
                        )
                    )
                continue
            symbol = row[indexes["symbol"]].strip().upper()
            if not symbol or symbol.lower() in {"symbol", "no record found"}:
                continue
            try:
                records.append(
                    ProviderOHLCVRecord(
                        symbol=symbol,
                        trading_date=trading_date,
                        open_price=cls._required_decimal(
                            row[indexes["open"]], "open"
                        ),
                        high_price=cls._required_decimal(
                            row[indexes["high"]], "high"
                        ),
                        low_price=cls._required_decimal(
                            row[indexes["low"]], "low"
                        ),
                        close_price=cls._required_decimal(
                            row[indexes["close"]], "close"
                        ),
                        volume=cls._required_integer(
                            row[indexes["volume"]], "volume"
                        ),
                        turnover=cls._optional_decimal(
                            row[indexes["turnover"]]
                        ),
                    )
                )
            except (ValueError, ValidationError) as exc:
                if errors is None:
                    raise
                errors.append(
                    ProviderRecordError(
                        provider_symbol=symbol,
                        trading_date=trading_date,
                        message=str(exc),
                    )
                )
        return records

    @classmethod
    def _parse_company_response(
        cls,
        response_html: str,
        sector_name: str | None = None,
        sector_code: str | None = None,
    ) -> list[ProviderCompanyRecord]:
        try:
            payload = json.loads(response_html)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            rows = payload.get("data")
            if isinstance(rows, str):
                response_html = rows
            elif isinstance(rows, list) and rows and isinstance(rows[0], dict):
                mapped_records = []
                for row in rows:
                    record = cls._company_record_from_mapping(
                        row, sector_name, sector_code
                    )
                    if record is not None:
                        mapped_records.append(record)
                return mapped_records

        parser = _ShareTableParser(target_table_id=None)
        parser.feed(response_html)
        if not parser.rows:
            return []
        header = [cls._normalise_header(value) for value in parser.rows[0]]
        symbol_index = cls._find_header(header, {"symbol"}, fallback=1)
        company_index = cls._find_header(
            header, {"company", "companyname"}, fallback=2
        )
        listed_index = cls._find_header(
            header, {"listingdate", "listeddate"}, fallback=9
        )
        data_rows = parser.rows[1:] if "symbol" in header else parser.rows
        records: list[ProviderCompanyRecord] = []
        for row in data_rows:
            if len(row) <= max(symbol_index, company_index, listed_index):
                continue
            symbol = row[symbol_index].strip().upper()
            company_name = row[company_index].strip()
            if not symbol or not company_name:
                continue
            listed_text = row[listed_index].strip()
            listed_date = date.fromisoformat(listed_text) if listed_text else None
            records.append(
                ProviderCompanyRecord(
                    provider_symbol=symbol,
                    company_name=company_name,
                    sector_name=sector_name,
                    sector_code=sector_code,
                    listed_date=listed_date,
                )
            )
        return records

    @classmethod
    def _company_record_from_mapping(
        cls,
        row: dict,
        sector_name: str | None,
        sector_code: str | None,
    ) -> ProviderCompanyRecord | None:
        normalized = {
            cls._normalise_header(str(key)): value for key, value in row.items()
        }
        symbol = normalized.get("symbol") or normalized.get("providersymbol")
        company_name = (
            normalized.get("company")
            or normalized.get("companyname")
            or normalized.get("name")
        )
        if not symbol or not company_name:
            return None
        symbol = unescape(re.sub(r"<[^>]*>", "", str(symbol))).strip()
        company_name = unescape(re.sub(r"<[^>]*>", "", str(company_name))).strip()
        listed_value = normalized.get("listingdate") or normalized.get("listeddate")
        listed_date = None
        if listed_value:
            listed_date = date.fromisoformat(str(listed_value)[:10])
        sector = normalized.get("sector") or normalized.get("sectorname")
        return ProviderCompanyRecord(
            provider_symbol=symbol.upper(),
            company_name=company_name,
            sector_name=str(sector).strip() if sector else sector_name,
            sector_code=sector_code,
            listed_date=listed_date,
        )

    @staticmethod
    def _find_header(header: list[str], names: set[str], fallback: int) -> int:
        for name in names:
            if name in header:
                return header.index(name)
        return fallback

    @staticmethod
    def _normalise_header(value: str) -> str:
        return re.sub(r"[^a-z]", "", value.lower())

    @staticmethod
    def _column_indexes(header: list[str]) -> dict[str, int]:
        aliases = {
            "symbol": {"symbol"},
            "open": {"open"},
            "high": {"high"},
            "low": {"low"},
            "close": {"close"},
            "volume": {"vol", "volume"},
            "turnover": {"turnover"},
        }
        indexes: dict[str, int] = {}
        for field, names in aliases.items():
            for name in names:
                if name in header:
                    indexes[field] = header.index(name)
                    break
        if len(indexes) == len(aliases):
            return indexes

        # Fallback to the public table's current column positions when the
        # AJAX response contains body rows without a header row.
        return {
            "symbol": 1,
            "open": 3,
            "high": 4,
            "low": 5,
            "close": 6,
            "volume": 11,
            "turnover": 13,
        }

    @staticmethod
    def _optional_decimal(value: str) -> Decimal | None:
        cleaned = value.strip().replace(",", "")
        if cleaned in {"", "-", "--", "N/A"}:
            return None
        try:
            return Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid numeric market-data value: {value}") from exc

    @classmethod
    def _required_decimal(cls, value: str, field: str) -> Decimal:
        parsed = cls._optional_decimal(value)
        if parsed is None:
            raise ValueError(f"ShareSansar row is missing {field}")
        return parsed

    @classmethod
    def _required_integer(cls, value: str, field: str) -> int:
        parsed = cls._required_decimal(value, field)
        if parsed != parsed.to_integral_value():
            raise ValueError(f"ShareSansar {field} must be a whole number")
        return int(parsed)
