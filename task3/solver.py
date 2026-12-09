import time
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Generator, List, Optional, Set, Tuple

from models import Coord, KakuroBoard, Run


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
    """Kết quả đo đạc hiệu năng sau một lần giải."""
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

    @staticmethod
    def _clone_domains(domains: Dict[Coord, Set[int]]) -> Dict[Coord, Set[int]]:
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
        in_queue = {r.run_id for r in run_queue}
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
            for peer in self.board.peers[var]:
                if peer not in assignment and val in domains[peer]:
                    cost += 1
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
                                return 9999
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

    # --- Recursive Backtracking Search ---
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
            _, detail = self.board.verify_solution(result)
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