# Monitor de Comentarios Farmatodo

Aplicación en Python para **monitorear y extraer comentarios públicos** de productos en [Farmatodo Venezuela](https://www.farmatodo.com.ve).

## Funcionalidades

- Busca productos por término (ej. `leti`) usando la API de Algolia de Farmatodo
- Visita cada producto y extrae sus comentarios públicos desde Bazaarvoice
- Almacena productos y comentarios en base de datos SQLite (configurable)
- Evita duplicados mediante IDs externos
- Modo de monitoreo periódico con intervalo configurable
- Exportación de comentarios a JSON

## Requisitos

- Python 3.10+
- Conexión a internet

## Instalación

```bash
pip install -r requirements.txt
cp .env.example .env
python main.py init-db
```

## Uso

### Extracción única

```bash
python main.py scrape
python main.py scrape --term leti
```

### Monitoreo periódico

```bash
python main.py monitor --interval 60
```

### Ver estadísticas

```bash
python main.py stats
python main.py stats --term leti
```

### Listar productos

```bash
python main.py list-products --term leti --limit 10
```

### Exportar comentarios

```bash
python main.py export -o reviews_export.json
python main.py export --with-text-only -o comentarios_con_texto.json
```

## Configuración (.env)

| Variable | Descripción | Por defecto |
|----------|-------------|-------------|
| `DATABASE_URL` | URL de conexión SQLAlchemy | `sqlite:///data/farmatodo_reviews.db` |
| `SEARCH_TERM` | Término de búsqueda | `leti` |
| `MONITOR_INTERVAL_MINUTES` | Intervalo del monitor | `60` |
| `REQUEST_DELAY_SECONDS` | Pausa entre peticiones HTTP | `0.5` |
| `REVIEWS_PAGE_SIZE` | Reseñas por página en Bazaarvoice | `100` |

## Arquitectura

```
main.py                 # CLI principal
src/
  config.py             # Configuración
  database.py           # Modelos SQLAlchemy
  monitor.py            # Orquestador de extracción
  http_client.py        # Cliente HTTP
  scrapers/
    products.py         # Búsqueda de productos (Algolia)
    reviews.py          # Extracción de comentarios (Bazaarvoice)
```

## Flujo de extracción

1. **Productos**: consulta `api-search.farmatodo.com` (Algolia) con el término indicado y pagina todos los resultados.
2. **Comentarios**: para cada producto, consulta `api.bazaarvoice.com` con el ID del producto.
3. **Almacenamiento**: guarda en SQLite solo comentarios nuevos (por `external_id`).

## Notas

- Los comentarios provienen de Bazaarvoice, el proveedor de reseñas de Farmatodo.
- Algunas reseñas son solo calificación numérica (`is_ratings_only=true`) sin texto.
- Respeta los tiempos de espera entre peticiones para no sobrecargar los servicios.
