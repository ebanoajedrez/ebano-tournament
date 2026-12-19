"""Liga (round robin): calendario Berger y asignación de colores equilibrada."""
from __future__ import annotations

import random


def base_rounds(n: int) -> int:
    """Rondas de una liga simple: n-1 si n es par; n si es impar (con descanso)."""
    if n < 2:
        return 0
    return n - 1 if n % 2 == 0 else n


def total_rounds(n: int, double: bool = False) -> int:
    r = base_rounds(n)
    return r * 2 if double else r


def _circle(n_players: int) -> list[list[tuple[int, int]]]:
    """Método del círculo. Devuelve rondas con pares de índices 0..n_players-1.

    Si n_players es impar se añade un jugador ficticio (-1) que da el descanso.
    """
    n = n_players if n_players % 2 == 0 else n_players + 1
    arr = list(range(n))
    rounds = []
    for _ in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = arr[i], arr[n - 1 - i]
            if a == n_players:
                a = -1
            if b == n_players:
                b = -1
            pairs.append((a, b))
        rounds.append(pairs)
        arr = [arr[0], arr[-1]] + arr[1:-1]
    return rounds


def _color_penalty(hist: list[str], color: str) -> int:
    """Coste de dar `color` a un jugador con historial `hist`."""
    pen = 0
    if len(hist) >= 2 and hist[-1] == hist[-2] == color:
        pen += 1000
    whites = hist.count("w") + (1 if color == "w" else 0)
    blacks = hist.count("b") + (1 if color == "b" else 0)
    diff = whites - blacks
    if abs(diff) > 2:
        pen += 500 + 10 * (abs(diff) - 2)
    elif abs(diff) == 2:
        pen += 20
    if hist and hist[-1] == color:
        pen += 15
    pen += abs(diff) * 4
    return pen


PAIR_SPLIT_PENALTY = 350


def _total_penalty(assignments: list[list[tuple[int, int]]], n_players: int) -> int:
    hist: dict[int, list[str]] = {i: [] for i in range(n_players)}
    orientations: dict[tuple[int, int], list[bool]] = {}
    total = 0
    for games in assignments:
        for w, b in games:
            total += _color_penalty(hist[w], "w") + _color_penalty(hist[b], "b")
            hist[w].append("w")
            hist[b].append("b")
            key = (w, b) if w < b else (b, w)
            orientations.setdefault(key, []).append(w < b)
    # en doble vuelta, penalizar que una pareja juegue las dos partidas con el mismo color
    for key, lst in orientations.items():
        if len(lst) == 2 and lst[0] == lst[1]:
            total += PAIR_SPLIT_PENALTY
    return total


def _greedy_colors(games_by_round: list[list[tuple[int, int]]], n: int) -> list[list[tuple[int, int]]]:
    """Asignación inicial de colores, ronda a ronda, eligiendo la combinación más barata."""
    assignments: list[list[tuple[int, int]]] = []
    hist: dict[int, list[str]] = {i: [] for i in range(n)}
    for games in games_by_round:
        if len(games) > 10:
            chosen = []
            for a, b in games:
                wa = _color_penalty(hist[a], "w") + _color_penalty(hist[b], "b")
                wb = _color_penalty(hist[b], "w") + _color_penalty(hist[a], "b")
                chosen.append((a, b) if wa <= wb else (b, a))
        else:
            best: tuple[int, list[tuple[int, int]]] | None = None
            k = len(games)
            for mask in range(1 << k):
                pen = 0
                cand: list[tuple[int, int]] = []
                for i, (a, b) in enumerate(games):
                    if (mask >> i) & 1:
                        w, bl = a, b
                    else:
                        w, bl = b, a
                    pen += _color_penalty(hist[w], "w") + _color_penalty(hist[bl], "b")
                    cand.append((w, bl))
                if best is None or pen < best[0]:
                    best = (pen, cand)
            chosen = best[1] if best else []
        for w, b in chosen:
            hist[w].append("w")
            hist[b].append("b")
        assignments.append(chosen)
    return assignments


def _search_colors(assignments: list[list[tuple[int, int]]], n: int, rng: random.Random) -> tuple[int, list[list[tuple[int, int]]]]:
    """Búsqueda local: invierte colores de partidas para minimizar el coste total."""
    cur = _total_penalty(assignments, n)
    best_cost = cur
    best = [list(r) for r in assignments]
    moves = 0
    for _ in range(40):
        changed = False
        for games in assignments:
            for gi in range(len(games)):
                w, b = games[gi]
                games[gi] = (b, w)
                p = _total_penalty(assignments, n)
                moves += 1
                if p < cur or (p == cur and rng.random() < 0.2):
                    cur = p
                    changed = True
                    if p < best_cost:
                        best_cost = p
                        best = [list(r) for r in assignments]
                else:
                    games[gi] = (w, b)
                if moves > 3000 or best_cost < 100:
                    break
            if moves > 3000 or best_cost < 100:
                break
        if best_cost < 100:
            break
        if not changed:
            for _k in range(2):
                ri = rng.randrange(len(assignments))
                if assignments[ri]:
                    gi = rng.randrange(len(assignments[ri]))
                    w, b = assignments[ri][gi]
                    assignments[ri][gi] = (b, w)
            cur = _total_penalty(assignments, n)
    return best_cost, best


def build_schedule(entry_ids: list[int], double: bool = False) -> list[list[dict]]:
    """Calendario completo con colores equilibrados.

    En doble vuelta cada pareja juega dos veces, procurando una con cada color.

    Devuelve, por ronda, una lista de dicts:
      {"white_id": id|None, "black_id": id|None, "bye_id": id|None}
    """
    ids = list(entry_ids)
    n = len(ids)
    if n < 2:
        return []
    base = _circle(n)
    rounds_pairs = base + base if double else base

    games_by_round: list[list[tuple[int, int]]] = []
    byes_by_round: list[int | None] = []
    for rnd in rounds_pairs:
        games = [(a, b) for a, b in rnd if a != -1 and b != -1]
        bye = None
        for a, b in rnd:
            if a == -1:
                bye = b
            elif b == -1:
                bye = a
        games_by_round.append(games)
        byes_by_round.append(bye)

    rng = random.Random(20260101 + n * 97 + (1 if double else 0))
    first = _greedy_colors(games_by_round, n)
    best_cost = _total_penalty(first, n)
    best = first
    if best_cost > 100:
        for attempt in range(10):
            cand = [list(r) for r in _greedy_colors(games_by_round, n)]
            for _k in range(attempt + 1):
                ri = rng.randrange(len(cand))
                if cand[ri]:
                    gi = rng.randrange(len(cand[ri]))
                    w, b = cand[ri][gi]
                    cand[ri][gi] = (b, w)
            cost, sol = _search_colors(cand, n, rng)
            if cost < best_cost:
                best_cost, best = cost, sol
            if best_cost <= 100:
                break

    schedule: list[list[dict]] = []
    for ri, games in enumerate(best):
        row = [{"white_id": ids[w], "black_id": ids[b], "bye_id": None} for w, b in games]
        bye = byes_by_round[ri % len(byes_by_round)]
        if bye is not None:
            bid = ids[bye]
            row.append({"white_id": bid, "black_id": None, "bye_id": bid})
        schedule.append(row)
    return schedule
