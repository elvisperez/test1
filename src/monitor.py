"""Orquestador de extracción y almacenamiento."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import settings
from src.database import Product, Review, ScrapeRun, get_session, init_db
from src.http_client import HttpClient
from src.scrapers.products import ProductData, ProductScraper
from src.scrapers.reviews import ReviewData, ReviewScraper

logger = logging.getLogger(__name__)


class ReviewMonitor:
    def __init__(self, session: Session | None = None) -> None:
        self.session = session or get_session()
        self._owns_session = session is None
        self.client = HttpClient()
        self.product_scraper = ProductScraper(self.client)
        self.review_scraper = ReviewScraper(self.client)

    def close(self) -> None:
        if self._owns_session:
            self.session.close()

    def run(self, search_term: str | None = None, product_limit: int | None = None) -> ScrapeRun:
        term = search_term or settings.search_term
        run = ScrapeRun(search_term=term, status="running")
        self.session.add(run)
        self.session.commit()

        new_reviews = 0
        try:
            products = self.product_scraper.search_products(term)
            if product_limit:
                products = products[:product_limit]
            run.products_found = len(products)

            for index, product_data in enumerate(products, start=1):
                logger.info("[%s/%s] Procesando: %s", index, len(products), product_data.name)
                product = self._upsert_product(product_data, term)
                reviews = self.review_scraper.fetch_reviews_for_product(product_data.external_id)
                new_reviews += self._save_reviews(product, reviews)

            run.reviews_saved = self._count_reviews_for_term(term)
            run.new_reviews = new_reviews
            run.status = "completed"
        except Exception as exc:
            logger.exception("Error durante la extracción")
            run.status = "failed"
            run.error_message = str(exc)
            raise
        finally:
            run.finished_at = datetime.now(timezone.utc)
            self.session.commit()

        return run

    def _upsert_product(self, data: ProductData, search_term: str) -> Product:
        product = self.session.scalar(select(Product).where(Product.external_id == data.external_id))
        if product:
            product.name = data.name
            product.brand = data.brand
            product.category = data.category
            product.price = data.price
            product.url = data.url
            product.search_term = search_term
            product.updated_at = datetime.now(timezone.utc)
        else:
            product = Product(
                external_id=data.external_id,
                name=data.name,
                brand=data.brand,
                category=data.category,
                price=data.price,
                url=data.url,
                search_term=search_term,
            )
            self.session.add(product)
        self.session.commit()
        self.session.refresh(product)
        return product

    def _save_reviews(self, product: Product, reviews: list[ReviewData]) -> int:
        new_count = 0
        for review_data in reviews:
            exists = self.session.scalar(
                select(Review.id).where(Review.external_id == review_data.external_id)
            )
            if exists:
                continue

            review = Review(
                external_id=review_data.external_id,
                product_id=product.id,
                author_nickname=review_data.author_nickname,
                rating=review_data.rating,
                title=review_data.title,
                review_text=review_data.review_text,
                is_ratings_only=review_data.is_ratings_only,
                moderation_status=review_data.moderation_status,
                content_locale=review_data.content_locale,
                submission_time=review_data.submission_time,
            )
            self.session.add(review)
            new_count += 1

        self.session.commit()
        return new_count

    def _count_reviews_for_term(self, search_term: str) -> int:
        stmt = (
            select(func.count(Review.id))
            .join(Product)
            .where(Product.search_term == search_term)
        )
        return int(self.session.scalar(stmt) or 0)


def run_extraction(search_term: str | None = None, product_limit: int | None = None) -> ScrapeRun:
    init_db()
    monitor = ReviewMonitor()
    try:
        return monitor.run(search_term, product_limit=product_limit)
    finally:
        monitor.close()
