from __future__ import annotations
from time import perf_counter
from typing import List, Tuple, Optional

# from player import Player
# from board import HexBoard
from tests.stubs import Player, HexBoard


TIME_BUDGET = 4.85  # margen bajo 5s
INF = 10**15
WIN = 10**12


class SearchTimeout(Exception):
    """Se lanza cuando se supera el deadline de la jugada."""
    pass


def other(pid: int) -> int:
    return 2 if pid == 1 else 1


def neighbors_evenr(r: int, c: int, n: int) -> List[Tuple[int, int]]:
    """
    Devuelve los vecinos (hasta 6) usando even-r layout:
    - filas pares y filas impares tienen diagonales diferentes.
    """
    if r % 2 == 0:  # fila par
        deltas = [
            (0, -1), (0, +1),
            (-1, 0), (-1, +1),
            (+1, 0), (+1, +1),
        ]
    else:  # fila impar
        deltas = [
            (0, -1), (0, +1),
            (-1, -1), (-1, 0),
            (+1, -1), (+1, 0),
        ]

    out: List[Tuple[int, int]] = []
    for dr, dc in deltas:
        rr, cc = r + dr, c + dc
        if 0 <= rr < n and 0 <= cc < n:
            out.append((rr, cc))
    return out


def legal_moves(grid: List[List[int]]) -> List[Tuple[int, int]]:
    """Todas las celdas vacías (0)."""
    n = len(grid)
    moves: List[Tuple[int, int]] = []
    for r in range(n):
        for c in range(n):
            if grid[r][c] == 0:
                moves.append((r, c))
    return moves


def apply_move(grid: List[List[int]], move: Tuple[int, int], pid: int) -> None:
    """Coloca una ficha (modifica el grid in-place)."""
    r, c = move
    grid[r][c] = pid


def undo_move(grid: List[List[int]], move: Tuple[int, int]) -> None:
    """Revierte la jugada (deja la celda vacía)."""
    r, c = move
    grid[r][c] = 0


def has_connection(grid: List[List[int]], pid: int) -> bool:
    """
    Jugador 1 (pid=1): conecta izquierda -> derecha.
    Jugador 2 (pid=2): conecta arriba -> abajo.
    Se hace DFS/BFS sobre celdas del mismo jugador.
    """
    n = len(grid)
    seen = [[False] * n for _ in range(n)]
    stack: List[Tuple[int, int]] = []

    if pid == 1:
        # arrancar desde el borde izquierdo (col 0)
        for r in range(n):
            if grid[r][0] == pid:
                seen[r][0] = True
                stack.append((r, 0))

        while stack:
            r, c = stack.pop()
            if c == n - 1:  # llegó a borde derecho
                return True
            for rr, cc in neighbors_evenr(r, c, n):
                if not seen[rr][cc] and grid[rr][cc] == pid:
                    seen[rr][cc] = True
                    stack.append((rr, cc))

    else:
        # pid == 2: arrancar desde el borde superior (row 0)
        for c in range(n):
            if grid[0][c] == pid:
                seen[0][c] = True
                stack.append((0, c))

        while stack:
            r, c = stack.pop()
            if r == n - 1:  # llegó a borde inferior
                return True
            for rr, cc in neighbors_evenr(r, c, n):
                if not seen[rr][cc] and grid[rr][cc] == pid:
                    seen[rr][cc] = True
                    stack.append((rr, cc))

    return False


def evaluate(grid: List[List[int]], me: int) -> int:
    opp = other(me)
    n = len(grid)

    # terminal primero
    if has_connection(grid, me):
        return +WIN
    if has_connection(grid, opp):
        return -WIN

    # span: cuánto “cubre” el jugador en su eje objetivo
    # me = 1: mira columnas min/max; me = 2: mira filas min/max
    def span_for(pid: int) -> int:
        mn = INF
        mx = -INF
        for r in range(n):
            for c in range(n):
                if grid[r][c] == pid:
                    if pid == 1:
                        mn = min(mn, c)
                        mx = max(mx, c)
                    else:
                        mn = min(mn, r)
                        mx = max(mx, r)
        if mx < 0:
            return 0
        return int(mx - mn)

    me_span = span_for(me)
    opp_span = span_for(opp)

    # conectividad local: sumar cuántos vecinos del mismo color tiene cada ficha
    me_adj = 0
    opp_adj = 0
    for r in range(n):
        for c in range(n):
            v = grid[r][c]
            if v == 0:
                continue
            same = 0
            for rr, cc in neighbors_evenr(r, c, n):
                if grid[rr][cc] == v:
                    same += 1
            if v == me:
                me_adj += same
            else:
                opp_adj += same

    # centro suave: ayuda en apertura sin ser determinante
    center = (n - 1) / 2.0
    me_center = 0.0
    opp_center = 0.0
    for r in range(n):
        for c in range(n):
            v = grid[r][c]
            if v == 0:
                continue
            dist = abs(r - center) + abs(c - center)
            if v == me:
                me_center -= dist
            else:
                opp_center -= dist

    # Combina barato (pesos simples)
    score = 3 * (me_span - opp_span) + 1 * (me_adj - opp_adj) + 0.2 * (me_center - opp_center)
    return int(score)


def negamax_ab(
    grid: List[List[int]],
    depth: int,
    alpha: int,
    beta: int,
    to_move: int,
    me: int,
    deadline: float,
) -> int:
    """
    Negamax:
    - Devuelve un valor desde la perspectiva del jugador 'me'
    - Usa alpha-beta
    - Corta por deadline
    """
    if perf_counter() >= deadline:
        raise SearchTimeout

    moves = legal_moves(grid)
    if depth == 0 or not moves:
        # "color" ajusta el signo según quién debe mover en este nodo
        color = +1 if to_move == me else -1
        return color * evaluate(grid, me)

    best = -INF
    opp = other(to_move)

    for mv in moves:
        apply_move(grid, mv, to_move)
        val = -negamax_ab(grid, depth - 1, -beta, -alpha, opp, me, deadline)
        undo_move(grid, mv)

        if val > best:
            best = val
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break  # poda

    return best


def choose_root_move_stage1(
    grid: List[List[int]],
    me: int,
    deadline: float,
    depth: int = 2,
) -> Tuple[int, int]:
    """
    Elige la mejor jugada en la raíz.
    En Etapa 1 exploramos todas las vacías (luego Etapa 2 hará TOP-K).
    """
    moves = legal_moves(grid)
    if not moves:
        return (0, 0)

    best_move = moves[0]
    best_val = -INF
    alpha, beta = -INF, INF

    for mv in moves:
        if perf_counter() >= deadline:
            break

        apply_move(grid, mv, me)
        val = -negamax_ab(grid, depth - 1, -beta, -alpha, other(me), me, deadline)
        undo_move(grid, mv)

        if val > best_val:
            best_val = val
            best_move = mv
        if val > alpha:
            alpha = val

    return best_move


class SmartPlayer(Player):
    def play(self, board: HexBoard) -> tuple:
        grid = board.board
        me = self.player_id
        deadline = perf_counter() + TIME_BUDGET

        # fallback: primera celda vacía
        fallback: Optional[Tuple[int, int]] = None
        n = len(grid)
        for r in range(n):
            for c in range(n):
                if grid[r][c] == 0:
                    fallback = (r, c)
                    break
            if fallback is not None:
                break
        if fallback is None:
            return (0, 0)

        try:
            mv = choose_root_move_stage1(grid, me, deadline, depth=2)
            r, c = mv
            # sanity check: debe ser legal
            if not (0 <= r < n and 0 <= c < n) or grid[r][c] != 0:
                return fallback
            return mv
        except SearchTimeout:
            return fallback
        except Exception:
            # robustez en torneo: nunca tirar error
            return fallback