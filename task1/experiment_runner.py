import csv
import os
import random
import statistics
from typing import List
import matplotlib.pyplot as plt

from nqueens_sat import NQueensSATSolver
from nqueens_min_conflicts import NQueensMinConflicts
from board_renderer import BoardRenderer


class ExperimentRunner:
    def __init__(self, output_dir: str = "results"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.renderer = BoardRenderer()

    def run_sat_experiments(
        self,
        ns: List[int] = [4, 8, 12, 16, 20, 30, 50, 75, 100],
        repeats: int = 5,
    ):
        """Bảng 1 & Hình 1: Thực nghiệm SAT (Glucose3)."""
        csv_path = os.path.join(self.output_dir, "sat_results.csv")
        rows = []

        print("\n=== THÍ NGHIỆM 1: SAT SOLVER (GLUCOSE3) ===")
        print(f"{'N':<5} | {'Mệnh đề':<10} | {'CNF TB (s)':<12} | {'Solve TB (s)':<13} | {'Solve Med (s)'}")
        print("-" * 68)

        for n in ns:
            cnf_times, solve_times = [], []
            num_clauses = 0
            for _ in range(repeats):
                solver = NQueensSATSolver(n)
                queens, num_clauses, c_time, s_time = solver.solve()
                assert queens is not None, f"SAT không tìm thấy nghiệm cho N={n}"
                cnf_times.append(c_time)
                solve_times.append(s_time)

            row = {
                "N": n,
                "num_clauses": num_clauses,
                "expected_clauses": NQueensSATSolver.expected_clause_count(n),
                "cnf_time_mean": statistics.mean(cnf_times),
                "cnf_time_median": statistics.median(cnf_times),
                "solve_time_mean": statistics.mean(solve_times),
                "solve_time_median": statistics.median(solve_times),
            }
            rows.append(row)
            print(
                f"{n:<5} | {num_clauses:<10} | {row['cnf_time_mean']:<12.5f} | "
                f"{row['solve_time_mean']:<13.5f} | {row['solve_time_median']:.5f}"
            )

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"Đã lưu kết quả SAT tại: {csv_path}")

        # Hình 1: Thời gian SAT theo N (trục log để thấy rõ độ tăng trưởng)
        fig, ax = plt.subplots(figsize=(7, 4.5))
        x = [r["N"] for r in rows]
        ax.plot(x, [r["cnf_time_mean"] for r in rows], marker="s", label="Thời gian sinh CNF (TB)")
        ax.plot(x, [r["solve_time_mean"] for r in rows], marker="o", label="Thời gian Glucose3 giải (TB)")
        ax.set_yscale("log")
        ax.set_title("Thời gian thực thi SAT Solver (Glucose3) theo N (trục Log)", fontweight="bold")
        ax.set_xlabel("Kích thước bàn cờ N")
        ax.set_ylabel("Thời gian (giây - thang log)")
        ax.grid(True, which="both", linestyle="--", alpha=0.5)
        ax.legend()
        plt.tight_layout()
        fig_path = os.path.join(self.output_dir, "fig1_sat_time.png")
        plt.savefig(fig_path, dpi=150)
        plt.close(fig)
        print(f"Đã lưu Hình 1 tại: {fig_path}")

    def run_min_conflicts_experiments(
        self,
        ns: List[int] = [8, 16, 32, 50, 100],
        trials: int = 50,
        max_steps: int = NQueensMinConflicts.DEFAULT_MAX_STEPS,
        base_seed: int = 42,
    ):
        """Bảng 2 & Hình 2: So sánh công bằng Standard vs Max-Conflicts vs Max-Conflicts-Tabu."""
        csv_path = os.path.join(self.output_dir, "min_conflicts_results.csv")
        modes = ["standard", "max_conflicts", "max_conflicts_tabu"]
        rows = []

        print(f"\n=== THÍ NGHIỆM 2: MIN-CONFLICTS ({trials} lần thử/N, max_steps={max_steps}) ===")
        print(
            f"{'N':<4} | {'Mode':<19} | {'Tỷ lệ':<7} | {'Bước TB':<8} | "
            f"{'Bước Med':<8} | {'Bước SD':<8} | {'Time TB (s)'}"
        )
        print("-" * 82)

        for n in ns:
            # Tạo trước tập trạng thái ban đầu cố định để các phương pháp chạy công bằng
            init_rng = random.Random(base_seed + n)
            initial_states = [
                [init_rng.randint(0, n - 1) for _ in range(n)] for _ in range(trials)
            ]

            for mode in modes:
                succ_steps, succ_times = [], []
                for idx, init_state in enumerate(initial_states):
                    solver = NQueensMinConflicts(n, max_steps=max_steps)
                    ok, _, steps, elapsed = solver.solve(
                        mode=mode,
                        initial_state=init_state,
                        seed=base_seed + idx,
                        record_history=False,  # Tắt lưu lịch sử khi đo thời gian
                    )
                    if ok:
                        succ_steps.append(steps)
                        succ_times.append(elapsed)

                rate = len(succ_steps) / trials
                step_mean = statistics.mean(succ_steps) if succ_steps else 0.0
                step_med = statistics.median(succ_steps) if succ_steps else 0.0
                step_std = statistics.stdev(succ_steps) if len(succ_steps) > 1 else 0.0
                time_mean = statistics.mean(succ_times) if succ_times else 0.0
                time_med = statistics.median(succ_times) if succ_times else 0.0
                time_std = statistics.stdev(succ_times) if len(succ_times) > 1 else 0.0

                rows.append({
                    "N": n,
                    "mode": mode,
                    "trials": trials,
                    "max_steps": max_steps,
                    "success_rate": rate,
                    "steps_mean": step_mean,
                    "steps_median": step_med,
                    "steps_std": step_std,
                    "time_mean": time_mean,
                    "time_median": time_med,
                    "time_std": time_std,
                })
                print(
                    f"{n:<4} | {mode:<19} | {rate*100:5.1f}% | {step_mean:<8.1f} | "
                    f"{step_med:<8.1f} | {step_std:<8.1f} | {time_mean:.6f}"
                )
            print("-" * 82)

        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"Đã lưu kết quả Min-Conflicts tại: {csv_path}")

        # Hình 2: So sánh số bước trung vị và thời gian trung bình
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
        for mode in modes:
            sub = [r for r in rows if r["mode"] == mode]
            xs = [r["N"] for r in sub]
            ax1.plot(xs, [r["steps_median"] for r in sub], marker="o", label=mode)
            ax2.plot(xs, [r["time_mean"] for r in sub], marker="s", label=mode)

        ax1.set_title("Số bước trung vị (trên các lần thành công)", fontweight="bold")
        ax1.set_xlabel("N")
        ax1.set_ylabel("Số bước")
        ax1.grid(True, linestyle="--", alpha=0.5)
        ax1.legend()

        ax2.set_title("Thời gian chạy trung bình (giây)", fontweight="bold")
        ax2.set_xlabel("N")
        ax2.set_ylabel("Thời gian (s)")
        ax2.grid(True, linestyle="--", alpha=0.5)
        ax2.legend()

        plt.tight_layout()
        fig_path = os.path.join(self.output_dir, "fig2_min_conflicts_comparison.png")
        plt.savefig(fig_path, dpi=150)
        plt.close(fig)
        print(f"Đã lưu Hình 2 tại: {fig_path}")

    def generate_report_figures(self):
        """Hình 3: Ví dụ nghiệm SAT N=8 và đường giảm xung đột Min-Conflicts."""
        # 3a. Ảnh tĩnh nghiệm SAT N = 8
        sat = NQueensSATSolver(8)
        queens, _, _, _ = sat.solve()
        if queens:
            self.renderer.render_static(
                queens,
                title="Nghiệm bài toán 8-Queens (Glucose3 SAT)",
                save_path=os.path.join(self.output_dir, "fig3a_sat_n8.png"),
                show=False,
            )

        # 3b. Đường giảm xung đột (N = 20 để thấy rõ xu hướng)
        n = 20
        rng = random.Random(123)
        init_state = [rng.randint(0, n - 1) for _ in range(n)]
        histories = {}
        for mode in ["standard", "max_conflicts", "max_conflicts_tabu"]:
            mc = NQueensMinConflicts(n, max_steps=300)
            mc.solve(mode=mode, initial_state=init_state, seed=123, record_history=True)
            histories[mode] = mc.history

        self.renderer.plot_conflicts_curve(
            histories,
            n=n,
            save_path=os.path.join(self.output_dir, "fig3b_conflicts_curve.png"),
            show=False,
        )