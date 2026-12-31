"""Synchronize provider company records into the local security master."""

from dataclasses import dataclass
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion.schemas.market_data import ProviderCompanyRecord
from app.models.master import Company, Sector, Security


@dataclass
class CompanyMasterSyncResult:
    sectors_created: int = 0
    companies_created: int = 0
    securities_created: int = 0
    securities_unchanged: int = 0


class CompanyMasterSyncService:
    """Create local company/security rows for normalized provider records."""

    def __init__(self, session: Session):
        self.session = session

    def sync(
        self,
        records: Sequence[ProviderCompanyRecord],
    ) -> CompanyMasterSyncResult:
        result = CompanyMasterSyncResult()
        records_by_symbol = {
            record.provider_symbol.strip().upper(): record for record in records
        }
        try:
            for symbol, record in records_by_symbol.items():
                company_name = record.company_name.strip()
                sector = None
                if record.sector_code and record.sector_name:
                    sector = self.session.scalar(
                        select(Sector).where(Sector.code == record.sector_code)
                    )
                    if sector is None:
                        sector = Sector(
                            code=record.sector_code,
                            name=record.sector_name.strip(),
                        )
                        self.session.add(sector)
                        self.session.flush()
                        result.sectors_created += 1
                security = self.session.scalar(
                    select(Security).where(
                        Security.exchange == "NEPSE",
                        func.upper(Security.symbol) == symbol,
                    )
                )
                if security is not None:
                    company = self.session.get(Company, security.company_id)
                    if company is not None:
                        company.name = company_name
                        company.listed_date = record.listed_date
                        if sector is not None:
                            company.sector_id = sector.id
                    result.securities_unchanged += 1
                    continue

                company = self.session.scalar(
                    select(Company)
                    .where(func.lower(Company.name) == company_name.lower())
                    .limit(1)
                )
                if company is None:
                    company = Company(
                        name=company_name,
                        listed_date=record.listed_date,
                        sector_id=sector.id if sector is not None else None,
                    )
                    self.session.add(company)
                    self.session.flush()
                    result.companies_created += 1

                self.session.add(
                    Security(
                        company_id=company.id,
                        symbol=symbol,
                        exchange="NEPSE",
                        listed_date=record.listed_date,
                    )
                )
                result.securities_created += 1

            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return result
