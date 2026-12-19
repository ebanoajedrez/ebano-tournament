"""Categorías de jugador: edad, veteranía, femenino y tramos de Elo."""
from __future__ import annotations

from datetime import date

# (slug, etiqueta, grupo, condición)
# Las categorías de edad son "hasta X años" (sub-12 incluye también sub-10 y sub-8).
AGE_LIMITS = [("sub-8", 8, "Sub-8"), ("sub-10", 10, "Sub-10"), ("sub-12", 12, "Sub-12"),
              ("sub-14", 14, "Sub-14"), ("sub-16", 16, "Sub-16"), ("sub-18", 18, "Sub-18")]

FILTERS: list[dict] = (
    [{"slug": s, "label": lab, "group": "Edad"} for s, _, lab in AGE_LIMITS]
    + [
        {"slug": "absoluto", "label": "Absoluto (todos)", "group": "Edad"},
        {"slug": "veterano-50", "label": "Veteranos +50", "group": "Veteranía"},
        {"slug": "veterano-65", "label": "Veteranos +65", "group": "Veteranía"},
        {"slug": "femenino", "label": "Femenino", "group": "Sexo"},
        {"slug": "sub-2000", "label": "Elo sub-2000", "group": "Elo"},
        {"slug": "sub-1800", "label": "Elo sub-1800", "group": "Elo"},
        {"slug": "sub-1600", "label": "Elo sub-1600", "group": "Elo"},
        {"slug": "2000+", "label": "Elo 2000 o más", "group": "Elo"},
        {"slug": "2200+", "label": "Elo 2200 o más", "group": "Elo"},
        {"slug": "sin-elo", "label": "Sin Elo", "group": "Elo"},
    ]
)

FILTER_BY_SLUG = {f["slug"]: f for f in FILTERS}


def age(entry: dict, season: int | None = None) -> int | None:
    by = entry.get("birth_year") or 0
    if not by:
        return None
    season = season or date.today().year
    a = season - int(by)
    return a if 0 < a < 120 else None


def age_group(entry: dict, season: int | None = None) -> str:
    a = age(entry, season)
    if a is None:
        return "absoluto"
    for slug, limit, _ in AGE_LIMITS:
        if a < limit:
            return slug
    return "absoluto"


def age_group_label(entry: dict, season: int | None = None) -> str:
    slug = age_group(entry, season)
    if slug == "absoluto":
        return "Absoluto"
    return next(lab for s, _, lab in AGE_LIMITS if s == slug).replace("-", "-")


def labels(entry: dict, season: int | None = None) -> list[str]:
    """Etiquetas legibles para mostrar en fichas y listados."""
    out = []
    a = age(entry, season)
    if a is not None:
        out.append(age_group_label(entry, season))
        if a >= 65:
            out.append("Veterano +65")
        elif a >= 50:
            out.append("Veterano +50")
    if entry.get("female"):
        out.append("Femenino")
    r = entry.get("rating") or 0
    if r <= 0:
        out.append("Sin Elo")
    return out


def matches(entry: dict, slug: str, season: int | None = None) -> bool:
    if not slug or slug in ("todos", "absoluto"):
        return True
    a = age(entry, season)
    r = entry.get("rating") or 0
    if slug in ("femenino",):
        return bool(entry.get("female"))
    if slug == "veterano-50":
        return a is not None and a >= 50
    if slug == "veterano-65":
        return a is not None and a >= 65
    if slug.startswith("sub-") and slug.split("-")[1].isdigit():
        limit = int(slug.split("-")[1])
        if limit <= 18:  # categoría de edad
            return a is not None and a < limit
        # tramo de Elo: sub-2000, etc.
        return 0 < r < limit
    if slug.endswith("+"):
        try:
            limit = int(slug[:-1])
        except ValueError:
            return True
        return r >= limit
    if slug == "sin-elo":
        return r <= 0
    return True


def filter_label(slug: str) -> str:
    return (FILTER_BY_SLUG.get(slug) or {}).get("label", "Todos")
