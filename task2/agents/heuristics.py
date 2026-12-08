from typing import List
from engine.constants import Action, DIR_VECTORS
from engine.game_state import GameState


class TankEvaluator:
    """Hàm lượng giá EVAL(s) và sắp xếp nước đi (Move Ordering) cho Tank Battle."""

    @staticmethod
    def _manhattan(r1: int, c1: int, r2: int, c2: int) -> int:
        return abs(r1 - r2) + abs(c1 - c2)

    @staticmethod
    def _is_aligned_and_facing(tank, target_r: int, target_c: int) -> bool:
        dr, dc = tank.direction
        if dr != 0 and tank.col == target_c:
            return (target_r - tank.row) * dr > 0
        if dc != 0 and tank.row == target_r:
            return (target_c - tank.col) * dc > 0
        return False

    @classmethod
    def evaluate(cls, state: GameState, max_player_id: int) -> float:
        if state.is_terminal():
            return state.utility(max_player_id)

        min_player_id = 2 if max_player_id == 1 else 1
        my_tank = state.tanks[max_player_id]
        en_tank = state.tanks[min_player_id]
        my_base = state.bases[max_player_id]
        en_base = state.bases[min_player_id]

        score = 0.0

        # 1. Chênh lệch HP
        score += 550.0 * (my_tank.hp - en_tank.hp)
        score += 650.0 * (my_base.hp - en_base.hp)

        # 2. Vị trí tấn công
        dist_to_en_base = cls._manhattan(my_tank.row, my_tank.col, en_base.row, en_base.col)
        en_dist_to_my_base = cls._manhattan(en_tank.row, en_tank.col, my_base.row, my_base.col)
        dist_between_tanks = cls._manhattan(my_tank.row, my_tank.col, en_tank.row, en_tank.col)

        score += 18.0 * (en_dist_to_my_base - dist_to_en_base)
        score -= 6.0 * dist_between_tanks

        # 3. Thưởng ngắm thẳng hàng
        if cls._is_aligned_and_facing(my_tank, en_tank.row, en_tank.col):
            score += 95.0
        if cls._is_aligned_and_facing(my_tank, en_base.row, en_base.col):
            score += 110.0
        if cls._is_aligned_and_facing(en_tank, my_tank.row, my_tank.col):
            score -= 85.0
        if cls._is_aligned_and_facing(en_tank, my_base.row, my_base.col):
            score -= 105.0

        # 4. Đánh giá đạn đang bay
        for b in state.bullets:
            if b.owner_id == max_player_id:
                if cls._is_aligned_and_facing(b, en_tank.row, en_tank.col):
                    score += 140.0
                if cls._is_aligned_and_facing(b, en_base.row, en_base.col):
                    score += 160.0
            else:
                if cls._is_aligned_and_facing(b, my_tank.row, my_tank.col):
                    score -= 140.0
                if cls._is_aligned_and_facing(b, my_base.row, my_base.col):
                    score -= 160.0

        return score

    @classmethod
    def order_actions(cls, state: GameState, actions) -> List[Action]:
        """Move Ordering: ưu tiên FIRE khi có mục tiêu thẳng hàng, kế đến là bước tiến gần địch."""
        pid = state.current_player
        opp_id = 2 if pid == 1 else 1
        tank = state.tanks[pid]
        opp_tank = state.tanks[opp_id]
        opp_base = state.bases[opp_id]

        def action_priority(act: Action) -> float:
            if act == Action.FIRE:
                if (
                    cls._is_aligned_and_facing(tank, opp_tank.row, opp_tank.col)
                    or cls._is_aligned_and_facing(tank, opp_base.row, opp_base.col)
                ):
                    return 100.0
                return 35.0
            if act == Action.STAY:
                return -10.0
            dr, dc = DIR_VECTORS[act]
            nr, nc = tank.row + dr, tank.col + dc
            if state.is_cell_blocked(nr, nc):
                return 5.0
            old_d = cls._manhattan(tank.row, tank.col, opp_base.row, opp_base.col)
            new_d = cls._manhattan(nr, nc, opp_base.row, opp_base.col)
            return 50.0 + (old_d - new_d) * 15.0

        return sorted(actions, key=action_priority, reverse=True)