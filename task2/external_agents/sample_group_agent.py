import random
from engine.constants import Action
from engine.game_state import GameState
from agents.base_agent import BaseAgent
from agents.heuristics import TankEvaluator


class GreedyShooterAgent(BaseAgent):
    """Ví dụ thuật toán của một nhóm khác: tham lam bậc 1 (1-ply lookahead)."""

    def __init__(self, player_id: int):
        super().__init__(player_id, name="GroupX GreedyShooter")

    def select_action(self, state: GameState) -> Action:
        actions = list(state.get_legal_actions(self.player_id))
        random.shuffle(actions)
        best_act = actions[0]
        best_score = float("-inf")
        for act in actions:
            score = TankEvaluator.evaluate(state.apply_action(act), self.player_id)
            if score > best_score:
                best_score = score
                best_act = act
        return best_act