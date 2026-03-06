from __future__ import annotations
from time import perf_counter
from collections import deque
from typing import List, Tuple, Optional, Set

# from player import Player
# from board import HexBoard
from tests.stubs import Player, HexBoard


TIME_BUDGET = 4.85  # margen bajo 5s
INF = 10**15
WIN = 10**12
TOPK_ROOT = 12         # candidatos en la raíz (tu jugada)
TOPK_REPLY = 10        # candidatos en respuesta del rival
ENDGAME_EMPTY_THRESHOLD = 12
DEPTH_DEFAULT = 2
DEPTH_ENDGAME = 3


class SearchTimeout(Exception):
    pass


def other(pid: int) -> int:
    return 2 if pid == 1 else 1


def choose_params(n: int, empties: int):
    # TOPK según N
    if n <= 7:
        topk_root, topk_reply = 14, 12
        t1, t2 = 25, 10
    elif n == 9:
        topk_root, topk_reply = 12, 10
        t1, t2 = 45, 18
    else:
        topk_root, topk_reply = 10, 8
        t1, t2 = 70, 25

    # depth según fase (vacías)
    if empties > t1:
        depth = 2
    elif empties > t2:
        depth = 3
    else:
        depth = 4  # final (solo si el tiempo aguanta bien)

    return topk_root, topk_reply, depth


def neighbors_evenr(r: int, c: int, n: int) -> List[Tuple[int, int]]:
    if r % 2 == 0:
        deltas = [(0, -1), (0, +1), (-1, 0), (-1, +1), (+1, 0), (+1, +1)]
    else:
        deltas = [(0, -1), (0, +1), (-1, -1), (-1, 0), (+1, -1), (+1, 0)]

    out: List[Tuple[int, int]] = []
    for dr, dc in deltas:
        rr, cc = r + dr, c + dc
        if 0 <= rr < n and 0 <= cc < n:
            out.append((rr, cc))
    return out


def legal_moves(grid: List[List[int]]) -> List[Tuple[int, int]]:
    n = len(grid)
    return [(r, c) for r in range(n) for c in range(n) if grid[r][c] == 0]


def apply_move(grid: List[List[int]], move: Tuple[int, int], pid: int) -> None:
    r, c = move
    grid[r][c] = pid


def undo_move(grid: List[List[int]], move: Tuple[int, int]) -> None:
    r, c = move
    grid[r][c] = 0


def count_empty(grid: List[List[int]]) -> int:
    n = len(grid)
    return sum(1 for r in range(n) for c in range(n) if grid[r][c] == 0)


def dist_bfs(grid: List[List[int]], pid: int) -> int:
    """
    Costo mínimo para conectar los bordes del jugador pid:
      - celda propia: costo 0
      - celda vacía: costo 1
      - celda rival: bloqueada (no se puede pasar)
    Usa 0-1 BFS (deque) porque los costos son 0 o 1.
    """
    n = len(grid)
    opp = other(pid)

    dist = [[INF] * n for _ in range(n)]
    dq = deque()

    def cell_cost(r: int, c: int) -> Optional[int]:
        v = grid[r][c]
        if v == opp:
            return None  # bloqueada
        return 0 if v == pid else 1  # propia=0, vacía=1

    # Inicialización según el borde de inicio
    if pid == 1:
        # izquierda -> derecha: start = col 0, goal = col n-1
        for r in range(n):
            cost = cell_cost(r, 0)
            if cost is None:
                continue
            dist[r][0] = cost
            if cost == 0:
                dq.appendleft((r, 0))
            else:
                dq.append((r, 0))

        while dq:
            r, c = dq.popleft()
            if c == n - 1:
                return dist[r][c]
            base = dist[r][c]
            for rr, cc in neighbors_evenr(r, c, n):
                cost = cell_cost(rr, cc)
                if cost is None:
                    continue
                nd = base + cost
                if nd < dist[rr][cc]:
                    dist[rr][cc] = nd
                    if cost == 0:
                        dq.appendleft((rr, cc))
                    else:
                        dq.append((rr, cc))

    else:
        # arriba -> abajo: start = row 0, goal = row n-1
        for c in range(n):
            cost = cell_cost(0, c)
            if cost is None:
                continue
            dist[0][c] = cost
            if cost == 0:
                dq.appendleft((0, c))
            else:
                dq.append((0, c))

        while dq:
            r, c = dq.popleft()
            if r == n - 1:
                return dist[r][c]
            base = dist[r][c]
            for rr, cc in neighbors_evenr(r, c, n):
                cost = cell_cost(rr, cc)
                if cost is None:
                    continue
                nd = base + cost
                if nd < dist[rr][cc]:
                    dist[rr][cc] = nd
                    if cost == 0:
                        dq.appendleft((rr, cc))
                    else:
                        dq.append((rr, cc))

    return INF  # no existe camino (bloqueo total)

def find_immediate_win(grid, pid, moves):
    for mv in moves:
        apply_move(grid, mv, pid)
        won = (dist_bfs(grid, pid) == 0)
        undo_move(grid, mv)
        if won:
            return mv
    return None

def evaluate(grid: List[List[int]], pid: int) -> int:
    """
    Evaluación desde la perspectiva del jugador pid (el que queremos favorecer).
    Terminal:
      - si pid ya conectó => +WIN
      - si el rival conectó => -WIN
    No-terminal:
      score = dist(rival) - dist(pid)
    """
    opp = other(pid)
    d_pid = dist_bfs(grid, pid)
    if d_pid == 0:
        return +WIN
    d_opp = dist_bfs(grid, opp)
    if d_opp == 0:
        return -WIN
    return 10 * (d_opp - d_pid)


def fast_move_score(grid: List[List[int]], mv: Tuple[int, int], me: int) -> int:
    """
    Score para ordenar candidatos:
      + vecinos propios (conectar)
      + vecinos del rival (bloquear)
      + preferencia centro suave
    """
    n = len(grid)
    r, c = mv
    opp = other(me)

    own_adj = 0
    opp_adj = 0
    for rr, cc in neighbors_evenr(r, c, n):
        v = grid[rr][cc]
        if v == me:
            own_adj += 1
        elif v == opp:
            opp_adj += 1

    center = (n - 1) / 2.0
    center_bonus = - (abs(r - center) + abs(c - center))  # más cerca al centro => mayor

    # Pesos simples
    return 5 * own_adj + 4 * opp_adj + int(0.5 * center_bonus)


def candidate_moves(grid: List[List[int]], me: int, topk: int) -> List[Tuple[int, int]]:
    """
    Genera candidatos sin explorar todo:
    - Si tablero vacío o casi vacío: centro
    - Si no: vacías adyacentes a cualquier ficha (mía o rival)
    - Completa con centro si quedan pocas
    - Devuelve TOP-K ordenado por fast_move_score
    """
    n = len(grid)

    # Si está vacío: juega centro directamente
    empties = count_empty(grid)
    if empties == n * n:
        mid = n // 2
        return [(mid, mid)]

    # Recolectar vacías vecinas de fichas
    cand = set()

    stones = []
    any_stone = False
    for r in range(n):
        for c in range(n):
            if grid[r][c] != 0:
                stones.append((r, c))

    for r, c in stones:
        for a, b in neighbors_evenr(r, c, n):
            if grid[a][b] == 0:
                cand.add((a, b))
            # radio 2
            for x, y in neighbors_evenr(a, b, n):
                if grid[x][y] == 0:
                    cand.add((x, y))

    # Si por alguna razón no hay piedras (caso raro), usa centro
    # if not any_stone:
    #     mid = n // 2
    #     return [(mid, mid)]

    # Si quedó muy pequeño, completa con vacías cercanas al centro
    if len(cand) < topk:
        mid = n // 2
        # espiral simple por filas/cols (suficiente)
        for dr in range(-n, n + 1):
            for dc in range(-n, n + 1):
                r = mid + dr
                c = mid + dc
                if 0 <= r < n and 0 <= c < n and grid[r][c] == 0:
                    cand.add((r, c))
                    if len(cand) >= topk:
                        break
            if len(cand) >= topk:
                break

    moves = list(cand)
    moves.sort(key=lambda mv: fast_move_score(grid, mv, me), reverse=True)
    return moves[:topk]


def minimax(
    grid: List[List[int]],
    depth: int,
    alpha: int,
    beta: int,
    to_move: int,
    me: int,
    deadline: float,
) -> int:
    if perf_counter() >= deadline:
        raise SearchTimeout

    empties = count_empty(grid)
    if depth == 0 or empties == 0:
        return evaluate(grid, to_move)

    # Si el tablero ya está muy lleno, explorar todo es barato y más exacto
    if empties <= ENDGAME_EMPTY_THRESHOLD:
        moves = legal_moves(grid)
    else:
        topk = TOPK_ROOT if to_move == me else TOPK_REPLY
        moves = candidate_moves(grid, to_move, topk)

    if not moves:
        return evaluate(grid, me)

    best = -INF
    nxt = other(to_move)

    for mv in moves:
        if perf_counter() >= deadline:
            raise SearchTimeout

        apply_move(grid, mv, to_move)
        val = -minimax(grid, depth - 1, -beta, -alpha, nxt, me, deadline)
        undo_move(grid, mv)

        if val > best:
            best = val
        if best > alpha:
            alpha = best
        if alpha >= beta:
            break

    return best


def choose_root_move(
    grid: List[List[int]],
    me: int,
    deadline: float,
    depth: int,
) -> Tuple[int, int]:
    # Candidatos en raíz (o centro si vacío)
    empties = count_empty(grid)
    if empties == 0:
        return (0, 0)
    if empties <= ENDGAME_EMPTY_THRESHOLD:
        moves = legal_moves(grid)
    else:
        moves = candidate_moves(grid, me, TOPK_ROOT)

    # 1) ganar en 1
    mw = find_immediate_win(grid, me, moves)
    if mw is not None:
        return mw

    # 2) bloquear win en 1 del rival
    opp = other(me)
    opp_moves = candidate_moves(grid, opp, TOPK_REPLY)  # o legal_moves en final
    ow = find_immediate_win(grid, opp, opp_moves)
    if ow is not None and grid[ow[0]][ow[1]] == 0:
        return ow
    
    moves.sort(key=lambda mv: fast_move_score(grid, mv, me), reverse=True)

    top = moves[:8]
    rest = moves[8:]

    scored = []
    for mv in top:
        apply_move(grid, mv, me)
        scored.append((evaluate(grid, me), mv))
        undo_move(grid, mv)

    scored.sort(reverse=True, key=lambda x: x[0])
    moves = [mv for _, mv in scored] + rest

    # fallback: primera vacía
    fallback = moves[0] if moves else legal_moves(grid)[0]

    best_move = fallback
    best_val = -INF
    alpha, beta = -INF, INF

    for mv in moves:
        if perf_counter() >= deadline:
            break
        apply_move(grid, mv, me)
        val = -minimax(grid, depth - 1, -beta, -alpha, other(me), me, deadline)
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

        # fallback global: primera vacía del tablero
        n = len(grid)
        fallback: Optional[Tuple[int, int]] = None
        for r in range(n):
            for c in range(n):
                if grid[r][c] == 0:
                    fallback = (r, c)
                    break
            if fallback is not None:
                break
        if fallback is None:
            return (0, 0)

        empties = count_empty(grid)
        depth = DEPTH_ENDGAME if empties <= ENDGAME_EMPTY_THRESHOLD else DEPTH_DEFAULT

        try:
            mv = choose_root_move(grid, me, deadline, depth)
            r, c = mv
            if not (0 <= r < n and 0 <= c < n) or grid[r][c] != 0:
                return fallback
            return mv
        except SearchTimeout:
            return fallback
        except Exception:
            return fallback