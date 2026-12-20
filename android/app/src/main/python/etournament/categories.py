"""Categorías de jugador: edad, veteranía, femenino, tramos de Elo y categorías propias.

Las categorías propias se guardan por torneo en la tabla `settings` (clave `cats_<tid>`)
como una lista JSON de reglas: {"label": "+50", "kind": "edad_min", "value": 50}.
Tipos de regla: edad_min, edad_max, femenino, elo_min, elo_max.
"""
from __future__ import annotations

import json
from datetime import date

# (slug, etiqueta, grupo, condición)
# Las categorías de edad son "hasta X años" (sub-12 incluye también sub-10 y sub-8).
AGE_LIMITS = [("sub-8", 8, "Sub-8"), ("sub-10", 10, "Sub-10"), ("sub-12", 12, "Sub-12"),
              ("sub-14", 14, "Sub-14"), ("sub-16", 16, "Sub-16"), ("sub-18", 18, "Sub-18")]

FILTERS: list[dict] = (
    [  # las de Elo van primero (por encima de las de sub-edad)
        {"slug": "sub-2000", "label": "Elo sub-2000", "group": "Elo"},
        {"slug": "sub-1800", "label": "Elo sub-1800", "group": "Elo"},
        {"slug": "sub-1600", "label": "Elo sub-1600", "group": "Elo"},
        {"slug": "2000+", "label": "Elo 2000 o más", "group": "Elo"},
        {"slug": "2200+", "label": "Elo 2200 o más", "group": "Elo"},
        {"slug": "sin-elo", "label": "Sin Elo", "group": "Elo"},
    ]
    + [{"slug": s, "label": lab, "group": "Edad"} for s, _, lab in AGE_LIMITS]
    + [
        {"slug": "veterano-50", "label": "Veteranos +50", "group": "Veteranía"},
        {"slug": "veterano-65", "label": "Veteranos +65", "group": "Veteranía"},
        {"slug": "femenino", "label": "Femenino", "group": "Sexo"},
    ]
)

FILTER_BY_SLUG = {f["slug"]: f for f in FILTERS}

CUSTOM_KINDS = {
    "edad_min": "Edad mínima (años cumplidos)",
    "edad_max": "Edad máxima (años cumplidos)",
    "femenino": "Solo jugadoras (femenino)",
    "elo_min": "Elo mínimo",
    "elo_max": "Elo máximo (excluye sin Elo)",
}

# categorías incorporadas que se ofrecen por defecto como clasificaciones del torneo
DEFAULT_ENABLED = ["sub-2000", "sub-1800", "sub-1600", "sin-elo",
                   "sub-8", "sub-10", "sub-12", "sub-14", "sub-16", "sub-18",
                   "veterano-50", "veterano-65", "femenino"]


def load_enabled(tid: int | None) -> list[str]:
    """Clasificaciones (categorías incorporadas) activadas en el torneo."""
    if not tid:
        return list(DEFAULT_ENABLED)
    try:
        from . import db

        raw = db.get_setting(f"cats_on_{int(tid)}", "")
        if raw == "":
            return list(DEFAULT_ENABLED)
        data = json.loads(raw)
    except Exception:
        return list(DEFAULT_ENABLED)
    if not isinstance(data, list):
        return list(DEFAULT_ENABLED)
    valid = {f["slug"] for f in FILTERS}
    return [s for s in data if isinstance(s, str) and s in valid]


def load_super(tid: int | None) -> bool:
    """¿Se permite subir a los podios de categorías superiores? (acumulativo; por defecto sí)."""
    if not tid:
        return True
    try:
        from . import db

        return db.get_setting(f"cats_super_{int(tid)}", "1") != "0"
    except Exception:
        return True


def save_super(tid: int, activo: bool) -> None:
    from . import db

    db.set_setting(f"cats_super_{int(tid)}", "1" if activo else "0")


def save_enabled(tid: int, slugs: list[str]) -> None:
    from . import db

    valid = {f["slug"] for f in FILTERS if f["slug"] != "absoluto"}
    db.set_setting(f"cats_on_{int(tid)}", json.dumps([s for s in slugs if s in valid]))


# formas en que la gente escribe el tipo de regla
_KIND_SYN = {
    "edad_min": "edad_min", "edad min": "edad_min", "edadmin": "edad_min", "mas de": "edad_min",
    "+": "edad_min", "mayor": "edad_min", "veterano": "edad_min", "veterania": "edad_min",
    "edad_max": "edad_max", "edad max": "edad_max", "edadmax": "edad_max", "menos de": "edad_max",
    "hasta": "edad_max", "sub": "edad_max", "menor": "edad_max",
    "femenino": "femenino", "femenina": "femenino", "mujeres": "femenino", "jugadora": "femenino",
    "elo_min": "elo_min", "elo min": "elo_min", "elomin": "elo_min",
    "elo_max": "elo_max", "elo max": "elo_max", "elomax": "elo_max",
}


def _norm_kind(raw: str) -> str:
    k = (raw or "").strip().lower()
    return _KIND_SYN.get(k, k if k in CUSTOM_KINDS else "")


def load_custom(tid: int | None) -> list[dict]:
    """Categorías propias de un torneo."""
    if not tid:
        return []
    try:
        from . import db

        raw = db.get_setting(f"cats_{int(tid)}", "")
        data = json.loads(raw) if raw else []
    except Exception:
        return []
    out = []
    if isinstance(data, list):
        for c in data:
            if isinstance(c, dict) and c.get("label") and _norm_kind(str(c.get("kind", ""))):
                out.append({"label": str(c["label"])[:24], "kind": _norm_kind(str(c["kind"])),
                            "value": int(c.get("value") or 0)})
    return out


def save_custom(tid: int, cats: list[dict]) -> None:
    from . import db

    db.set_setting(f"cats_{int(tid)}", json.dumps(cats, ensure_ascii=False))


def parse_custom_text(text: str) -> list[dict]:
    """Una regla por línea: «Etiqueta | tipo | valor». Ej.: «+50 | edad_min | 50»."""
    out: list[dict] = []
    seen: set[str] = set()
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.replace(";", "|").split("|")]
        if len(parts) < 2:
            raise ValueError(f"Línea no válida: «{line}». Usa: Etiqueta | tipo | valor")
        label = parts[0][:24]
        kind = _norm_kind(parts[1])
        if not kind:
            raise ValueError(f"Tipo desconocido en «{line}». Tipos: {', '.join(CUSTOM_KINDS)}")
        value = 0
        if len(parts) > 2 and parts[2]:
            try:
                value = int(parts[2].split()[0])
            except ValueError:
                raise ValueError(f"El valor de «{line}» debe ser un número") from None
        if kind in ("edad_min", "edad_max", "elo_min", "elo_max") and value <= 0:
            raise ValueError(f"Falta el número en «{line}»")
        if label.lower() in seen:
            continue
        seen.add(label.lower())
        out.append({"label": label, "kind": kind, "value": value})
    return out


def custom_to_text(cats: list[dict]) -> str:
    lines = []
    for c in cats:
        val = "" if c["kind"] == "femenino" else str(c.get("value") or 0)
        lines.append(f"{c['label']} | {c['kind']} | {val}".rstrip(" |"))
    return "\n".join(lines)


def _custom_of(entry_or_tid, custom: list[dict] | None) -> list[dict]:
    if custom is not None:
        return custom
    if isinstance(entry_or_tid, dict):
        return load_custom(entry_or_tid.get("tournament_id"))
    return load_custom(entry_or_tid)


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
    return next(lab for s, _, lab in AGE_LIMITS if s == slug)


def rule_matches(entry: dict, rule: dict, season: int | None = None) -> bool:
    a = age(entry, season)
    r = entry.get("rating") or 0
    kind = rule.get("kind")
    v = int(rule.get("value") or 0)
    if kind == "edad_min":
        return a is not None and a >= v
    if kind == "edad_max":
        return a is not None and a <= v
    if kind == "femenino":
        return bool(entry.get("female"))
    if kind == "elo_min":
        return r >= v
    if kind == "elo_max":
        return 0 < r <= v
    return False


def labels(entry: dict, season: int | None = None, custom: list[dict] | None = None) -> list[str]:
    """Etiquetas legibles para mostrar en fichas y listados."""
    out = []
    a = age(entry, season)
    if a is not None:
        grupo = age_group(entry, season)
        if grupo != "absoluto":
            out.append(age_group_label(entry, season))
        if a >= 65:
            out.append("Veterano +65")
        elif a >= 50:
            out.append("Veterano +50")
    if entry.get("female"):
        out.append("Femenino")
    for rule in _custom_of(entry, custom):
        if rule_matches(entry, rule, season) and rule["label"] not in out:
            out.append(rule["label"])
    if not out:  # sin ninguna categoría específica → «Absoluto»
        out.append("Absoluto")
    return out


def matches(entry: dict, slug: str, season: int | None = None, custom: list[dict] | None = None) -> bool:
    if not slug or slug in ("todos", "absoluto"):
        return True
    if slug.startswith("cat:"):
        try:
            idx = int(slug.split(":", 1)[1])
        except ValueError:
            return True
        reglas = _custom_of(entry, custom)
        return bool(0 <= idx < len(reglas) and rule_matches(entry, reglas[idx], season))
    a = age(entry, season)
    r = entry.get("rating") or 0
    if slug in ("femenino",):
        return bool(entry.get("female"))
    if slug == "veterano-50":
        return a is not None and a >= 50
    if slug == "veterano-65":
        return a is not None and a >= 65
    super_podios = load_super(entry.get("tournament_id"))
    if slug.startswith("sub-") and slug.split("-")[1].isdigit():
        limit = int(slug.split("-")[1])
        if limit <= 18:  # categoría de edad
            if a is None:
                return False
            if super_podios:
                return a < limit  # acumulativo: un sub-12 entra también en sub-14/16/18
            return age_group(entry, season) == slug  # solo su propia categoría
        # tramo de Elo: sub-2000, etc.
        if super_podios:
            return 0 < r < limit
        inferiores = sorted(int(f["slug"].split("-")[1]) for f in FILTERS
                            if f["group"] == "Elo" and f["slug"].startswith("sub-")
                            and f["slug"].split("-")[1].isdigit())
        idx = inferiores.index(limit) if limit in inferiores else -1
        minimo = inferiores[idx - 1] if idx > 0 else 0
        return minimo <= r < limit if r > 0 else False
    if slug.endswith("+"):
        try:
            limit = int(slug[:-1])
        except ValueError:
            return True
        return r >= limit
    if slug == "sin-elo":
        return r <= 0
    return True


def filter_label(slug: str, custom: list[dict] | None = None) -> str:
    if slug and slug.startswith("cat:") and custom is not None:
        try:
            idx = int(slug.split(":", 1)[1])
            if 0 <= idx < len(custom):
                return custom[idx]["label"]
        except ValueError:
            pass
    return (FILTER_BY_SLUG.get(slug) or {}).get("label", "Todos")


def filters_all(custom: list[dict] | None = None, enabled: list[str] | None = None) -> list[dict]:
    """Filtros incorporados (+ solo los activados) y categorías propias (slug cat:0, cat:1…)."""
    out: list[dict] = []
    for f in FILTERS:
        if f["slug"] == "absoluto" or enabled is None or f["slug"] in enabled:
            out.append(f)
    for i, c in enumerate(custom or []):
        out.append({"slug": f"cat:{i}", "label": c["label"], "group": "Categorías propias"})
    return out
