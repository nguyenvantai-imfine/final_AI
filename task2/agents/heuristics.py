import heapq
from typing import Dict, List, Tuple
from engine.constants import Action, DIR_VECTORS
from engine.game_state import GameState


class TankEvaluator:
    """
    Hàm lượng giá EVAL(s) nâng cao:
    - Kiểm tra đường ngắm thực tế (Line-of-Sight raycasting có xét tường chắn).
    - Đường đi ngắn nhất có trọng số phá tường (Weighted BFS/Dijkstra) có cache O(1).
    - Khuyến khích phá lớp tường bảo vệ căn cứ địch để triệt tiêu thế giằng co hòa 200 lượt.
    """

    _dist_cache: Dict[tuple, Dict[Tuple[int, int], int]] = {}
    _MAX_CACHE_SIZE = 512

    @classmethod
    def clear_cache(cls) -> None:
        cls._dist_cache.clear()

    @classmethod
    def _weighted_distance_map(
        cls, state: GameState, target_r: int, target_c: int
    ) -> Dict[Tuple[int, int], int]:
        """
        Tính khoảng cách hành động tối thiểu từ mọi ô tới (target_r, target_c).
        Đi qua ô trống tốn 1 lượt; đi qua tường tốn (1 + wall.hp) lượt (bắn phá + tiến vào).
        """
        walls_sig = tuple(sorted((pos, w.hp) for pos, w in state.walls.items()))
        cache_key = (state.rows, state.cols, target_r, target_c, walls_sig)
        cached = cls._dist_cache.get(cache_key)
        if cached is not None:
            return cached

        dist: Dict[Tuple[int, int], int] = {(target_r, target_c): 0}
        pq: List[Tuple[int, int, int]] = [(0, target_r, target_c)]
        walls = state.walls
        rows, cols = state.rows, state.cols

        while pq:
            d, r, c = heapq.heappop(pq)
            if d > dist[(r, c)]:
                continue
            # Chi phí để bước VÀO ô (r, c) từ ô lân cận (nr, nc)
            step_cost = 1
            if (r, c) != (target_r, target_c) and (r, c) in walls:
                step_cost = 1 + walls[(r, c)].hp

            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    nd = d + step_cost
                    if nd < dist.get((nr, nc), 9999):
                        dist[(nr, nc)] = nd
                        heapq.heappush(pq, (nd, nr, nc))

        if len(cls._dist_cache) >= cls._MAX_CACHE_SIZE:
            cls._dist_cache.clear()
        cls._dist_cache[cache_key] = dist
        return dist

    @staticmethod
    def _raycast_los(
        state: GameState,
        start_r: int,
        start_c: int,
        direction: Tuple[int, int],
        target_r: int,
        target_c: int,
    ) -> Tuple[bool, int, int]:
        """
        Kiểm tra tia bắn từ (start_r, start_c) theo hướng `direction` tới (target_r, target_c).
        Trả về: (aligned_and_facing, walls_in_between, total_wall_hp_in_between).
        """
        dr, dc = direction
        if dr != 0:
            if start_c != target_c or (target_r - start_r) * dr <= 0:
                return False, 0, 0
        elif dc != 0:
            if start_r != target_r or (target_c - start_c) * dc <= 0:
                return False, 0, 0
        else:
            return False, 0, 0

        r, c = start_r + dr, start_c + dc
        wall_count = 0
        wall_hp_sum = 0
        while (r, c) != (target_r, target_c):
            if not state.in_bounds(r, c):
                return False, 99, 99
            w = state.walls.get((r, c))
            if w is not None:
                wall_count += 1
                wall_hp_sum += w.hp
            r += dr
            c += dc
        return True, wall_count, wall_hp_sum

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

        # 1. Chênh lệch HP (ưu tiên sống sót và tiêu diệt địch)
        score += 650.0 * (my_tank.hp - en_tank.hp)
        score += 750.0 * (my_base.hp - en_base.hp)
        # Thưởng thêm khi địch sắp hết máu (tạo động lực dứt điểm, tránh hòa)
        score += 120.0 * (6 - en_tank.hp) + 140.0 * (9 - en_base.hp)

        # 2. Đường đi ngắn nhất có tính tường (Weighted BFS/Dijkstra)
        dist_to_en_base_map = cls._weighted_distance_map(state, en_base.row, en_base.col)
        dist_to_my_base_map = cls._weighted_distance_map(state, my_base.row, my_base.col)
        dist_to_en_tank_map = cls._weighted_distance_map(state, en_tank.row, en_tank.col)

        my_d_base = dist_to_en_base_map.get((my_tank.row, my_tank.col), 40)
        en_d_base = dist_to_my_base_map.get((en_tank.row, en_tank.col), 40)
        d_tanks = dist_to_en_tank_map.get((my_tank.row, my_tank.col), 40)

        # Tấn công mạnh (hệ số tiếp cận căn cứ địch > phòng thủ nhẹ để tránh giằng co thụ động)
        score -= 32.0 * my_d_base
        score += 24.0 * en_d_base
        score -= 10.0 * d_tanks

        # 3. Line-of-Sight thực tế (có xét tường chắn!)
        # 3a. Xe tăng ta ngắm xe tăng địch
        aligned, w_cnt, w_hp = cls._raycast_los(
            state, my_tank.row, my_tank.col, my_tank.direction, en_tank.row, en_tank.col
        )
        if aligned:
            if w_cnt == 0:
                score += 180.0
            elif w_cnt == 1 and w_hp <= 2:
                score += 35.0  # Sắp xuyên tường

        # 3b. Xe tăng ta ngắm căn cứ địch
        aligned, w_cnt, w_hp = cls._raycast_los(
            state, my_tank.row, my_tank.col, my_tank.direction, en_base.row, en_base.col
        )
        if aligned:
            if w_cnt == 0:
                score += 240.0
            elif w_cnt == 1:
                # Khuyến khích đục lớp tường bảo vệ ngay trước căn cứ địch
                score += max(20.0, 90.0 - 20.0 * w_hp)

        # 3c. Xe tăng địch ngắm ta hoặc căn cứ ta (chỉ phạt khi không bị tường dày che)
        aligned, w_cnt, _ = cls._raycast_los(
            state, en_tank.row, en_tank.col, en_tank.direction, my_tank.row, my_tank.col
        )
        if aligned and w_cnt == 0:
            score -= 160.0

        aligned, w_cnt, w_hp = cls._raycast_los(
            state, en_tank.row, en_tank.col, en_tank.direction, my_base.row, my_base.col
        )
        if aligned:
            if w_cnt == 0:
                score -= 220.0
            elif w_cnt == 1:
                score -= max(15.0, 70.0 - 15.0 * w_hp)

        # 4. Đánh giá đạn đang bay (chỉ tính đạn có đường bay sạch không bị tường chắn)
        for b in state.bullets:
            if b.owner_id == max_player_id:
                ok_t, wt, _ = cls._raycast_los(state, b.row, b.col, b.direction, en_tank.row, en_tank.col)
                if ok_t and wt == 0:
                    score += 220.0
                ok_b, wb, _ = cls._raycast_los(state, b.row, b.col, b.direction, en_base.row, en_base.col)
                if ok_b and wb == 0:
                    score += 260.0
                elif ok_b and wb == 1:
                    score += 65.0  # Đạn đang bay phá tường chắn căn cứ địch
            else:
                ok_t, wt, _ = cls._raycast_los(state, b.row, b.col, b.direction, my_tank.row, my_tank.col)
                if ok_t and wt == 0:
                    score -= 220.0
                ok_b, wb, _ = cls._raycast_los(state, b.row, b.col, b.direction, my_base.row, my_base.col)
                if ok_b and wb == 0:
                    score -= 260.0

        # 5. Phá lớp giáp tường quanh căn cứ địch (giảm dần HP tường địch -> thưởng)
        for (wr, wc), wall in state.walls.items():
            d_en = abs(wr - en_base.row) + abs(wc - en_base.col)
            d_my = abs(wr - my_base.row) + abs(wc - my_base.col)
            if d_en <= 2:
                score -= 18.0 * wall.hp  # Càng ít máu tường quanh base địch càng tốt
            elif d_my <= 2:
                score += 14.0 * wall.hp  # Bảo vệ tường quanh base mình

        return score

    @classmethod
    def order_actions(cls, state: GameState, actions) -> List[Action]:
        """Move Ordering: ưu tiên bắn khi có LOS sạch hoặc trước tường chắn căn cứ địch, sau đó là đi theo đường BFS ngắn nhất."""
        pid = state.current_player
        opp_id = 2 if pid == 1 else 1
        tank = state.tanks[pid]
        opp_tank = state.tanks[opp_id]
        opp_base = state.bases[opp_id]
        dist_map = cls._weighted_distance_map(state, opp_base.row, opp_base.col)
        cur_d = dist_map.get((tank.row, tank.col), 40)

        def priority(act: Action) -> float:
            if act == Action.FIRE:
                ok_t, wt, _ = cls._raycast_los(state, tank.row, tank.col, tank.direction, opp_tank.row, opp_tank.col)
                ok_b, wb, _ = cls._raycast_los(state, tank.row, tank.col, tank.direction, opp_base.row, opp_base.col)
                if (ok_t and wt == 0) or (ok_b and wb == 0):
                    return 120.0
                if ok_b and wb == 1:
                    return 85.0
                # Bắn phá tường ngay trước mặt nếu tường đó nằm gần hướng căn cứ địch
                nr, nc = tank.row + tank.direction[0], tank.col + tank.direction[1]
                if (nr, nc) in state.walls and dist_map.get((nr, nc), 40) < cur_d:
                    return 80.0
                return 20.0

            if act == Action.STAY:
                return -20.0

            dr, dc = DIR_VECTORS[act]
            nr, nc = tank.row + dr, tank.col + dc
            if not state.is_cell_blocked(nr, nc):
                new_d = dist_map.get((nr, nc), 40)
                return 60.0 + (cur_d - new_d) * 18.0
            # Nếu bị chặn bởi tường trên đường ngắn nhất -> ưu tiên xoay mặt vào tường đó để bắn lượt sau
            if (nr, nc) in state.walls and dist_map.get((nr, nc), 40) < cur_d:
                return 55.0
            return 5.0

        return sorted(actions, key=priority, reverse=True)