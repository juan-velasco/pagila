from fastapi import FastAPI, Query
from typing import List, Dict, Any, Optional
import databases
import math
from fastapi.exceptions import HTTPException

DATABASE_URL = "postgresql+asyncpg://postgres:123456@pagila/postgres"

database = databases.Database(DATABASE_URL)
app = FastAPI()

# Campos permitidos para ordenación
ORDER_FIELDS = {"title", "release_year", "length", "film_id"}
DIRECTIONS = {"asc", "desc"}

@app.on_event("startup")
async def startup():
    await database.connect()

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()

@app.get("/peliculas")
async def get_movies(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    release_year: Optional[int] = Query(None),
    title: Optional[str] = Query(None),
    order_by: str = Query("title"),
    direction: str = Query("asc")
) -> Dict[str, Any]:
    offset = (page - 1) * per_page

  # Validar parámetros de orden
    if order_by not in ORDER_FIELDS:
        raise HTTPException(status_code=400, detail=f"Campo de orden no válido: {order_by}")
    if direction.lower() not in DIRECTIONS:
        raise HTTPException(status_code=400, detail=f"Dirección de orden no válida: {direction}")

    order_sql = f"{order_by} {direction.upper()}"    
    
    filters = []
    values = {}

    if release_year is not None:
        filters.append("release_year = :release_year")
        values["release_year"] = release_year

    if title is not None:
        filters.append("title ILIKE :title")
        values["title"] = f"%{title}%"

    where_clause = ""
    if filters:
        where_clause = "WHERE " + " AND ".join(filters)

    # Consulta de totales
    total_query = f"SELECT COUNT(*) FROM film {where_clause}"
    total_results = await database.fetch_val(total_query, values=values)
    total_pages = math.ceil(total_results / per_page)

    # Consulta paginada
    query = f"""
        SELECT film_id, title, release_year, length
        FROM film
        {where_clause}
        ORDER BY {order_sql}
        LIMIT :limit OFFSET :offset
    """
    values["limit"] = per_page
    values["offset"] = offset

    results = await database.fetch_all(query=query, values=values)

    return {
        "page": page,
        "per_page": per_page,
        "total_results": total_results,
        "total_pages": total_pages,
        "results": [dict(r) for r in results]
    }