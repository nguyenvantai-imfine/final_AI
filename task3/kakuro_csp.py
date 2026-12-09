import copy
import time
import statistics
import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Generator, List, Optional, Set, Tuple

Coord = Tuple[int, int]


# =============================================================================
# 1. MODEL LAYER (OOP REPRESENTATION OF KAKURO)
# =============================================================================

class Cell:
    """Lớp cơ sở đại diện cho một ô trên lưới Kakuro."""

    def __init__(self, row: int, col: int):
        self.row = row
        self.col = col

    @property
    def coord(self) -> Coord:
        return (self.row, self.col)


class BlockCell(Cell):
    """Ô xám không chứa gợi ý."""
    pass


class ClueCell(Cell):
    """Ô xám chứa tổng gợi ý cho cột dọc (down_sum) và/hoặc hàng ngang (across_sum)."""

    def __init__(self, row: int, col: int, down_sum: Optional[int], across_sum: Optional[int]):
        super().__init__(row, col)
        self.down_sum = down_sum
        self.across_sum = across_sum


class VariableCell(Cell):
    """Ô trắng đại diện cho một biến X_{r,c} trong mô hình CSP."""

    def __init__(self, row: int, col: int):
        super().__init__(row, col)
        self.across_run: Optional["Run"] = None
        self.down_run: Optional["Run"] = None


class Run:
    """Đại diện cho một ràng buộc đoạn (Sum + Alldiff) theo hàng ngang hoặc cột dọc."""

    def __init__(self, run_id: str, direction: str, target_sum: int,
                 clue_coord: Coord, cells: List[Coord]):
        self.run_id = run_id
        self.direction = direction  # "ACROSS" hoặc "DOWN"
        self.target_sum = target_sum
        self.clue_coord = clue_coord
        self.cells = cells

    def __repr__(self) -> str:
        return f"Run({self.run_id}, {self.direction}, sum={self.target_sum}, cells={self.cells})"


class KakuroBoard:
    """Quản lý cấu trúc bảng Kakuro, biến, miền ban đầu và các ràng buộc."""

    # Bảng ví dụ 5x5 (Requirement 1)
    # None = BlockCell | (down, across) = ClueCell | 0 = VariableCell
    EXAMPLE_5X5 = [
        [None,       None,       (21, None), (14, None), None],
        [None,       (14, 12),   0,          0,          (11, None)],
        [(None, 21), 0,          0,          0,          0],
        [(None, 11), 0,          0,          0,          0],
        [None,       (None, 16), 0,          0,          None],
    ]

    # Bảng phức tạp 9x9 (Requirement 2)
    COMPLEX_9X9 = [
        [None,       None,       (44, None), (16, None), (9, None),  None,       (15, None), (44, None), None],
        [None,       (None, 22), 0,          0,          0,          (11, 3),    0,          0,          (14, None)],
        [None,       (17, 28),   0,          0,          0,          0,          0,          0,          0],
        [(None, 14), 0,          0,          None,       (12, 20),   0,          0,          0,          0],
        [(None, 17), 0,          0,          (29, 22),   0,          0,          0,          0,          (7, None)],
        [None,       (12, 28),   0,          0,          0,          0,          (None, 12), 0,          0],
        [(None, 14), 0,          0,          0,          0,          (7, None),  (12, 6),    0,          0],
        [(None, 39), 0,          0,          0,          0,          0,          0,          0,          None],
        [None,       (None, 16), 0,          0,          (None, 8),  0,          0,          0,          None],
    ]

    def __init__(self, name: str, raw_grid: List[List[object]]):
        self.name = name
        self.rows = len(raw_grid)
        self.cols = len(raw_grid[0])
        self.grid: List[List[Cell]] = []
        self.variables: List[Coord] = []
        self.var_cells: Dict[Coord, VariableCell] = {}
        self.runs: List[Run] = []
        self.cell_to_runs: Dict[Coord, List[Run]] = {}
        self.peers: Dict[Coord, Set[Coord]] = {}

        self._parse_grid(raw_grid)

    @classmethod
    def create_example_5x5(cls) -> "KakuroBoard":
        return cls("Example 5x5", cls.EXAMPLE_5X5)

    @classmethod
    def create_complex_9x9(cls) -> "KakuroBoard":
        return cls("Complex Test Case 9x9", cls.COMPLEX_9X9)

    def _parse_grid(self, raw_grid: List[List[object]]) -> None:
        for r in range(self.rows):
            row_cells: List[Cell] = []
            for c in range(self.cols):
                val = raw_grid[r][c]
                if val is None:
                    row_cells.append(BlockCell(r, c))
                elif val == 0:
                    vc = VariableCell(r, c)
                    row_cells.append(vc)
                    self.variables.append((r, c))
                    self.var_cells[(r, c)] = vc
                    self.cell_to_runs[(r, c)] = []
                    self.peers[(r, c)] = set()
                elif isinstance(val, tuple):
                    down_s, across_s = val
                    row_cells.append(ClueCell(r, c, down_s, across_s))
            self.grid.append(row_cells)

        # Trích xuất các đoạn ngang (ACROSS) và dọc (DOWN)
        run_counter = 1
        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.grid[r][c]
                if isinstance(cell, ClueCell):
                    if cell.across_sum is not None:
                        coords = []
                        nc = c + 1
                        while nc < self.cols and isinstance(self.grid[r][nc], VariableCell):
                            coords.append((r, nc))
                            nc += 1
                        run = Run(f"H{run_counter}", "ACROSS", cell.across_sum, (r, c), coords)
                        run_counter += 1
                        self.runs.append(run)
                        for coord in coords:
                            self.var_cells[coord].across_run = run
                            self.cell_to_runs[coord].append(run)

                    if cell.down_sum is not None:
                        coords = []
                        nr = r + 1
                        while nr < self.rows and isinstance(self.grid[nr][c], VariableCell):
                            coords.append((nr, c))
                            nr += 1
                        run = Run(f"V{run_counter}", "DOWN", cell.down_sum, (r, c), coords)
                        run_counter += 1
                        self.runs.append(run)
                        for coord in coords:
                            self.var_cells[coord].down_run = run
                            self.cell_to_runs[coord].append(run)

        # Xây dựng tập láng giềng (đồ thị ràng buộc nhị phân Alldiff)
        for run in self.runs:
            for c1 in run.cells:
                for c2 in run.cells:
                    if c1 != c2:
                        self.peers[c1].add(c2)

    def initial_domains(self) -> Dict[Coord, Set[int]]:
        return {v: set(range(1, 10)) for v in self.variables}

    def verify_solution(self, assignment: Dict[Coord, int]) -> Tuple[bool, str]:
        """Kiểm tra độc lập xem phép gán có là nghiệm hợp lệ hay không."""
        if len(assignment) != len(self.variables):
            return False, f"Chưa gán đủ biến ({len(assignment)}/{len(self.variables)})."

        for v in self.variables:
            val = assignment.get(v)
            if not isinstance(val, int) or not (1 <= val <= 9):
                return False, f"Biến {v} có giá trị ngoài miền 1..9: {val}."

        for run in self.runs:
            vals = [assignment[c] for c in run.cells]
            if len(set(vals)) != len(vals):
                return False, f"Vi phạm Alldiff tại {run.run_id}: {vals}."
            if sum(vals) != run.target_sum:
                return False, f"Vi phạm tổng tại {run.run_id}: {sum(vals)} != {run.target_sum}."

        return True, "Nghiệm hoàn toàn hợp lệ (đủ biến, thỏa mọi ràng buộc Tổng & Alldiff)."


# =============================================================================
# 2. SOLVER LAYER (AC-3 + GAC + BACKTRACKING + MRV/DH/LCV)
# =============================================================================

@dataclass
class SolverEvent:
    """Đóng gói một bước thực thi của thuật toán để trực quan hóa trên UI."""
    event_type: str  # INIT, PRUNE_AC3, PRUNE_GAC, SELECT_VAR, TRY_VALUE, CONFLICT, BACKTRACK, SOLVED, FAILED
    message: str
    domains: Dict[Coord, Set[int]]
    assignment: Dict[Coord, int]
    focus_cell: Optional[Coord] = None
    focus_run: Optional[Run] = None
    pruned_values: List[int] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)


@dataclass
class SolverMetrics:
    solved: bool
    valid: bool
    elapsed_ms: float
    nodes_expanded: int
    backtracks: int
    ac3_prunes: int
    gac_prunes: int
    solution: Optional[Dict[Coord, int]]


class KakuroCSPSolver:
    """Bộ giải CSP cho Kakuro kết hợp AC-3/GAC, Backtracking và các Heuristic (Lecture 08)."""

    def __init__(
        self,
        board: KakuroBoard,
        use_propagation: bool = True,
        use_mrv_dh: bool = True,
        use_lcv: bool = True,
    ):
        self.board = board
        self.use_propagation = use_propagation
        self.use_mrv_dh = use_mrv_dh
        self.use_lcv = use_lcv
        self._reset_counters()

    def _reset_counters(self) -> None:
        self.nodes_expanded = 0
        self.backtracks = 0
        self.ac3_prunes = 0
        self.gac_prunes = 0

    def _snapshot_stats(self) -> Dict[str, int]:
        return {
            "nodes": self.nodes_expanded,
            "backtracks": self.backtracks,
            "ac3_prunes": self.ac3_prunes,
            "gac_prunes": self.gac_prunes,
        }

    def _clone_domains(self, domains: Dict[Coord, Set[int]]) -> Dict[Coord, Set[int]]:
        return {k: set(v) for k, v in domains.items()}

    # --- Constraint Propagation: GAC (Sum + Alldiff via Bitmask DP) ---
    @staticmethod
    def _compute_gac_support(run: Run, domains: Dict[Coord, Set[int]]) -> List[Set[int]]:
        """
        Tìm tập giá trị có hỗ trợ (supported values) cho từng biến trong đoạn run.
        Trạng thái DP: (idx, used_mask) với tối đa 2^9 = 512 trạng thái.
        """
        cells = run.cells
        k = len(cells)
        target = run.target_sum
        dom_lists = [sorted(domains[c]) for c in cells]
        supported: List[Set[int]] = [set() for _ in range(k)]
        memo: Dict[Tuple[int, int], bool] = {}

        def dfs(idx: int, used_mask: int, cur_sum: int) -> bool:
            if idx == k:
                return cur_sum == target
            state = (idx, used_mask)
            if state in memo:
                return memo[state]

            rem = k - idx
            min_possible = rem * (rem + 1) // 2
            max_possible = rem * (19 - rem) // 2
            if cur_sum + min_possible > target or cur_sum + max_possible < target:
                memo[state] = False
                return False

            ok = False
            for d in dom_lists[idx]:
                bit = 1 << (d - 1)
                if used_mask & bit:
                    continue
                if cur_sum + d > target:
                    break
                if dfs(idx + 1, used_mask | bit, cur_sum + d):
                    supported[idx].add(d)
                    ok = True
            memo[state] = ok
            return ok

        dfs(0, 0, 0)
        return supported

    # --- Constraint Propagation: AC-3 (Binary !=) + GAC (Run Queue) ---
    def _propagate(
        self,
        domains: Dict[Coord, Set[int]],
        assignment: Dict[Coord, int],
        initial_runs: Optional[List[Run]] = None,
        emit_events: bool = False,
    ) -> Generator[SolverEvent, None, bool]:
        """Lan truyền ràng buộc AC-3 + GAC theo cơ chế hàng đợi cung/đoạn."""
        run_queue = deque(initial_runs if initial_runs is not None else self.board.runs)
        in_queue = set(r.run_id for r in run_queue)

        # Hàng đợi cung nhị phân cho AC-3 khi có biến đã thu hẹp về 1 giá trị
        singleton_queue = deque(v for v, dom in domains.items() if len(dom) == 1)

        while singleton_queue or run_queue:
            # 1. Binary AC-3: nếu D(Xi) = {v} thì xóa v khỏi mọi láng giềng Xj
            while singleton_queue:
                xi = singleton_queue.popleft()
                if len(domains[xi]) != 1:
                    continue
                val = next(iter(domains[xi]))
                for xj in self.board.peers[xi]:
                    if val in domains[xj]:
                        domains[xj].remove(val)
                        self.ac3_prunes += 1
                        if emit_events:
                            yield SolverEvent(
                                event_type="PRUNE_AC3",
                                message=f"[AC-3] Vì X{xi}={val}, loại {val} khỏi miền X{xj} -> {sorted(domains[xj])}",
                                domains=self._clone_domains(domains),
                                assignment=dict(assignment),
                                focus_cell=xj,
                                pruned_values=[val],
                                stats=self._snapshot_stats(),
                            )
                        if not domains[xj]:
                            if emit_events:
                                yield SolverEvent(
                                    event_type="CONFLICT",
                                    message=f"[AC-3] Miền của X{xj} rỗng! Phát hiện xung đột.",
                                    domains=self._clone_domains(domains),
                                    assignment=dict(assignment),
                                    focus_cell=xj,
                                    stats=self._snapshot_stats(),
                                )
                            return False
                        if len(domains[xj]) == 1:
                            singleton_queue.append(xj)
                        for r in self.board.cell_to_runs[xj]:
                            if r.run_id not in in_queue:
                                run_queue.append(r)
                                in_queue.add(r.run_id)

            # 2. Generalized Arc Consistency (GAC) cho ràng buộc tổng + Alldiff
            if run_queue:
                run = run_queue.popleft()
                in_queue.discard(run.run_id)
                supported = self._compute_gac_support(run, domains)

                for idx, cell_coord in enumerate(run.cells):
                    old_dom = domains[cell_coord]
                    new_dom = old_dom & supported[idx]
                    if len(new_dom) < len(old_dom):
                        removed = sorted(old_dom - new_dom)
                        domains[cell_coord] = new_dom
                        self.gac_prunes += len(removed)
                        if emit_events:
                            yield SolverEvent(
                                event_type="PRUNE_GAC",
                                message=(
                                    f"[GAC {run.run_id}={run.target_sum}] Tỉa {removed} khỏi X{cell_coord} "
                                    f"-> còn {sorted(new_dom)}"
                                ),
                                domains=self._clone_domains(domains),
                                assignment=dict(assignment),
                                focus_cell=cell_coord,
                                focus_run=run,
                                pruned_values=removed,
                                stats=self._snapshot_stats(),
                            )
                        if not new_dom:
                            if emit_events:
                                yield SolverEvent(
                                    event_type="CONFLICT",
                                    message=f"[GAC {run.run_id}] Miền của X{cell_coord} rỗng! Cần quay lui.",
                                    domains=self._clone_domains(domains),
                                    assignment=dict(assignment),
                                    focus_cell=cell_coord,
                                    focus_run=run,
                                    stats=self._snapshot_stats(),
                                )
                            return False

                        if len(new_dom) == 1:
                            singleton_queue.append(cell_coord)
                        for other_run in self.board.cell_to_runs[cell_coord]:
                            if other_run.run_id != run.run_id and other_run.run_id not in in_queue:
                                run_queue.append(other_run)
                                in_queue.add(other_run.run_id)

        return True

    # --- Variable Ordering: MRV + Degree Heuristic ---
    def _select_unassigned_variable(
        self, domains: Dict[Coord, Set[int]], assignment: Dict[Coord, int]
    ) -> Coord:
        unassigned = [v for v in self.board.variables if v not in assignment]
        if not self.use_mrv_dh:
            return unassigned[0]

        def score(v: Coord) -> Tuple[int, int, Coord]:
            mrv = len(domains[v])
            # Degree Heuristic: số biến chưa gán liên quan đến v
            degree = sum(1 for peer in self.board.peers[v] if peer not in assignment)
            return (mrv, -degree, v)

        return min(unassigned, key=score)

    # --- Value Ordering: LCV (Least Constraining Value) ---
    def _order_domain_values(
        self, var: Coord, domains: Dict[Coord, Set[int]], assignment: Dict[Coord, int]
    ) -> List[int]:
        candidates = sorted(domains[var])
        if not self.use_lcv or len(candidates) <= 1:
            return candidates

        def constraining_cost(val: int) -> int:
            cost = 0
            # Chi phí trực tiếp từ ràng buộc Alldiff
            for peer in self.board.peers[var]:
                if peer not in assignment and val in domains[peer]:
                    cost += 1
            # Chi phí nhìn trước 1 bước trên 2 đoạn chứa biến var (nếu dùng propagation)
            if self.use_propagation:
                temp_doms = {var: {val}}
                for run in self.board.cell_to_runs[var]:
                    for c in run.cells:
                        if c != var:
                            temp_doms[c] = domains[c] - {val}
                    supported = self._compute_gac_support(run, temp_doms)
                    for idx, c in enumerate(run.cells):
                        if c != var and c not in assignment:
                            if not supported[idx]:
                                return 9999  # Gây cụt ngay -> đẩy xuống cuối
                            cost += len(domains[c] - supported[idx])
            return cost

        return sorted(candidates, key=constraining_cost)

    # --- Consistency Check (dùng khi tắt propagation để so sánh benchmark) ---
    def _is_consistent_basic(
        self, var: Coord, val: int, assignment: Dict[Coord, int]
    ) -> bool:
        for run in self.board.cell_to_runs[var]:
            used = {val}
            cur_sum = val
            unassigned_count = 0
            for c in run.cells:
                if c == var:
                    continue
                if c in assignment:
                    if assignment[c] in used:
                        return False
                    used.add(assignment[c])
                    cur_sum += assignment[c]
                else:
                    unassigned_count += 1
            if unassigned_count == 0:
                if cur_sum != run.target_sum:
                    return False
            else:
                min_rem = unassigned_count * (unassigned_count + 1) // 2
                max_rem = unassigned_count * (19 - unassigned_count) // 2
                if cur_sum + min_rem > run.target_sum or cur_sum + max_rem < run.target_sum:
                    return False
        return True

    # --- Recursive Backtracking Search (Generator for UI Visualization) ---
    def _backtrack(
        self,
        domains: Dict[Coord, Set[int]],
        assignment: Dict[Coord, int],
        emit_events: bool,
    ) -> Generator[SolverEvent, None, Optional[Dict[Coord, int]]]:
        if len(assignment) == len(self.board.variables):
            return assignment

        var = self._select_unassigned_variable(domains, assignment)
        self.nodes_expanded += 1
        degree = sum(1 for p in self.board.peers[var] if p not in assignment)

        if emit_events:
            yield SolverEvent(
                event_type="SELECT_VAR",
                message=f"[MRV+DH] Chọn X{var} (|D|={len(domains[var])}, deg={degree}), D={sorted(domains[var])}",
                domains=self._clone_domains(domains),
                assignment=dict(assignment),
                focus_cell=var,
                stats=self._snapshot_stats(),
            )

        ordered_values = self._order_domain_values(var, domains, assignment)
        for val in ordered_values:
            if not self.use_propagation and not self._is_consistent_basic(var, val, assignment):
                continue

            new_assignment = dict(assignment)
            new_assignment[var] = val
            new_domains = self._clone_domains(domains)
            new_domains[var] = {val}

            if emit_events:
                yield SolverEvent(
                    event_type="TRY_VALUE",
                    message=f"[LCV] Thử gán X{var} = {val} (thứ tự LCV: {ordered_values})",
                    domains=self._clone_domains(new_domains),
                    assignment=dict(new_assignment),
                    focus_cell=var,
                    stats=self._snapshot_stats(),
                )

            consistent = True
            if self.use_propagation:
                consistent = yield from self._propagate(
                    new_domains,
                    new_assignment,
                    initial_runs=list(self.board.cell_to_runs[var]),
                    emit_events=emit_events,
                )

            if consistent:
                result = yield from self._backtrack(new_domains, new_assignment, emit_events)
                if result is not None:
                    return result

            # Quay lui (Backtrack)
            self.backtracks += 1
            if emit_events:
                yield SolverEvent(
                    event_type="BACKTRACK",
                    message=f"[BACKTRACK] X{var} = {val} thất bại -> hoàn tác & khôi phục miền.",
                    domains=self._clone_domains(domains),
                    assignment=dict(assignment),
                    focus_cell=var,
                    stats=self._snapshot_stats(),
                )

        return None

    def solve_steps(self) -> Generator[SolverEvent, None, Optional[Dict[Coord, int]]]:
        """Chạy từng bước và phát SolverEvent để giao diện vẽ trực tiếp."""
        self._reset_counters()
        domains = self.board.initial_domains()
        assignment: Dict[Coord, int] = {}

        yield SolverEvent(
            event_type="INIT",
            message=f"Khởi tạo CSP cho '{self.board.name}': {len(self.board.variables)} biến, {len(self.board.runs)} đoạn ràng buộc.",
            domains=self._clone_domains(domains),
            assignment={},
            stats=self._snapshot_stats(),
        )

        # Tiền xử lý bằng Constraint Propagation trước khi tìm kiếm
        if self.use_propagation:
            ok = yield from self._propagate(domains, assignment, emit_events=True)
            if not ok:
                yield SolverEvent(
                    event_type="FAILED",
                    message="Bài toán vô nghiệm ngay sau bước tiền xử lý lan truyền ràng buộc.",
                    domains=self._clone_domains(domains),
                    assignment={},
                    stats=self._snapshot_stats(),
                )
                return None

        result = yield from self._backtrack(domains, assignment, emit_events=True)
        if result is not None:
            valid, detail = self.board.verify_solution(result)
            final_domains = {k: {v} for k, v in result.items()}
            yield SolverEvent(
                event_type="SOLVED",
                message=f"HOÀN TẤT! {detail}",
                domains=final_domains,
                assignment=dict(result),
                stats=self._snapshot_stats(),
            )
            return result

        yield SolverEvent(
            event_type="FAILED",
            message="Không tìm thấy nghiệm hợp lệ.",
            domains=self._clone_domains(domains),
            assignment={},
            stats=self._snapshot_stats(),
        )
        return None

    def solve(self) -> SolverMetrics:
        """Giải nhanh (không tạo snapshot UI) để đo hiệu năng & benchmark."""
        self._reset_counters()
        t0 = time.perf_counter()
        domains = self.board.initial_domains()
        assignment: Dict[Coord, int] = {}

        ok = True
        if self.use_propagation:
            gen = self._propagate(domains, assignment, emit_events=False)
            try:
                while True:
                    next(gen)
            except StopIteration as stop:
                ok = stop.value

        solution = None
        if ok:
            gen_bt = self._backtrack(domains, assignment, emit_events=False)
            try:
                while True:
                    next(gen_bt)
            except StopIteration as stop:
                solution = stop.value

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        valid = False
        if solution is not None:
            valid, _ = self.board.verify_solution(solution)

        return SolverMetrics(
            solved=solution is not None,
            valid=valid,
            elapsed_ms=elapsed_ms,
            nodes_expanded=self.nodes_expanded,
            backtracks=self.backtracks,
            ac3_prunes=self.ac3_prunes,
            gac_prunes=self.gac_prunes,
            solution=solution,
        )


# =============================================================================
# 3. EVALUATION / BENCHMARK LAYER (REQUIREMENT 2)
# =============================================================================

class BenchmarkRunner:
    """Đánh giá tính đúng đắn, độ ổn định và hiệu năng của bộ giải."""

    @staticmethod
    def run_suite(repeats: int = 10) -> str:
        boards = [KakuroBoard.create_example_5x5(), KakuroBoard.create_complex_9x9()]
        configs = [
            ("Full (AC-3/GAC + MRV/DH + LCV)", True, True, True),
            ("AC-3/GAC + MRV/DH (no LCV)", True, True, False),
            ("AC-3/GAC only (no MRV/LCV)", True, False, False),
        ]

        lines = [f"=== BÁO CÁO ĐÁNH GIÁ BỘ GIẢI (Lặp {repeats} lần mỗi cấu hình) ===\n"]
        for board in boards:
            lines.append(f"--- Bảng: {board.name} ({len(board.variables)} biến, {len(board.runs)} đoạn) ---")
            for label, prop, mrv, lcv in configs:
                times = []
                last_m: Optional[SolverMetrics] = None
                all_valid = True
                for _ in range(repeats):
                    solver = KakuroCSPSolver(board, use_propagation=prop, use_mrv_dh=mrv, use_lcv=lcv)
                    m = solver.solve()
                    times.append(m.elapsed_ms)
                    all_valid = all_valid and m.solved and m.valid
                    last_m = m
                avg_t = statistics.mean(times)
                std_t = statistics.stdev(times) if len(times) > 1 else 0.0
                lines.append(
                    f"  • {label}:\n"
                    f"      Hợp lệ: {'PASS' if all_valid else 'FAIL'} | "
                    f"Thời gian TB: {avg_t:.2f} ± {std_t:.2f} ms | "
                    f"Nút mở rộng: {last_m.nodes_expanded} | Backtrack: {last_m.backtracks} | "
                    f"Tỉa AC-3: {last_m.ac3_prunes} | Tỉa GAC: {last_m.gac_prunes}"
                )
            lines.append("")
        return "\n".join(lines)


# =============================================================================
# 4. PRESENTATION LAYER (TKINTER UI — REQUIREMENT 3)
# =============================================================================

class KakuroVisualizerApp:
    """Giao diện đồ họa trực quan hóa miền giá trị, lan truyền ràng buộc và Backtracking."""

    COLORS = {
        "bg": "#F4F6F9",
        "block": "#64748B",
        "clue_bg": "#CBD5E1",
        "clue_line": "#334155",
        "clue_text": "#0F172A",
        "cell_bg": "#FFFFFF",
        "cell_border": "#475569",
        "assigned_bg": "#DCFCE7",
        "assigned_text": "#166534",
        "select_bg": "#DBEAFE",
        "prune_ac3_bg": "#FEF08A",
        "prune_gac_bg": "#FED7AA",
        "conflict_bg": "#FECACA",
        "backtrack_bg": "#E9D5FF",
        "run_highlight": "#EA580C",
        "domain_text": "#334155",
        "pruned_text": "#DC2626",
    }

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Kakuro CSP Solver — AC-3 / GAC + Backtracking (MRV, DH, LCV)")
        self.root.configure(bg=self.COLORS["bg"])

        self.boards = {
            "Example 5x5": KakuroBoard.create_example_5x5(),
            "Complex 9x9": KakuroBoard.create_complex_9x9(),
        }
        self.current_board: KakuroBoard = self.boards["Complex 9x9"]
        self.solver_gen: Optional[Generator[SolverEvent, None, Optional[Dict[Coord, int]]]] = None
        self.current_event: Optional[SolverEvent] = None
        self.is_running = False
        self.after_id: Optional[str] = None
        self.step_count = 0

        self._build_ui()
        self._load_board("Complex 9x9")

    def _build_ui(self) -> None:
        # Thanh điều khiển trên cùng
        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Chọn bảng:").pack(side=tk.LEFT, padx=(0, 5))
        self.board_var = tk.StringVar(value="Complex 9x9")
        board_combo = ttk.Combobox(
            top_frame,
            textvariable=self.board_var,
            values=list(self.boards.keys()),
            state="readonly",
            width=15,
        )
        board_combo.pack(side=tk.LEFT, padx=5)
        board_combo.bind("<<ComboboxSelected>>", lambda e: self._load_board(self.board_var.get()))

        self.btn_play = ttk.Button(top_frame, text="▶ Chạy tự động", command=self.toggle_play)
        self.btn_play.pack(side=tk.LEFT, padx=4)

        ttk.Button(top_frame, text="⏭ Từng bước", command=self.step_once).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="⚡ Giải ngay", command=self.solve_instantly).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="↺ Đặt lại", command=self.reset_solver).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="📊 Benchmark", command=self.show_benchmark).pack(side=tk.LEFT, padx=10)

        ttk.Label(top_frame, text="Tốc độ (ms):").pack(side=tk.LEFT, padx=(10, 2))
        self.speed_var = tk.IntVar(value=80)
        ttk.Scale(top_frame, from_=5, to=500, variable=self.speed_var, orient=tk.HORIZONTAL, length=120).pack(
            side=tk.LEFT, padx=4
        )

        # Khu vực chính: Trái (Canvas bảng Kakuro) | Phải (Thống kê + Chú thích + Log)
        main_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas_size = 585
        self.canvas = tk.Canvas(
            main_frame,
            width=self.canvas_size,
            height=self.canvas_size,
            bg="#FFFFFF",
            highlightthickness=1,
            highlightbackground="#94A3B8",
        )
        self.canvas.pack(side=tk.LEFT, padx=(0, 12), pady=5)

        right_frame = ttk.Frame(main_frame, width=360)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Khung thống kê
        stats_box = ttk.LabelFrame(right_frame, text="Thống kê tìm kiếm (Live Metrics)", padding=8)
        stats_box.pack(fill=tk.X, pady=(5, 8))
        self.stats_label = ttk.Label(stats_box, text="Sẵn sàng.", justify=tk.LEFT, font=("Menlo", 11))
        self.stats_label.pack(anchor=tk.W)

        # Khung chú thích màu sắc
        legend_box = ttk.LabelFrame(right_frame, text="Chú thích màu trực quan hóa", padding=8)
        legend_box.pack(fill=tk.X, pady=(0, 8))
        legends = [
            (self.COLORS["prune_ac3_bg"], "Tỉa miền bằng AC-3 (Binary Alldiff)"),
            (self.COLORS["prune_gac_bg"], "Tỉa miền bằng GAC (Ràng buộc Tổng + Alldiff)"),
            (self.COLORS["select_bg"], "Chọn biến bằng MRV + Degree Heuristic"),
            (self.COLORS["assigned_bg"], "Đã gán giá trị (LCV / Nghiệm)"),
            (self.COLORS["conflict_bg"], "Phát hiện xung đột (Domain Wipeout)"),
            (self.COLORS["backtrack_bg"], "Quay lui (Backtracking & Khôi phục miền)"),
        ]
        for color, desc in legends:
            row = ttk.Frame(legend_box)
            row.pack(fill=tk.X, pady=1)
            swatch = tk.Canvas(row, width=16, height=16, bg=color, highlightthickness=1, highlightbackground="#64748B")
            swatch.pack(side=tk.LEFT, padx=(0, 6))
            ttk.Label(row, text=desc).pack(side=tk.LEFT)

        # Khung Log từng bước
        log_box = ttk.LabelFrame(right_frame, text="Nhật ký quá trình giải (Execution Log)", padding=6)
        log_box.pack(fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(log_box, width=44, height=18, font=("Menlo", 10), wrap=tk.WORD, state=tk.DISABLED)
        scrollbar = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _load_board(self, board_key: str) -> None:
        self.stop_play()
        self.current_board = self.boards[board_key]
        self.reset_solver()

    def reset_solver(self) -> None:
        self.stop_play()
        self.step_count = 0
        solver = KakuroCSPSolver(self.current_board, use_propagation=True, use_mrv_dh=True, use_lcv=True)
        self.solver_gen = solver.solve_steps()
        self._clear_log()
        self.step_once()  # Hiển thị bước INIT

    def stop_play(self) -> None:
        self.is_running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "btn_play"):
            self.btn_play.configure(text="▶ Chạy tự động")

    def toggle_play(self) -> None:
        if self.is_running:
            self.stop_play()
        else:
            self.is_running = True
            self.btn_play.configure(text="⏸ Tạm dừng")
            self._auto_loop()

    def _auto_loop(self) -> None:
        if not self.is_running:
            return
        has_more = self.step_once()
        if has_more and self.is_running:
            delay = max(5, int(self.speed_var.get()))
            self.after_id = self.root.after(delay, self._auto_loop)
        else:
            self.stop_play()

    def step_once(self) -> bool:
        if self.solver_gen is None:
            return False
        try:
            event = next(self.solver_gen)
            self.step_count += 1
            self.current_event = event
            self._render_board(event)
            self._append_log(f"#{self.step_count:03d} {event.message}")
            self._update_stats(event)
            if event.event_type in ("SOLVED", "FAILED"):
                self.solver_gen = None
                return False
            return True
        except StopIteration:
            self.solver_gen = None
            return False

    def solve_instantly(self) -> None:
        self.stop_play()
        solver = KakuroCSPSolver(self.current_board, use_propagation=True, use_mrv_dh=True, use_lcv=True)
        metrics = solver.solve()
        if metrics.solution:
            final_domains = {k: {v} for k, v in metrics.solution.items()}
            event = SolverEvent(
                event_type="SOLVED",
                message=(
                    f"Giải tức thời hoàn tất trong {metrics.elapsed_ms:.2f} ms! "
                    f"Hợp lệ: {'YES' if metrics.valid else 'NO'}."
                ),
                domains=final_domains,
                assignment=metrics.solution,
                stats={
                    "nodes": metrics.nodes_expanded,
                    "backtracks": metrics.backtracks,
                    "ac3_prunes": metrics.ac3_prunes,
                    "gac_prunes": metrics.gac_prunes,
                },
            )
            self.current_event = event
            self.solver_gen = None
            self._render_board(event)
            self._update_stats(event)
            self._append_log(event.message)
        else:
            messagebox.showerror("Thất bại", "Không tìm thấy nghiệm cho bảng hiện tại.")

    def show_benchmark(self) -> None:
        self.stop_play()
        report = BenchmarkRunner.run_suite(repeats=10)
        win = tk.Toplevel(self.root)
        win.title("Kết quả đánh giá bộ giải (Requirement 2)")
        txt = tk.Text(win, width=92, height=22, font=("Menlo", 11), padx=10, pady=10)
        txt.insert("1.0", report)
        txt.configure(state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True)

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _append_log(self, line: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _update_stats(self, event: SolverEvent) -> None:
        s = event.stats
        total_dom = sum(len(d) for d in event.domains.values())
        init_dom = len(self.current_board.variables) * 9
        text = (
            f"Bước trực quan : {self.step_count}\n"
            f"Đã gán         : {len(event.assignment)} / {len(self.current_board.variables)} biến\n"
            f"Tổng miền còn  : {total_dom} / {init_dom} giá trị\n"
            f"Nút mở rộng    : {s.get('nodes', 0)}   | Backtrack : {s.get('backtracks', 0)}\n"
            f"Tỉa AC-3       : {s.get('ac3_prunes', 0)}   | Tỉa GAC   : {s.get('gac_prunes', 0)}"
        )
        self.stats_label.configure(text=text)

    def _render_board(self, event: SolverEvent) -> None:
        self.canvas.delete("all")
        b = self.current_board
        margin = 12
        cell_px = (self.canvas_size - 2 * margin) / max(b.rows, b.cols)

        # Vẽ từng ô trên lưới
        for r in range(b.rows):
            for c in range(b.cols):
                x0 = margin + c * cell_px
                y0 = margin + r * cell_px
                x1 = x0 + cell_px
                y1 = y0 + cell_px
                cell = b.grid[r][c]

                if isinstance(cell, BlockCell):
                    self.canvas.create_rectangle(x0, y0, x1, y1, fill=self.COLORS["block"], outline=self.COLORS["cell_border"])
                    self.canvas.create_line(x0, y0, x1, y1, fill="#94A3B8")

                elif isinstance(cell, ClueCell):
                    self.canvas.create_rectangle(x0, y0, x1, y1, fill=self.COLORS["clue_bg"], outline=self.COLORS["cell_border"])
                    self.canvas.create_line(x0, y0, x1, y1, fill=self.COLORS["clue_line"], width=1.5)
                    clue_font = ("Helvetica", max(9, int(cell_px * 0.21)), "bold")
                    if cell.down_sum is not None:
                        self.canvas.create_text(
                            x0 + cell_px * 0.28, y0 + cell_px * 0.72,
                            text=str(cell.down_sum), fill=self.COLORS["clue_text"], font=clue_font
                        )
                    if cell.across_sum is not None:
                        self.canvas.create_text(
                            x0 + cell_px * 0.72, y0 + cell_px * 0.28,
                            text=str(cell.across_sum), fill=self.COLORS["clue_text"], font=clue_font
                        )

                elif isinstance(cell, VariableCell):
                    coord = (r, c)
                    bg = self.COLORS["cell_bg"]
                    if coord in event.assignment:
                        bg = self.COLORS["assigned_bg"]
                    if event.focus_cell == coord:
                        bg_map = {
                            "PRUNE_AC3": self.COLORS["prune_ac3_bg"],
                            "PRUNE_GAC": self.COLORS["prune_gac_bg"],
                            "SELECT_VAR": self.COLORS["select_bg"],
                            "CONFLICT": self.COLORS["conflict_bg"],
                            "BACKTRACK": self.COLORS["backtrack_bg"],
                        }
                        bg = bg_map.get(event.event_type, bg)

                    self.canvas.create_rectangle(x0, y0, x1, y1, fill=bg, outline=self.COLORS["cell_border"])

                    if coord in event.assignment:
                        val_font = ("Helvetica", max(14, int(cell_px * 0.42)), "bold")
                        self.canvas.create_text(
                            (x0 + x1) / 2, (y0 + y1) / 2,
                            text=str(event.assignment[coord]),
                            fill=self.COLORS["assigned_text"],
                            font=val_font,
                        )
                    else:
                        # Hiển thị miền giá trị hiện tại dạng lưới 3x3 các ứng viên 1..9
                        dom = event.domains.get(coord, set())
                        pruned = set(event.pruned_values) if event.focus_cell == coord else set()
                        sub_font = ("Helvetica", max(7, int(cell_px * 0.16)))
                        for d in range(1, 10):
                            dr = (d - 1) // 3
                            dc = (d - 1) % 3
                            px = x0 + (dc + 0.5) * (cell_px / 3)
                            py = y0 + (dr + 0.5) * (cell_px / 3)
                            if d in dom:
                                self.canvas.create_text(px, py, text=str(d), fill=self.COLORS["domain_text"], font=sub_font)
                            elif d in pruned:
                                # Gạch đỏ nhẹ số vừa bị cắt tỉa trong bước hiện tại
                                self.canvas.create_text(px, py, text=str(d), fill=self.COLORS["pruned_text"], font=sub_font)

        # Tô viền nổi bật đoạn (Run) đang thực hiện GAC
        if event.focus_run is not None:
            coords = event.focus_run.cells
            r0, c0 = coords[0]
            r1, c1 = coords[-1]
            rx0 = margin + c0 * cell_px + 2
            ry0 = margin + r0 * cell_px + 2
            rx1 = margin + (c1 + 1) * cell_px - 2
            ry1 = margin + (r1 + 1) * cell_px - 2
            self.canvas.create_rectangle(rx0, ry0, rx1, ry1, outline=self.COLORS["run_highlight"], width=3)


def main() -> None:
    # In nhanh kết quả kiểm chứng ra terminal (tiện chụp báo cáo)
    print(BenchmarkRunner.run_suite(repeats=5))

    # Khởi chạy giao diện trực quan hóa
    root = tk.Tk()
    KakuroVisualizerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()