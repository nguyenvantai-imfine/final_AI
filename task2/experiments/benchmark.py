import csv
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.game_state import GameState
from agents.minimax_agents import (
    MinimaxAgent,
    AlphaBetaAgent,
    HeuristicMinimaxAgent,
    HeuristicAlphaBetaAgent,
)


class ExperimentRunner:
    """Chạy benchmark công bằng trên cùng kịch bản và cùng điều kiện tìm kiếm."""

    def run_single_state_benchmark(self, scenario_name: str, state: GameState, agents: list) -> list:
        results = []
        print(f"\n=== KỊCH BẢN: {scenario_name} ===")
        print(f"{'Configuration':<32} | {'Action':<11} | {'Time (ms)':>10} | {'Nodes':>9} | {'Depth':>5} | {'Pruned':>8} | {'Timeout'}")
        print("-" * 96)

        for agent in agents:
            action = agent.select_action(state.clone())
            st = agent.last_stats
            row = {
                "scenario": scenario_name,
                "algorithm": agent.name,
                "chosen_action": action.value,
                "time_ms": round(st.execution_time * 1000, 3),
                "nodes_explored": st.nodes_explored,
                "max_depth": st.max_depth_reached,
                "pruned_branches": st.pruned_branches,
                "tt_hits": st.tt_hits,
                "timed_out": st.timed_out,
            }
            results.append(row)
            print(
                f"{row['algorithm']:<32} | {row['chosen_action']:<11} | "
                f"{row['time_ms']:>10.3f} | {row['nodes_explored']:>9} | "
                f"{row['max_depth']:>5} | {row['pruned_branches']:>8} | {row['timed_out']}"
            )
        return results

    def export_csv(self, rows: list, filepath: str = "benchmark_results.csv") -> None:
        if not rows:
            return
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nĐã xuất kết quả thực nghiệm ra file: {filepath}")


if __name__ == "__main__":
    runner = ExperimentRunner()
    all_rows = []

    # Kịch bản A: Tàn cuộc 5x5 (trạng thái Terminal đạt được trong <= 8 plies)
    # Giúp so sánh công bằng cả 4 cấu hình (Pure Minimax và Pure Alpha-Beta không bị timeout)
    endgame_state = GameState.create_endgame_scenario()
    agents_endgame = [
        MinimaxAgent(player_id=1, time_limit=10.0),
        AlphaBetaAgent(player_id=1, time_limit=10.0),
        HeuristicMinimaxAgent(player_id=1, max_depth=4),
        HeuristicAlphaBetaAgent(player_id=1, max_depth=4),
    ]
    all_rows.extend(runner.run_single_state_benchmark("Endgame 5x5 (HP=1)", endgame_state, agents_endgame))

    # Kịch bản B: Bản đồ chuẩn 11x11 (Tank HP=6, Base HP=9, Wall HP=3) tại các độ sâu d = 2, 3, 4
    std_state = GameState.create_standard_map()
    agents_std = [
        MinimaxAgent(player_id=1, time_limit=3.0),
        AlphaBetaAgent(player_id=1, time_limit=3.0),
        HeuristicMinimaxAgent(player_id=1, max_depth=2),
        HeuristicAlphaBetaAgent(player_id=1, max_depth=2),
        HeuristicMinimaxAgent(player_id=1, max_depth=3),
        HeuristicAlphaBetaAgent(player_id=1, max_depth=3),
        HeuristicMinimaxAgent(player_id=1, max_depth=4),
        HeuristicAlphaBetaAgent(player_id=1, max_depth=4),
    ]
    all_rows.extend(runner.run_single_state_benchmark("Standard 11x11 (d=2,3,4)", std_state, agents_std))

    runner.export_csv(all_rows)