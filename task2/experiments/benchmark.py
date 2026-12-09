import csv
import os
import statistics
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.game_state import GameState
from agents.heuristics import TankEvaluator
from agents.minimax_agents import (
    MinimaxAgent,
    AlphaBetaAgent,
    HeuristicMinimaxAgent,
    HeuristicAlphaBetaAgent,
    IterativeDeepeningAgent,
)
from agents.plugin_loader import AgentPluginLoader
from external_agents.sample_group_agent import GreedyShooterAgent


class BenchmarkSuite:
    def __init__(self, output_dir: str = "experiments/outputs"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def measure_agent(self, agent_factory, states, repeats: int = 3):
        times_ms = []
        nodes_list = []
        pruned_list = []
        depths = []
        timeouts = 0

        for _, state in states:
            for _ in range(repeats):
                TankEvaluator.clear_cache()  # Xóa cache để đo công bằng giữa các lần
                agent = agent_factory(1)
                agent.select_action(state.clone())
                st = agent.last_stats
                times_ms.append(st.execution_time * 1000.0)
                nodes_list.append(st.nodes_explored)
                pruned_list.append(st.pruned_branches)
                depths.append(st.max_depth_reached)
                if st.timed_out:
                    timeouts += 1

        return {
            "time_mean_ms": round(statistics.mean(times_ms), 2),
            "time_std_ms": round(statistics.stdev(times_ms) if len(times_ms) > 1 else 0.0, 2),
            "nodes_mean": round(statistics.mean(nodes_list), 1),
            "nodes_std": round(statistics.stdev(nodes_list) if len(nodes_list) > 1 else 0.0, 1),
            "pruned_mean": round(statistics.mean(pruned_list), 1),
            "max_depth": max(depths),
            "timeout_rate": f"{timeouts}/{len(times_ms)}",
        }

    def run_scenario_experiments(self):
        rows = []

        # 1. So sánh 4 cấu hình trên 3 cấp độ kịch bản (Endgame 5x5, Medium 7x7, Standard 11x11)
        scenarios = [
            ("1. Endgame 5x5", [("endgame", GameState.create_endgame_scenario())], 3),
            ("2. Medium 7x7", [("medium", GameState.create_medium_scenario())], 2),
            ("3. Standard 11x11 (4 states)", GameState.create_benchmark_states(), 2),
        ]

        configs = [
            ("Pure Minimax (tl=3s)", lambda pid: MinimaxAgent(pid, time_limit=3.0)),
            ("Pure Alpha-Beta (tl=3s)", lambda pid: AlphaBetaAgent(pid, time_limit=3.0)),
            ("Heuristic Minimax (d=2)", lambda pid: HeuristicMinimaxAgent(pid, max_depth=2)),
            ("Heuristic Alpha-Beta (d=2)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=2)),
            ("Heuristic Minimax (d=3)", lambda pid: HeuristicMinimaxAgent(pid, max_depth=3)),
            ("Heuristic Alpha-Beta (d=3)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=3)),
            ("Heuristic Minimax (d=4)", lambda pid: HeuristicMinimaxAgent(pid, max_depth=4)),
            ("Heuristic Alpha-Beta (d=4)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=4)),
            ("Iterative Deepening (0.3s)", lambda pid: IterativeDeepeningAgent(pid, time_limit=0.3)),
        ]

        print("\n=== THỰC NGHIỆM 1: SO SÁNH HIỆU NĂNG TÌM KIẾM (MEAN ± STD) ===")
        for sc_name, sc_states, rep in scenarios:
            print(f"\n--- {sc_name} ---")
            print(f"{'Algorithm':<28} | {'Time (ms)':>16} | {'Nodes':>16} | {'Pruned':>8} | {'Depth':>5} | {'Timeout'}")
            print("-" * 92)
            for cfg_name, factory in configs:
                res = self.measure_agent(factory, sc_states, repeats=rep)
                row = {"scenario": sc_name, "algorithm": cfg_name, **res}
                rows.append(row)
                print(
                    f"{cfg_name:<28} | {res['time_mean_ms']:>7.2f}±{res['time_std_ms']:<7.2f} | "
                    f"{res['nodes_mean']:>8.1f}±{res['nodes_std']:<6.1f} | "
                    f"{res['pruned_mean']:>8.1f} | {res['max_depth']:>5} | {res['timeout_rate']}"
                )

        csv_path = os.path.join(self.output_dir, "benchmark_states.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\n[OK] Đã lưu: {csv_path}")
        self.plot_depth_comparison(rows)

    def plot_depth_comparison(self, rows):
        """Vẽ biểu đồ Depth vs Time và Depth vs Nodes trên bản đồ chuẩn 11x11."""
        depths = [2, 3, 4]
        hm_time, ab_time = [], []
        hm_nodes, ab_nodes = [], []

        for d in depths:
            for r in rows:
                if r["scenario"].startswith("3. Standard"):
                    if r["algorithm"] == f"Heuristic Minimax (d={d})":
                        hm_time.append(r["time_mean_ms"])
                        hm_nodes.append(r["nodes_mean"])
                    elif r["algorithm"] == f"Heuristic Alpha-Beta (d={d})":
                        ab_time.append(r["time_mean_ms"])
                        ab_nodes.append(r["nodes_mean"])

        fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

        axes[0].plot(depths, hm_time, marker="o", linewidth=2, label="Heuristic Minimax")
        axes[0].plot(depths, ab_time, marker="s", linewidth=2, label="Heuristic Alpha-Beta (MO+TT)")
        axes[0].set_title("Search Depth vs Execution Time (11x11)")
        axes[0].set_xlabel("Search Depth (plies)")
        axes[0].set_ylabel("Mean Execution Time (ms)")
        axes[0].set_xticks(depths)
        axes[0].grid(True, linestyle="--", alpha=0.5)
        axes[0].legend()

        axes[1].plot(depths, hm_nodes, marker="o", linewidth=2, label="Heuristic Minimax")
        axes[1].plot(depths, ab_nodes, marker="s", linewidth=2, label="Heuristic Alpha-Beta (MO+TT)")
        axes[1].set_title("Search Depth vs Explored Nodes (11x11)")
        axes[1].set_xlabel("Search Depth (plies)")
        axes[1].set_ylabel("Mean Nodes Explored")
        axes[1].set_xticks(depths)
        axes[1].grid(True, linestyle="--", alpha=0.5)
        axes[1].legend()

        plt.tight_layout()
        chart_path = os.path.join(self.output_dir, "depth_comparison.png")
        plt.savefig(chart_path, dpi=200)
        plt.close()
        print(f"[OK] Đã xuất biểu đồ: {chart_path}")

    def play_match(self, p1_agent, p2_agent, initial_state: GameState):
        state = initial_state.clone()
        agents = {1: p1_agent, 2: p2_agent}
        while not state.is_terminal():
            pid = state.current_player
            act = AgentPluginLoader.safe_select_action(agents[pid], state, soft_time_limit=10.0)
            state = state.apply_action(act)
        return (
            state.get_winner(),
            state.turn_count,
            state.tanks[1].hp + state.bases[1].hp,
            state.tanks[2].hp + state.bases[2].hp,
        )

    def run_tournament(self):
        """Thực nghiệm 2: Đấu trực tiếp (đổi bên P1/P2) để đo tỉ lệ thắng và kiểm chứng phá thế hòa."""
        print("\n=== THỰC NGHIỆM 2: ĐẤU TRỰC TIẾP GIỮA CÁC CẤU HÌNH (HEAD-TO-HEAD) ===")
        matchups = [
            (
                "H-AlphaBeta (d=4)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=4),
                "H-AlphaBeta (d=2)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=2),
            ),
            (
                "H-AlphaBeta (d=4)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=4),
                "GreedyShooter (1-ply)", lambda pid: GreedyShooterAgent(pid),
            ),
            (
                "H-AlphaBeta (d=3)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=3),
                "H-Minimax (d=2)", lambda pid: HeuristicMinimaxAgent(pid, max_depth=2),
            ),
            (
                "IterDeepening (0.25s)", lambda pid: IterativeDeepeningAgent(pid, time_limit=0.25),
                "H-AlphaBeta (d=2)", lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=2),
            ),
        ]

        test_maps = [
            ("Standard 11x11", GameState.create_standard_map()),
            ("Medium 7x7", GameState.create_medium_scenario()),
        ]

        results = []
        print(f"{'Matchup':<42} | {'Map':<14} | {'A Win':>5} | {'B Win':>5} | {'Draw':>4} | {'Avg Turns':>9}")
        print("-" * 92)

        for name_a, fac_a, name_b, fac_b in matchups:
            for map_name, init_state in test_maps:
                a_wins, b_wins, draws = 0, 0, 0
                turns_list = []

                # Lượt đi: A là P1, B là P2
                w1, t1, _, _ = self.play_match(fac_a(1), fac_b(2), init_state)
                turns_list.append(t1)
                if w1 == 1:
                    a_wins += 1
                elif w1 == 2:
                    b_wins += 1
                else:
                    draws += 1

                # Lượt về: B là P1, A là P2 (công bằng tuyệt đối)
                w2, t2, _, _ = self.play_match(fac_b(1), fac_a(2), init_state)
                turns_list.append(t2)
                if w2 == 2:
                    a_wins += 1
                elif w2 == 1:
                    b_wins += 1
                else:
                    draws += 1

                avg_turns = round(statistics.mean(turns_list), 1)
                label = f"{name_a} vs {name_b}"
                results.append({
                    "matchup": label,
                    "map": map_name,
                    "a_wins": a_wins,
                    "b_wins": b_wins,
                    "draws": draws,
                    "avg_turns": avg_turns,
                })
                print(f"{label:<42} | {map_name:<14} | {a_wins:>5} | {b_wins:>5} | {draws:>4} | {avg_turns:>9.1f}")

        csv_path = os.path.join(self.output_dir, "tournament_results.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
            writer.writeheader()
            writer.writerows(results)
        print(f"\n[OK] Đã lưu: {csv_path}")


if __name__ == "__main__":
    suite = BenchmarkSuite()
    suite.run_scenario_experiments()
    suite.run_tournament()