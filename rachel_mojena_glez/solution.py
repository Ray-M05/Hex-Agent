from __future__ import annotations
from time import perf_counter
from collections import deque
from typing import List, Tuple, Optional

from player import Player
from board import HexBoard

TIME_BUDGET = 4.85  # margen bajo 5s
INF = 10**15
WIN = 10**12

class SearchTimeout(Exception):
    pass


def other(pid: int) -> int:
    return 2 if pid == 1 else 1


def choose_params(n: int, empties: int):
    # TOPK según N y fase
    if n <= 7:
        topk_root, topk_reply = 14, 12
    elif n == 9:
        topk_root, topk_reply = 12, 10
    else:
        topk_root, topk_reply = 10, 8

    if empties <= 12:
        topk_root = min(topk_root + 2, empties)
        topk_reply = min(topk_reply + 2, empties)

    return topk_root, topk_reply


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
      - celda rival: inf
    """
    n = len(grid)
    opp = other(pid)

    dist = [[INF] * n for _ in range(n)]
    dq = deque()

    def cell_cost(r: int, c: int) -> Optional[int]:
        v = grid[r][c]
        if v == opp:
            return None
        return 0 if v == pid else 1

    if pid == 1:
        # izquierda -> derecha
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
        # arriba -> abajo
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

    return INF

def find_immediate_win(grid, pid, moves):
    for mv in moves:
        apply_move(grid, mv, pid)
        try:
            won = (dist_bfs(grid, pid) == 0)
        finally:
            undo_move(grid, mv)
        if won:
            return mv
    return None


def support_potential(grid: List[List[int]], pid: int) -> int:
    """
    Cuenta casillas vacías que tienen 2 o más vecinos propios.
    """
    n = len(grid)
    score = 0

    for r in range(n):
        for c in range(n):
            if grid[r][c] != 0:
                continue

            own_adj = 0
            for rr, cc in neighbors_evenr(r, c, n):
                if grid[rr][cc] == pid:
                    own_adj += 1

            if own_adj >= 2:
                score += 1
                if own_adj >= 3:
                    score += 1

    return score

def common_empty_neighbors(
    grid: List[List[int]],
    a: Tuple[int, int],
    b: Tuple[int, int],
) -> List[Tuple[int, int]]:
    """
    Devuelve las casillas vacías que son vecinas comunes de a y b.
    """
    n = len(grid)
    na = set(neighbors_evenr(a[0], a[1], n))
    nb = set(neighbors_evenr(b[0], b[1], n))

    commons = []
    for r, c in na & nb:
        if grid[r][c] == 0:
            commons.append((r, c))
    return commons

def bridge_creation_score(
    grid: List[List[int]],
    mv: Tuple[int, int],
    me: int,
    d_before: Optional[int] = None,
) -> int:
    """
    Bonifica un puente si jugar mv reduce estrictamente
    el camino de costo mínimo actual
    """
    if d_before is None:
        d_before = dist_bfs(grid, me)

    apply_move(grid, mv, me)
    try:
        d_after = dist_bfs(grid, me)
    finally:
        undo_move(grid, mv)

    if d_after >= d_before:
        return 0

    n = len(grid)
    r, c = mv
    adj = set(neighbors_evenr(r, c, n))

    nearby_my = set()
    for ar, ac in adj:
        for br, bc in neighbors_evenr(ar, ac, n):
            if (br, bc) != (r, c) and grid[br][bc] == me:
                nearby_my.add((br, bc))

    score = 0

    for s in nearby_my:
        if s in adj:
            continue

        commons = common_empty_neighbors(grid, mv, s)
        k = len(commons)

        if k >= 2:
            score += 8

            sr, sc = s
            if me == 1:
                if abs(c - sc) >= abs(r - sr):
                    score += 2
            else:
                if abs(r - sr) >= abs(c - sc):
                    score += 2

        elif k == 1:
            score += 2

    return score


def evaluate(grid: List[List[int]], pid: int) -> int:
    """
    Evaluación
    Terminal:
      - si pid ya conectó => +WIN
      - si el rival conectó => -WIN
    No terminal:
      base = 8 * dist(rival) - 12 * dist(pid)
      extra = (support(pid) - support(rival))
    """
    opp = other(pid)
    d_pid = dist_bfs(grid, pid)
    if d_pid == 0:
        return +WIN

    d_opp = dist_bfs(grid, opp)
    if d_opp == 0:
        return -WIN

    support_pid = support_potential(grid, pid)
    support_opp = support_potential(grid, opp)

    return 8 * d_opp - 12 * d_pid + (support_pid - support_opp)


def fast_move_score(
    grid: List[List[int]],
    mv: Tuple[int, int],
    me: int,
    d_before: Optional[int] = None,
) -> int:
    """
    Score para ordenar candidatos:
      + vecinos propios
      + vecinos del rival
      + preferencia centro
      + bonus por tocar los bordes objetivo
      + bonus por crear puentes ofensivos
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
    center_bonus = -(abs(r - center) + abs(c - center))

    border_bonus = 0
    if me == 1:
        if c == 0 or c == n - 1:
            border_bonus += 3
    else:
        if r == 0 or r == n - 1:
            border_bonus += 3

    if d_before is None:
        d_before = dist_bfs(grid, me)

    bridge_bonus = bridge_creation_score(grid, mv, me, d_before)

    return (
        5 * own_adj
        + 2 * opp_adj
        + int(0.5 * center_bonus)
        + border_bonus
        + bridge_bonus
    )


def candidate_moves(grid: List[List[int]], me: int, topk: int) -> List[Tuple[int, int]]:
    """
    Genera candidatos sin explorar todo:
    - Si tablero vacío: centro
    - Si no: vacías adyacentes a cualquier ficha
    - Completa con cercanas al centro si faltan
    - Devuelve TOP-K ordenado por fast_move_score
    """
    n = len(grid)

    empties = count_empty(grid)
    if empties == n * n:
        mid = n // 2
        return [(mid, mid)]

    cand = set()
    stones = []
    for r in range(n):
        for c in range(n):
            if grid[r][c] != 0:
                stones.append((r, c))

    for r, c in stones:
        for a, b in neighbors_evenr(r, c, n):
            if grid[a][b] == 0:
                cand.add((a, b))
            for x, y in neighbors_evenr(a, b, n):
                if grid[x][y] == 0:
                    cand.add((x, y))

    if len(cand) < topk:
        mid = n // 2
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

    d_before = dist_bfs(grid, me)
    moves.sort(key=lambda mv: fast_move_score(grid, mv, me, d_before), reverse=True)

    return moves[:topk]


def minimax(
    grid: List[List[int]],
    depth: int,
    alpha: int,
    beta: int,
    to_move: int,
    me: int,
    deadline: float,
    topk_root, topk_reply, endgame_threshold,
) -> int:
    if perf_counter() >= deadline:
        raise SearchTimeout

    empties = count_empty(grid)
    if depth == 0 or empties == 0:
        return evaluate(grid, to_move)

    if empties <= endgame_threshold:
        moves = legal_moves(grid)
    else:
        topk = topk_root if to_move == me else topk_reply
        moves = candidate_moves(grid, to_move, topk)

    if not moves:
        return evaluate(grid, to_move)

    best = -INF
    nxt = other(to_move)

    for mv in moves:
        if perf_counter() >= deadline:
            raise SearchTimeout

        apply_move(grid, mv, to_move)
        try:
            val = -minimax(grid, depth - 1, -beta, -alpha, nxt, me, deadline, topk_root, topk_reply, endgame_threshold)
        finally:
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
    topk_root, topk_reply, endgame_threshold,
) -> Tuple[int, int]:
    empties = count_empty(grid)
    if empties == 0:
        return (0, 0)

    all_moves = legal_moves(grid)

    mw = find_immediate_win(grid, me, all_moves)
    if mw is not None:
        return mw

    opp = other(me)
    ow = find_immediate_win(grid, opp, all_moves)
    if ow is not None and grid[ow[0]][ow[1]] == 0:
        return ow

    d_me = dist_bfs(grid, me)
    d_opp = dist_bfs(grid, opp)
    critical = (d_me <= 2 or d_opp <= 2)

    if empties <= endgame_threshold or critical:
        moves = all_moves
    else:
        moves = candidate_moves(grid, me, topk_root)

    d_before_root = d_me
    moves.sort(key=lambda mv: fast_move_score(grid, mv, me, d_before_root), reverse=True)

    top = moves[:8]
    rest = moves[8:]

    scored = []
    for mv in top:
        if perf_counter() >= deadline:
            raise SearchTimeout
        apply_move(grid, mv, me)
        try:
            scored.append((evaluate(grid, me), mv))
        finally:
            undo_move(grid, mv)

    scored.sort(reverse=True, key=lambda x: x[0])
    moves = [mv for _, mv in scored] + rest

    fallback = moves[0] if moves else all_moves[0]

    best_move = fallback
    best_val = -INF
    alpha, beta = -INF, INF

    for mv in moves:
        if perf_counter() >= deadline:
            raise SearchTimeout

        apply_move(grid, mv, me)
        try:
            val = -minimax(grid, depth - 1, -beta, -alpha, other(me), me, deadline, topk_root, topk_reply, endgame_threshold)
        finally:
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

        deadline = perf_counter() + TIME_BUDGET - 0.03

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
        topk_root, topk_reply = choose_params(n, empties)

        best_move = fallback
        depth = 1

        try:
            while True:
                if perf_counter() >= deadline:
                    break

                iter_start = perf_counter()

                mv = choose_root_move(grid, me, deadline, depth,topk_root, topk_reply, endgame_threshold=12)

                r, c = mv
                if 0 <= r < n and 0 <= c < n and grid[r][c] == 0:
                    best_move = mv

                iter_time = perf_counter() - iter_start
                remaining = deadline - perf_counter()

                depth += 1

                if remaining <= 0:
                    break
                if iter_time * 1.6 > remaining:
                    break

            return best_move

        except SearchTimeout:
            return best_move
        except Exception:
            return best_move