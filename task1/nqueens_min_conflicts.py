import random
import time
from collections import deque
from typing import List, Optional, Tuple
from utils import is_valid_solution


class NQueensMinConflicts:
    DEFAULT_MAX_STEPS = 1000

    def __init__(self, n: int, max_steps: int = DEFAULT_MAX_STEPS):
        self.n = n
        self.max_steps = max_steps
        self.state: List[int] = []
        self.row_cnt: List[int] = []
        self.diag1_cnt: List[int] = []
        self.diag2_cnt: List[int] = []
        self.total_conflicts: int = 0
        self.history: List[Tuple[int, List[int], int, int]] = []

    def _init_counters(self, state: List[int]):
        n = self.n
        self.state = state.copy()
        self.row_cnt = [0] * n
        self.diag1_cnt = [0] * (2 * n - 1)
        self.diag2_cnt = [0] * (2 * n - 1)

        for c, r in enumerate(self.state):
            self.row_cnt[r] += 1
            self.diag1_cnt[r - c + n - 1] += 1
            self.diag2_cnt[r + c] += 1

        self.total_conflicts = (
            sum(k * (k - 1) // 2 for k in self.row_cnt)
            + sum(k * (k - 1) // 2 for k in self.diag1_cnt)
            + sum(k * (k - 1) // 2 for k in self.diag2_cnt)
        )

    def _conflicts_at(self, col: int, row: int) -> int:
        """Đếm số xung đột tại (row, col) trong O(1)."""
        d1 = row - col + self.n - 1
        d2 = row + col
        cnt = self.row_cnt[row] + self.diag1_cnt[d1] + self.diag2_cnt[d2]
        if self.state[col] == row:
            cnt -= 3  # Trừ chính quân hậu đang đứng ở đó
        return cnt

    def _move_queen(self, col: int, new_row: int):
        """Di chuyển quân hậu cột `col` sang `new_row` và cập nhật bộ đếm trong O(1)."""
        old_row = self.state[col]
        if old_row == new_row:
            return

        n = self.n
        old_d1, old_d2 = old_row - col + n - 1, old_row + col
        self.total_conflicts -= (
            (self.row_cnt[old_row] - 1)
            + (self.diag1_cnt[old_d1] - 1)
            + (self.diag2_cnt[old_d2] - 1)
        )
        self.row_cnt[old_row] -= 1
        self.diag1_cnt[old_d1] -= 1
        self.diag2_cnt[old_d2] -= 1

        new_d1, new_d2 = new_row - col + n - 1, new_row + col
        self.total_conflicts += (
            self.row_cnt[new_row] + self.diag1_cnt[new_d1] + self.diag2_cnt[new_d2]
        )
        self.row_cnt[new_row] += 1
        self.diag1_cnt[new_d1] += 1
        self.diag2_cnt[new_d2] += 1
        self.state[col] = new_row

    def solve(
        self,
        mode: str = "standard",
        initial_state: Optional[List[int]] = None,
        seed: Optional[int] = None,
        record_history: bool = False,
    ) -> Tuple[bool, Optional[List[int]], int, float]:
        """
        mode:
          - "standard": chọn ngẫu nhiên 1 cột đang xung đột
          - "max_conflicts": chọn cột có nhiều xung đột nhất
          - "max_conflicts_tabu": Max-Conflicts + tránh chọn lại cột vừa đổi (chống lặp)
        Trả về: (success, solution, steps, elapsed_time)
        """
        rng = random.Random(seed)
        if initial_state is None:
            init = [rng.randint(0, self.n - 1) for _ in range(self.n)]
        else:
            init = initial_state

        t0 = time.perf_counter()
        self._init_counters(init)
        self.history = [(0, self.state.copy(), -1, self.total_conflicts)] if record_history else []
        tabu_cols = deque(maxlen=max(1, min(3, self.n // 4)))

        for step in range(1, self.max_steps + 1):
            if self.total_conflicts == 0:
                elapsed = time.perf_counter() - t0
                assert is_valid_solution(self.state), "Nghiệm Min-Conflicts không hợp lệ!"
                return True, self.state.copy(), step - 1, elapsed

            conflicted_cols = [
                c for c in range(self.n) if self._conflicts_at(c, self.state[c]) > 0
            ]

            # 1. Chọn biến (cột)
            if mode == "standard":
                var_col = rng.choice(conflicted_cols)
            else:
                candidates = conflicted_cols
                if mode == "max_conflicts_tabu":
                    non_tabu = [c for c in conflicted_cols if c not in tabu_cols]
                    if non_tabu:
                        candidates = non_tabu

                max_c = -1
                best_cols = []
                for c in candidates:
                    conf = self._conflicts_at(c, self.state[c])
                    if conf > max_c:
                        max_c = conf
                        best_cols = [c]
                    elif conf == max_c:
                        best_cols.append(c)
                var_col = rng.choice(best_cols)
                if mode == "max_conflicts_tabu":
                    tabu_cols.append(var_col)

            # 2. Chọn giá trị (hàng) tối thiểu hóa xung đột
            min_c = self.n * 3
            best_rows = []
            for r in range(self.n):
                conf = self._conflicts_at(var_col, r)
                if conf < min_c:
                    min_c = conf
                    best_rows = [r]
                elif conf == min_c:
                    best_rows.append(r)

            new_row = rng.choice(best_rows)
            self._move_queen(var_col, new_row)

            if record_history:
                self.history.append((step, self.state.copy(), var_col, self.total_conflicts))

        elapsed = time.perf_counter() - t0
        if self.total_conflicts == 0 and is_valid_solution(self.state):
            return True, self.state.copy(), self.max_steps, elapsed
        return False, None, self.max_steps, elapsed