from typing import Dict, List, Optional, Set, Tuple

Coord = Tuple[int, int]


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

    def __init__(
        self,
        run_id: str,
        direction: str,
        target_sum: int,
        clue_coord: Coord,
        cells: List[Coord],
    ):
        self.run_id = run_id
        self.direction = direction  # "ACROSS" hoặc "DOWN"
        self.target_sum = target_sum
        self.clue_coord = clue_coord
        self.cells = cells

    def __repr__(self) -> str:
        return f"Run({self.run_id}, {self.direction}, sum={self.target_sum}, cells={self.cells})"


class KakuroBoard:
    """Quản lý cấu trúc bảng Kakuro, tập biến, miền ban đầu và các ràng buộc."""

    # None = BlockCell | (down, across) = ClueCell | 0 = VariableCell
    EXAMPLE_5X5 = [
        [None,       None,       (21, None), (14, None), None],
        [None,       (14, 12),   0,          0,          (11, None)],
        [(None, 21), 0,          0,          0,          0],
        [(None, 11), 0,          0,          0,          0],
        [None,       (None, 16), 0,          0,          None],
    ]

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