"""Ritmos de juego y Elo que se usa en cada uno."""
from __future__ import annotations

# (clave, etiqueta, campo de Elo en la ficha, etiqueta del Elo)
RHYTHMS = [
    ("clasico", "Clásico", "rating", "Elo clásico"),
    ("rapido", "Rápido", "rating_rapid", "Elo rápido"),
    ("blitz", "Blitz", "rating_blitz", "Elo blitz"),
    ("bala", "Bala (bullet)", "rating_blitz", "Elo blitz"),
]

BY_KEY = {k: {"key": k, "label": lab, "field": field, "elo_label": elo_lab} for k, lab, field, elo_lab in RHYTHMS}


def label(rhythm: str | None) -> str:
    return BY_KEY.get(rhythm or "clasico", BY_KEY["clasico"])["label"]


def field(rhythm: str | None) -> str:
    return BY_KEY.get(rhythm or "clasico", BY_KEY["clasico"])["field"]


def elo_label(rhythm: str | None) -> str:
    return BY_KEY.get(rhythm or "clasico", BY_KEY["clasico"])["elo_label"]


def elo_de(entry: dict, rhythm: str | None) -> int:
    """Elo del jugador para el ritmo del torneo (si no tiene, se usa el clásico)."""
    src = field(rhythm)
    v = int(entry.get(src) or 0)
    if v <= 0 and src != "rating":
        v = int(entry.get("rating") or 0)
    return v
