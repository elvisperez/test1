"""Extracción de comentarios desde Bazaarvoice."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

from src.config import settings
from src.http_client import HttpClient, discover_bazaarvoice_passkey

logger = logging.getLogger(__name__)

BAZAARVOICE_REVIEWS_URL = "https://api.bazaarvoice.com/data/reviews.json"


@dataclass
class ReviewData:
    external_id: str
    product_external_id: str
    author_nickname: str | None
    rating: int | None
    title: str | None
    review_text: str | None
    is_ratings_only: bool
    moderation_status: str | None
    content_locale: str | None
    submission_time: datetime | None


class ReviewScraper:
    def __init__(self, client: HttpClient | None = None, passkey: str | None = None) -> None:
        self.client = client or HttpClient()
        self._passkey = passkey

    @property
    def passkey(self) -> str:
        if not self._passkey:
            self._passkey = discover_bazaarvoice_passkey(self.client)
        return self._passkey

    def fetch_reviews_for_product(self, product_external_id: str) -> list[ReviewData]:
        reviews: list[ReviewData] = []
        offset = 0
        limit = settings.reviews_page_size

        while True:
            batch, total = self._fetch_page(product_external_id, offset, limit)
            reviews.extend(batch)
            offset += limit
            if offset >= total or not batch:
                break

        logger.info("Producto %s: %s comentarios extraídos", product_external_id, len(reviews))
        return reviews

    def _fetch_page(self, product_external_id: str, offset: int, limit: int) -> tuple[list[ReviewData], int]:
        params = {
            "apiversion": "5.4",
            "passkey": self.passkey,
            "Limit": str(limit),
            "Offset": str(offset),
            "Filter": f"ProductId:eq:{product_external_id}",
            "Sort": "SubmissionTime:desc",
        }
        query = "&".join(f"{key}={quote(str(value))}" for key, value in params.items())
        url = f"{BAZAARVOICE_REVIEWS_URL}?{query}"
        data = self.client.get_json(url)

        if data.get("HasErrors"):
            errors = data.get("Errors", [])
            raise RuntimeError(f"Error Bazaarvoice para producto {product_external_id}: {errors}")

        total = int(data.get("TotalResults") or 0)
        results = data.get("Results") or []
        return [self._parse_review(item) for item in results], total

    def _parse_review(self, item: dict[str, Any]) -> ReviewData:
        submission_time = None
        raw_time = item.get("SubmissionTime")
        if raw_time:
            submission_time = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))

        return ReviewData(
            external_id=str(item["Id"]),
            product_external_id=str(item.get("ProductId", "")),
            author_nickname=item.get("UserNickname"),
            rating=item.get("Rating"),
            title=item.get("Title"),
            review_text=item.get("ReviewText"),
            is_ratings_only=bool(item.get("IsRatingsOnly")),
            moderation_status=item.get("ModerationStatus"),
            content_locale=item.get("ContentLocale"),
            submission_time=submission_time,
        )
