from typing import Dict, List, Optional, Tuple
from engine.constants import (
    Action,
    ALL_ACTIONS,
    DIR_VECTORS,
    TANK_INITIAL_HP,
    BASE_INITIAL_HP,
    WALL_INITIAL_HP,
    DAMAGE_PER_HIT,
    BULLET_SPEED,
    WIN_UTILITY,
    LOSS_UTILITY,
    DRAW_UTILITY,
)
from engine.entities import Tank, Base, Wall, Bullet


class GameState:
    """Biểu diễn trạng thái đầy đủ của Tank Battle theo mô hình Zero-Sum Game."""

    __slots__ = (
        "rows",
        "cols",
        "tanks",
        "bases",
        "walls",
        "bullets",
        "current_player",
        "turn_count",
        "max_turns",
    )

    def __init__(
        self,
        rows: int,
        cols: int,
        tanks: Dict[int, Tank],
        bases: Dict[int, Base],
        walls: Dict[Tuple[int, int], Wall],
        bullets: List[Bullet],
        current_player: int = 1,
        turn_count: int = 0,
        max_turns: int = 200,
    ):
        self.rows = rows
        self.cols = cols
        self.tanks = tanks
        self.bases = bases
        self.walls = walls
        self.bullets = bullets
        self.current_player = current_player  # 1 = MAX, 2 = MIN
        self.turn_count = turn_count
        self.max_turns = max_turns

    def clone(self) -> "GameState":
        """Sao chép nhanh trạng thái (nhanh hơn copy.deepcopy gấp nhiều lần)."""
        return GameState(
            rows=self.rows,
            cols=self.cols,
            tanks={pid: t.clone() for pid, t in self.tanks.items()},
            bases={pid: b.clone() for pid, b in self.bases.items()},
            walls={pos: w.clone() for pos, w in self.walls.items()},
            bullets=[b.clone() for b in self.bullets],
            current_player=self.current_player,
            turn_count=self.turn_count,
            max_turns=self.max_turns,
        )

    def get_legal_actions(self, player_id: Optional[int] = None) -> Tuple[Action, ...]:
        """ACTIONS(s): 6 hành động cố định theo đặc tả."""
        return ALL_ACTIONS

    def in_bounds(self, r: int, c: int) -> bool:
        return 0 <= r < self.rows and 0 <= c < self.cols

    def is_cell_blocked(self, r: int, c: int) -> bool:
        if not self.in_bounds(r, c):
            return True
        if (r, c) in self.walls:
            return True
        for b in self.bases.values():
            if b.is_alive and b.row == r and b.col == c:
                return True
        for t in self.tanks.values():
            if t.is_alive and t.row == r and t.col == c:
                return True
        return False

    def apply_action(self, action: Action) -> "GameState":
        """RESULT(s, a): Thực hiện hành động và cập nhật đạn từng ô một (tối đa 3 ô/chu kỳ)."""
        next_state = self.clone()
        pid = next_state.current_player
        tank = next_state.tanks[pid]

        if tank.is_alive:
            if action in DIR_VECTORS:
                dr, dc = DIR_VECTORS[action]
                tank.direction = (dr, dc)
                nr, nc = tank.row + dr, tank.col + dc
                if not next_state.is_cell_blocked(nr, nc):
                    tank.row, tank.col = nr, nc
                    # Kiểm tra nếu xe tăng tự di chuyển vào viên đạn đối phương đang bay
                    remaining = []
                    for b in next_state.bullets:
                        if b.owner_id != pid and b.row == nr and b.col == nc:
                            tank.take_damage(DAMAGE_PER_HIT)
                        else:
                            remaining.append(b)
                    next_state.bullets = remaining

            elif action == Action.FIRE:
                new_bullet = Bullet(pid, tank.row, tank.col, tank.direction)
                next_state.bullets.append(new_bullet)
            # Action.STAY: không thay đổi vị trí & hướng

        # Cập nhật tất cả đạn của người chơi hiện tại (3 ô/chu kỳ, kiểm tra va chạm từng ô)
        next_state._advance_bullets_for_player(pid)

        next_state.current_player = 2 if pid == 1 else 1
        next_state.turn_count += 1
        return next_state

    def _advance_bullets_for_player(self, owner_id: int) -> None:
        surviving_bullets: List[Bullet] = []
        other_bullets = [b for b in self.bullets if b.owner_id != owner_id]
        own_bullets = [b for b in self.bullets if b.owner_id == owner_id]

        for bullet in own_bullets:
            hit = False
            dr, dc = bullet.direction
            for _ in range(BULLET_SPEED):
                nr, nc = bullet.row + dr, bullet.col + dc
                if not self.in_bounds(nr, nc):
                    hit = True
                    break

                # 1. Va chạm tường
                wall = self.walls.get((nr, nc))
                if wall is not None:
                    wall.take_damage(DAMAGE_PER_HIT)
                    if not wall.is_alive:
                        del self.walls[(nr, nc)]
                    hit = True
                    break

                # 2. Va chạm căn cứ
                hit_base = False
                for base in self.bases.values():
                    if base.is_alive and base.row == nr and base.col == nc:
                        base.take_damage(DAMAGE_PER_HIT)
                        hit_base = True
                        break
                if hit_base:
                    hit = True
                    break

                # 3. Va chạm xe tăng
                hit_tank = False
                for tank in self.tanks.values():
                    if tank.is_alive and tank.row == nr and tank.col == nc:
                        tank.take_damage(DAMAGE_PER_HIT)
                        hit_tank = True
                        break
                if hit_tank:
                    hit = True
                    break

                # 4. Va chạm đạn đối phương (triệt tiêu lẫn nhau)
                collided_idx = -1
                for idx, ob in enumerate(other_bullets):
                    if ob.row == nr and ob.col == nc:
                        collided_idx = idx
                        break
                if collided_idx != -1:
                    other_bullets.pop(collided_idx)
                    hit = True
                    break

                bullet.row, bullet.col = nr, nc

            if not hit:
                surviving_bullets.append(bullet)

        self.bullets = other_bullets + surviving_bullets

    def is_player_operational(self, player_id: int) -> bool:
        return self.tanks[player_id].is_alive and self.bases[player_id].is_alive

    def is_terminal(self) -> bool:
        """TERMINAL-TEST(s): Kết thúc khi 1 Tank hoặc 1 Base bị phá hủy (hoặc hết lượt)."""
        if not self.is_player_operational(1) or not self.is_player_operational(2):
            return True
        return self.turn_count >= self.max_turns

    def get_winner(self) -> Optional[int]:
        p1_ok = self.is_player_operational(1)
        p2_ok = self.is_player_operational(2)
        if p1_ok and not p2_ok:
            return 1
        if p2_ok and not p1_ok:
            return 2
        if self.is_terminal():
            return 0  # Hòa
        return None

    def utility(self, max_player_id: int = 1) -> float:
        """UTILITY(s, p): Giá trị kết thúc cho max_player_id (ưu tiên thắng sớm)."""
        winner = self.get_winner()
        if winner == max_player_id:
            return WIN_UTILITY - self.turn_count
        if winner == (2 if max_player_id == 1 else 1):
            return LOSS_UTILITY + self.turn_count
        return DRAW_UTILITY

    def state_key(self) -> tuple:
        """Khóa băm bất biến phục vụ Transposition Table."""
        t1, t2 = self.tanks[1], self.tanks[2]
        b1, b2 = self.bases[1], self.bases[2]
        walls_key = tuple(sorted((pos, w.hp) for pos, w in self.walls.items()))
        bullets_key = tuple(
            sorted((b.owner_id, b.row, b.col, b.direction) for b in self.bullets)
        )
        return (
            self.current_player,
            (t1.row, t1.col, t1.direction, t1.hp),
            (t2.row, t2.col, t2.direction, t2.hp),
            b1.hp,
            b2.hp,
            walls_key,
            bullets_key,
        )

    @staticmethod
    def create_standard_map() -> "GameState":
        """Bản đồ đối xứng 11x11 chuẩn Battle City (Tank HP=6, Base HP=9, Wall HP=3)."""
        rows, cols = 11, 11
        tanks = {
            1: Tank(1, 9, 3, (-1, 0), TANK_INITIAL_HP),  # Player 1 (dưới, hướng lên)
            2: Tank(2, 1, 7, (1, 0), TANK_INITIAL_HP),   # Player 2 (trên, hướng xuống)
        }
        bases = {
            1: Base(1, 10, 5, BASE_INITIAL_HP),
            2: Base(2, 0, 5, BASE_INITIAL_HP),
        }
        wall_coords = [
            # Tường bảo vệ Base 1 & Base 2
            (10, 4), (9, 4), (9, 5), (9, 6), (10, 6),
            (0, 4), (1, 4), (1, 5), (1, 6), (0, 6),
            # Chướng ngại vật trung tâm đối xứng
            (3, 2), (3, 3), (3, 7), (3, 8),
            (5, 1), (5, 4), (5, 5), (5, 6), (5, 9),
            (7, 2), (7, 3), (7, 7), (7, 8),
        ]
        walls = {pos: Wall(pos[0], pos[1], WALL_INITIAL_HP) for pos in wall_coords}
        return GameState(rows, cols, tanks, bases, walls, [], current_player=1, max_turns=200)

    @staticmethod
    def create_endgame_scenario() -> "GameState":
        """Kịch bản tàn cuộc 5x5 (HP thấp) để Pure Minimax & Pure Alpha-Beta hội tụ được tới nút lá."""
        rows, cols = 5, 5
        tanks = {
            1: Tank(1, 3, 1, (-1, 0), hp=1),
            2: Tank(2, 1, 3, (1, 0), hp=1),
        }
        bases = {
            1: Base(1, 4, 2, hp=1),
            2: Base(2, 0, 2, hp=1),
        }
        wall_coords = [(2, 2), (2, 1)]
        walls = {pos: Wall(pos[0], pos[1], hp=1) for pos in wall_coords}
        return GameState(rows, cols, tanks, bases, walls, [], current_player=1, max_turns=8)