import statistics
from typing import Optional

from models import KakuroBoard
from solver import KakuroCSPSolver, SolverMetrics


class BenchmarkRunner:
    """Đánh giá tính đúng đắn (correctness), độ ổn định (stability) và hiệu năng (effectiveness)."""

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