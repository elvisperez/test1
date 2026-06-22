"""Extracción de productos desde Algolia (Farmatodo)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from src.config import settings
from src.http_client import HttpClient

logger = logging.getLogger(__name__)

ALGOLIA_URL = "https://api-search.farmatodo.com/1/indexes/*/queries"


@dataclass
class ProductData:
    external_id: str
    name: str
    brand: str | None
    category: str | None
    price: float | None
    url: str


class ProductScraper:
    def __init__(self, client: HttpClient | None = None) -> None:
        self.client = client or HttpClient()

    def search_products(self, query: str | None = None, hits_per_page: int = 24) -> list[ProductData]:
        term = query or settings.search_term
        products: list[ProductData] = []
        page = 0

        while True:
            hits, nb_pages = self._fetch_page(term, page, hits_per_page)
            for hit in hits:
                product = self._parse_hit(hit)
                if product:
                    products.append(product)
            logger.info("Página %s/%s: %s productos", page + 1, nb_pages, len(hits))
            page += 1
            if page >= nb_pages:
                break

        logger.info("Total de productos encontrados para '%s': %s", term, len(products))
        return products

    def _fetch_page(self, query: str, page: int, hits_per_page: int) -> tuple[list[dict[str, Any]], int]:
        params = (
            f"hitsPerPage={hits_per_page}"
            f"&filters=outofstore%3Afalse"
            f"&page={page}"
            f"&facets=marca%2Ccategorie"
        )
        payload = {
            "requests": [
                {
                    "query": query,
                    "indexName": settings.algolia_index,
                    "params": params,
                }
            ]
        }
        headers = {
            "Content-Type": "application/json",
            "x-algolia-application-id": settings.algolia_app_id,
            "x-algolia-api-key": settings.algolia_api_key,
            "x-country": "VE",
            "x-anonymous": "true",
        }
        data = self.client.post_json(ALGOLIA_URL, payload, headers=headers)
        result = data["results"][0]
        return result.get("hits", []), result.get("nbPages", 1)

    def _parse_hit(self, hit: dict[str, Any]) -> ProductData | None:
        external_id = str(hit.get("objectID", "")).strip()
        slug = str(hit.get("url", "")).strip()
        if not external_id or not slug:
            return None

        name = (
            hit.get("mediaDescription")
            or hit.get("grayDescription")
            or hit.get("largeDescription")
            or slug.replace("-", " ")
        )
        name = " ".join(str(name).split())

        product_url = f"{settings.farmatodo_base_url}/producto/{slug}"
        price = hit.get("fullPrice")
        if price is not None:
            try:
                price = float(price)
            except (TypeError, ValueError):
                price = None

        return ProductData(
            external_id=external_id,
            name=name,
            brand=hit.get("marca"),
            category=hit.get("categorie"),
            price=price,
            url=product_url,
        )
