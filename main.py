#!/usr/bin/env python3
"""CLI para monitoreo de comentarios de Farmatodo."""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime

import click
from apscheduler.schedulers.blocking import BlockingScheduler
from sqlalchemy import func, select

from src.config import settings
from src.database import Product, Review, ScrapeRun, get_session, init_db
from src.monitor import run_extraction


def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


@click.group()
@click.option("-v", "--verbose", is_flag=True, help="Activar logs detallados")
def cli(verbose: bool) -> None:
    """Monitor de comentarios públicos de productos Farmatodo."""
    setup_logging(verbose)


@cli.command("init-db")
def init_db_cmd() -> None:
    """Inicializa las tablas de la base de datos."""
    init_db()
    click.echo(f"Base de datos lista: {settings.database_url}")


@cli.command("scrape")
@click.option("--term", default=None, help="Término de búsqueda (por defecto: SEARCH_TERM del .env)")
@click.option("--limit", default=None, type=int, help="Máximo de productos a procesar")
def scrape_cmd(term: str | None, limit: int | None) -> None:
    """Ejecuta una extracción completa de productos y comentarios."""
    init_db()
    click.echo(f"Iniciando extracción para término: {term or settings.search_term}")
    run = run_extraction(term, product_limit=limit)
    click.echo(
        f"Extracción {run.status}: {run.products_found} productos, "
        f"{run.new_reviews} comentarios nuevos, {run.reviews_saved} comentarios totales"
    )
    if run.status == "failed":
        click.echo(f"Error: {run.error_message}", err=True)
        sys.exit(1)


@cli.command("monitor")
@click.option("--term", default=None, help="Término de búsqueda")
@click.option(
    "--interval",
    default=None,
    type=int,
    help="Intervalo en minutos entre ejecuciones",
)
def monitor_cmd(term: str | None, interval: int | None) -> None:
    """Ejecuta extracciones periódicas en segundo plano."""
    init_db()
    minutes = interval or settings.monitor_interval_minutes
    search_term = term or settings.search_term

    def job() -> None:
        click.echo(f"\n[{datetime.now().isoformat()}] Ejecutando monitoreo...")
        run = run_extraction(search_term)
        click.echo(
            f"Resultado: {run.products_found} productos, "
            f"{run.new_reviews} comentarios nuevos"
        )

    click.echo(f"Monitoreo activo cada {minutes} minutos para '{search_term}'")
    job()

    scheduler = BlockingScheduler()
    scheduler.add_job(job, "interval", minutes=minutes, id="farmatodo_monitor")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        click.echo("Monitoreo detenido.")


@cli.command("stats")
@click.option("--term", default=None, help="Filtrar por término de búsqueda")
def stats_cmd(term: str | None) -> None:
    """Muestra estadísticas de la base de datos."""
    init_db()
    session = get_session()
    try:
        product_query = select(func.count(Product.id))
        review_query = select(func.count(Review.id))
        if term:
            product_query = product_query.where(Product.search_term == term)
            review_query = review_query.join(Product).where(Product.search_term == term)

        products_count = session.scalar(product_query) or 0
        reviews_count = session.scalar(review_query) or 0
        text_reviews = session.scalar(
            select(func.count(Review.id)).where(
                Review.review_text.is_not(None),
                Review.review_text != "",
            )
        ) or 0

        click.echo(f"Productos: {products_count}")
        click.echo(f"Comentarios totales: {reviews_count}")
        click.echo(f"Comentarios con texto: {text_reviews}")
        click.echo(f"Calificaciones sin texto: {reviews_count - text_reviews}")

        last_run = session.scalar(
            select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(1)
        )
        if last_run:
            click.echo(
                f"Última ejecución: {last_run.status} "
                f"({last_run.started_at}) - {last_run.new_reviews} nuevos"
            )
    finally:
        session.close()


@cli.command("export")
@click.option("--term", default=None, help="Filtrar por término de búsqueda")
@click.option("--output", "-o", default="reviews_export.json", help="Archivo de salida JSON")
@click.option("--with-text-only", is_flag=True, help="Solo comentarios con texto")
def export_cmd(term: str | None, output: str, with_text_only: bool) -> None:
    """Exporta comentarios almacenados a JSON."""
    init_db()
    session = get_session()
    try:
        stmt = select(Review, Product).join(Product)
        if term:
            stmt = stmt.where(Product.search_term == term)
        if with_text_only:
            stmt = stmt.where(Review.review_text.is_not(None), Review.review_text != "")

        rows = session.execute(stmt).all()
        payload = [
            {
                "review_id": review.external_id,
                "product_id": product.external_id,
                "product_name": product.name,
                "product_url": product.url,
                "author": review.author_nickname,
                "rating": review.rating,
                "title": review.title,
                "text": review.review_text,
                "is_ratings_only": review.is_ratings_only,
                "submission_time": review.submission_time.isoformat() if review.submission_time else None,
            }
            for review, product in rows
        ]

        with open(output, "w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)

        click.echo(f"Exportados {len(payload)} comentarios a {output}")
    finally:
        session.close()


@cli.command("list-products")
@click.option("--term", default=None, help="Filtrar por término de búsqueda")
@click.option("--limit", default=20, help="Cantidad máxima a mostrar")
def list_products_cmd(term: str | None, limit: int) -> None:
    """Lista productos almacenados."""
    init_db()
    session = get_session()
    try:
        stmt = select(Product).order_by(Product.name)
        if term:
            stmt = stmt.where(Product.search_term == term)
        products = session.scalars(stmt.limit(limit)).all()

        for product in products:
            review_count = session.scalar(
                select(func.count(Review.id)).where(Review.product_id == product.id)
            ) or 0
            click.echo(f"- [{product.external_id}] {product.name} ({review_count} comentarios)")
            click.echo(f"  {product.url}")
    finally:
        session.close()


if __name__ == "__main__":
    cli()
