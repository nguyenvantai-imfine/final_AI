import time
from typing import List, Optional, Tuple
from pysat.solvers import Glucose3
from utils import is_valid_solution


class NQueensSATSolver:
    def __init__(self, n: int):
        self.n = n
        self.clauses: List[List[int]] = []

    def _var(self, row: int, col: int) -> int:
        return row * self.n + col + 1

    @staticmethod
    def expected_clause_count(n: int) -> int:
        """Công thức lý thuyết: N + N^2(N-1) + N(N-1)(2N-1)/3"""
        return n + (n * n * (n - 1)) + (n * (n - 1) * (2 * n - 1)) // 3

    def generate_cnf(self) -> float:
        """Sinh toàn bộ mệnh đề CNF và trả về thời gian sinh (giây)."""
        t0 = time.perf_counter()
        self.clauses = []
        n = self.n

        # 1. Ít nhất 1 quân hậu trên mỗi hàng (N mệnh đề)
        for r in range(n):
            self.clauses.append([self._var(r, c) for c in range(n)])

        # 2. Nhiều nhất 1 quân hậu trên mỗi hàng (N^2(N-1)/2 mệnh đề)
        for r in range(n):
            for c1 in range(n):
                for c2 in range(c1 + 1, n):
                    self.clauses.append([-self._var(r, c1), -self._var(r, c2)])

        # 3. Nhiều nhất 1 quân hậu trên mỗi cột (N^2(N-1)/2 mệnh đề)
        for c in range(n):
            for r1 in range(n):
                for r2 in range(r1 + 1, n):
                    self.clauses.append([-self._var(r1, c), -self._var(r2, c)])

        # 4. Nhiều nhất 1 quân hậu trên mỗi đường chéo (N(N-1)(2N-1)/3 mệnh đề)
        for r1 in range(n):
            for c1 in range(n):
                for r2 in range(r1 + 1, n):
                    diff = r2 - r1
                    if c1 + diff < n:
                        self.clauses.append([-self._var(r1, c1), -self._var(r2, c1 + diff)])
                    if c1 - diff >= 0:
                        self.clauses.append([-self._var(r1, c1), -self._var(r2, c1 - diff)])

        return time.perf_counter() - t0

    def decode_model(self, model: List[int]) -> Optional[List[int]]:
        """Giải mã các biến dương thành danh sách queens[col] = row."""
        queens = [-1] * self.n
        for v in model:
            if v > 0:
                row, col = divmod(v - 1, self.n)
                if queens[col] != -1:  # Trùng cột -> nghiệm lỗi
                    return None
                queens[col] = row
        return queens if is_valid_solution(queens) else None

    def solve(self) -> Tuple[Optional[List[int]], int, float, float]:
        """
        Trả về: (queens, num_clauses, cnf_time, solve_time)
        - cnf_time: thời gian sinh CNF
        - solve_time: thời gian nạp mệnh đề vào Glucose3 + giải
        """
        cnf_time = self.generate_cnf()
        num_clauses = len(self.clauses)
        assert num_clauses == self.expected_clause_count(self.n), (
            f"Số mệnh đề không khớp công thức: {num_clauses} != {self.expected_clause_count(self.n)}"
        )

        t0 = time.perf_counter()
        with Glucose3(bootstrap_with=self.clauses) as solver:
            is_sat = solver.solve()
            model = solver.get_model() if is_sat else None
        solve_time = time.perf_counter() - t0

        queens = self.decode_model(model) if model else None
        return queens, num_clauses, cnf_time, solve_time