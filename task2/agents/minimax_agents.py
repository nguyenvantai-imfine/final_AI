import math
import time
from typing import Dict, Optional, Tuple
from engine.constants import Action
from engine.game_state import GameState
from agents.base_agent import BaseAgent, SearchStats
from agents.heuristics import TankEvaluator


class SearchTimeout(Exception):
    """Ngoại lệ ngắt tìm kiếm sạch khi vượt thời gian, tránh trả 0.0 làm nhiễu cây."""
    pass


def _step_back_score(val: float) -> float:
    """Chuẩn hóa điểm thắng/thua theo khoảng cách tới nút lá (tương thích 100% với TT)."""
    if val > 90_000.0:
        return val - 1.0
    if val < -90_000.0:
        return val + 1.0
    return val


class MinimaxAgent(BaseAgent):
    """Cấu hình 1: Pure Minimax Search (tìm tới Terminal, ngắt sạch bằng SearchTimeout)."""

    def __init__(self, player_id: int, time_limit: float = 3.0, name: str = "1. Minimax (Pure)"):
        super().__init__(player_id, name)
        self.time_limit = time_limit

    def select_action(self, state: GameState) -> Action:
        start = time.perf_counter()
        stats = SearchStats()
        actions = state.get_legal_actions(self.player_id, prune_redundant=True)
        best_action = actions[0]
        best_val = -math.inf

        try:
            for action in actions:
                val = _step_back_score(
                    self._minimax(state.apply_action(action), 1, False, start, stats)
                )
                if val > best_val:
                    best_val = val
                    best_action = action
        except SearchTimeout:
            stats.timed_out = True

        stats.execution_time = time.perf_counter() - start
        self.last_stats = stats
        return best_action

    def _minimax(self, state: GameState, depth: int, is_max: bool, start: float, stats: SearchStats) -> float:
        if (stats.nodes_explored & 255) == 0 and (time.perf_counter() - start) > self.time_limit:
            raise SearchTimeout()

        stats.nodes_explored += 1
        if depth > stats.max_depth_reached:
            stats.max_depth_reached = depth

        if state.is_terminal():
            return state.utility(self.player_id)

        actions = state.get_legal_actions(prune_redundant=True)
        if is_max:
            v = -math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._minimax(state.apply_action(action), depth + 1, False, start, stats)
                )
                if child_v > v:
                    v = child_v
            return v
        else:
            v = math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._minimax(state.apply_action(action), depth + 1, True, start, stats)
                )
                if child_v < v:
                    v = child_v
            return v


class AlphaBetaAgent(BaseAgent):
    """Cấu hình 2: Pure Alpha-Beta Search (tìm tới Terminal có cắt tỉa, ngắt sạch bằng SearchTimeout)."""

    def __init__(self, player_id: int, time_limit: float = 3.0, name: str = "2. Alpha-Beta (Pure)"):
        super().__init__(player_id, name)
        self.time_limit = time_limit

    def select_action(self, state: GameState) -> Action:
        start = time.perf_counter()
        stats = SearchStats()
        actions = state.get_legal_actions(self.player_id, prune_redundant=True)
        best_action = actions[0]
        best_val = -math.inf
        alpha, beta = -math.inf, math.inf

        try:
            for action in actions:
                val = _step_back_score(
                    self._alphabeta(state.apply_action(action), 1, alpha, beta, False, start, stats)
                )
                if val > best_val:
                    best_val = val
                    best_action = action
                alpha = max(alpha, best_val)
        except SearchTimeout:
            stats.timed_out = True

        stats.execution_time = time.perf_counter() - start
        self.last_stats = stats
        return best_action

    def _alphabeta(
        self, state: GameState, depth: int, alpha: float, beta: float, is_max: bool, start: float, stats: SearchStats
    ) -> float:
        if (stats.nodes_explored & 255) == 0 and (time.perf_counter() - start) > self.time_limit:
            raise SearchTimeout()

        stats.nodes_explored += 1
        if depth > stats.max_depth_reached:
            stats.max_depth_reached = depth

        if state.is_terminal():
            return state.utility(self.player_id)

        actions = state.get_legal_actions(prune_redundant=True)
        if is_max:
            v = -math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._alphabeta(state.apply_action(action), depth + 1, alpha, beta, False, start, stats)
                )
                if child_v > v:
                    v = child_v
                if v >= beta:
                    stats.pruned_branches += 1
                    return v
                alpha = max(alpha, v)
            return v
        else:
            v = math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._alphabeta(state.apply_action(action), depth + 1, alpha, beta, True, start, stats)
                )
                if child_v < v:
                    v = child_v
                if v <= alpha:
                    stats.pruned_branches += 1
                    return v
                beta = min(beta, v)
            return v


class HeuristicMinimaxAgent(BaseAgent):
    """Cấu hình 3: Heuristic Minimax Search (giới hạn độ sâu d + hàm EVAL, không cắt tỉa)."""

    def __init__(self, player_id: int, max_depth: int = 3, name: Optional[str] = None):
        super().__init__(player_id, name or f"3. Heuristic Minimax (d={max_depth})")
        self.max_depth = max_depth

    def select_action(self, state: GameState) -> Action:
        start = time.perf_counter()
        stats = SearchStats()
        actions = state.get_legal_actions(self.player_id, prune_redundant=True)
        best_action = actions[0]
        best_val = -math.inf

        for action in actions:
            val = _step_back_score(self._h_minimax(state.apply_action(action), 1, False, stats))
            if val > best_val:
                best_val = val
                best_action = action

        stats.execution_time = time.perf_counter() - start
        self.last_stats = stats
        return best_action

    def _h_minimax(self, state: GameState, depth: int, is_max: bool, stats: SearchStats) -> float:
        stats.nodes_explored += 1
        if depth > stats.max_depth_reached:
            stats.max_depth_reached = depth

        if state.is_terminal() or depth >= self.max_depth:
            return TankEvaluator.evaluate(state, self.player_id)

        actions = state.get_legal_actions(prune_redundant=True)
        if is_max:
            v = -math.inf
            for action in actions:
                v = max(v, _step_back_score(self._h_minimax(state.apply_action(action), depth + 1, False, stats)))
            return v
        else:
            v = math.inf
            for action in actions:
                v = min(v, _step_back_score(self._h_minimax(state.apply_action(action), depth + 1, True, stats)))
            return v


class HeuristicAlphaBetaAgent(BaseAgent):
    """Cấu hình 4: Heuristic Minimax + Alpha-Beta Pruning + Move Ordering + Transposition Table."""

    def __init__(
        self,
        player_id: int,
        max_depth: int = 4,
        use_move_ordering: bool = True,
        use_transposition_table: bool = True,
        name: Optional[str] = None,
    ):
        super().__init__(player_id, name or f"4. Heuristic Alpha-Beta (d={max_depth})")
        self.max_depth = max_depth
        self.use_move_ordering = use_move_ordering
        self.use_transposition_table = use_transposition_table
        self._tt: Dict[Tuple, Tuple[int, float, str]] = {}

    def select_action(self, state: GameState) -> Action:
        start = time.perf_counter()
        stats = SearchStats()
        self._tt.clear()

        actions = state.get_legal_actions(self.player_id, prune_redundant=True)
        if self.use_move_ordering:
            actions = TankEvaluator.order_actions(state, actions)

        best_action = actions[0]
        best_val = -math.inf
        alpha, beta = -math.inf, math.inf

        for action in actions:
            val = _step_back_score(
                self._search(state.apply_action(action), self.max_depth - 1, 1, alpha, beta, False, stats)
            )
            if val > best_val:
                best_val = val
                best_action = action
            alpha = max(alpha, best_val)

        stats.execution_time = time.perf_counter() - start
        self.last_stats = stats
        return best_action

    def _search(
        self,
        state: GameState,
        remaining_depth: int,
        ply: int,
        alpha: float,
        beta: float,
        is_max: bool,
        stats: SearchStats,
        deadline: Optional[float] = None,
    ) -> float:
        if deadline is not None and (stats.nodes_explored & 255) == 0 and time.perf_counter() > deadline:
            raise SearchTimeout()

        stats.nodes_explored += 1
        if ply > stats.max_depth_reached:
            stats.max_depth_reached = ply

        if state.is_terminal():
            return state.utility(self.player_id)
        if remaining_depth <= 0:
            return TankEvaluator.evaluate(state, self.player_id)

        alpha_orig, beta_orig = alpha, beta
        key = None
        if self.use_transposition_table:
            key = (state.state_key(), is_max)
            entry = self._tt.get(key)
            if entry is not None:
                cached_depth, cached_val, flag = entry
                if cached_depth >= remaining_depth:
                    stats.tt_hits += 1
                    if flag == "EXACT":
                        return cached_val
                    elif flag == "LOWER":
                        alpha = max(alpha, cached_val)
                    elif flag == "UPPER":
                        beta = min(beta, cached_val)
                    if alpha >= beta:
                        stats.pruned_branches += 1
                        return cached_val

        actions = state.get_legal_actions(prune_redundant=True)
        if self.use_move_ordering:
            actions = TankEvaluator.order_actions(state, actions)

        if is_max:
            v = -math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._search(
                        state.apply_action(action),
                        remaining_depth - 1,
                        ply + 1,
                        alpha,
                        beta,
                        False,
                        stats,
                        deadline,
                    )
                )
                if child_v > v:
                    v = child_v
                if v >= beta:
                    stats.pruned_branches += 1
                    break
                alpha = max(alpha, v)
        else:
            v = math.inf
            for action in actions:
                child_v = _step_back_score(
                    self._search(
                        state.apply_action(action),
                        remaining_depth - 1,
                        ply + 1,
                        alpha,
                        beta,
                        True,
                        stats,
                        deadline,
                    )
                )
                if child_v < v:
                    v = child_v
                if v <= alpha:
                    stats.pruned_branches += 1
                    break
                beta = min(beta, v)

        if self.use_transposition_table and key is not None:
            if v <= alpha_orig:
                flag = "UPPER"
            elif v >= beta_orig:
                flag = "LOWER"
            else:
                flag = "EXACT"
            self._tt[key] = (remaining_depth, v, flag)

        return v


class IterativeDeepeningAgent(HeuristicAlphaBetaAgent):
    """Mở rộng: Iterative Deepening Alpha-Beta theo giới hạn thời gian thực."""

    def __init__(
        self,
        player_id: int,
        time_limit: float = 0.4,
        max_depth: int = 8,
        name: Optional[str] = None,
    ):
        super().__init__(
            player_id,
            max_depth=max_depth,
            use_move_ordering=True,
            use_transposition_table=True,
            name=name or f"5. Iterative Deepening ({time_limit}s)",
        )
        self.time_limit = time_limit

    def select_action(self, state: GameState) -> Action:
        start = time.perf_counter()
        deadline = start + self.time_limit
        stats = SearchStats()
        self._tt.clear()

        actions = list(TankEvaluator.order_actions(state, state.get_legal_actions(self.player_id, prune_redundant=True)))
        best_action = actions[0]

        for depth in range(1, self.max_depth + 1):
            try:
                cur_best_act = actions[0]
                cur_best_val = -math.inf
                alpha, beta = -math.inf, math.inf

                # Đưa nước tốt nhất ở độ sâu trước lên đầu (PV move ordering)
                if best_action in actions:
                    actions.remove(best_action)
                    actions.insert(0, best_action)

                for action in actions:
                    val = _step_back_score(
                        self._search(
                            state.apply_action(action),
                            depth - 1,
                            1,
                            alpha,
                            beta,
                            False,
                            stats,
                            deadline=deadline,
                        )
                    )
                    if val > cur_best_val:
                        cur_best_val = val
                        cur_best_act = action
                    alpha = max(alpha, cur_best_val)

                best_action = cur_best_act
                stats.max_depth_reached = depth
                if cur_best_val > 90_000.0:
                    break  # Đã tìm thấy đường thắng chắc
            except SearchTimeout:
                stats.timed_out = True
                break

        stats.execution_time = time.perf_counter() - start
        self.last_stats = stats
        return best_action