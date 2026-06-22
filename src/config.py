"""Configuración de la aplicación."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_url: str
    search_term: str
    search_url: str
    monitor_interval_minutes: int
    reviews_page_size: int
    request_delay_seconds: float
    algolia_app_id: str
    algolia_api_key: str
    algolia_index: str
    farmatodo_base_url: str
    bazaarvoice_passkey: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        search_term = os.getenv("SEARCH_TERM", "leti")
        base_url = os.getenv("FARMATODO_BASE_URL", "https://www.farmatodo.com.ve")
        search_url = os.getenv(
            "SEARCH_URL",
            f"{base_url}/buscar?product={search_term}&departamento=Todos&filtros=",
        )
        db_url = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'farmatodo_reviews.db'}")

        return cls(
            database_url=db_url,
            search_term=search_term,
            search_url=search_url,
            monitor_interval_minutes=int(os.getenv("MONITOR_INTERVAL_MINUTES", "60")),
            reviews_page_size=int(os.getenv("REVIEWS_PAGE_SIZE", "100")),
            request_delay_seconds=float(os.getenv("REQUEST_DELAY_SECONDS", "0.5")),
            algolia_app_id=os.getenv("ALGOLIA_APP_ID", "VCOJEYD2PO"),
            algolia_api_key=os.getenv("ALGOLIA_API_KEY", "869a91e98550dd668b8b1dc04bca9011"),
            algolia_index=os.getenv("ALGOLIA_INDEX", "products-venezuela"),
            farmatodo_base_url=base_url,
            bazaarvoice_passkey=os.getenv("BAZAARVOICE_PASSKEY"),
        )


settings = Settings.from_env()
