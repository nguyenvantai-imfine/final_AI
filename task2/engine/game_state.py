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
        self.current_player = current_player
        self.turn_count = turn_count
        self.max_turns = max_turns

    def clone(self) -> "GameState":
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

    def get_legal_actions(
        self, player_id: Optional[int] = None, prune_redundant: bool = True
    ) -> Tuple[Action, ...]:
        """
        ACTIONS(s): Đủ 6 hành động theo đề bài.
        Nếu prune_redundant=True: lược bỏ các nước di chuyển vào vật cản khi xe tăng
        đã quay sẵn về hướng đó (vì kết quả trùng hệt STAY), giúp giảm phình cây tìm kiếm.
        """
        if not prune_redundant:
            return ALL_ACTIONS

        pid = self.current_player if player_id is None else player_id
        tank = self.tanks[pid]
        if not tank.is_alive:
            return (Action.STAY,)

        effective: List[Action] = []
        for act in ALL_ACTIONS:
            if act in DIR_VECTORS:
                dr, dc = DIR_VECTORS[act]
                nr, nc = tank.row + dr, tank.col + dc
                # Nếu bị chặn VÀ đã quay sẵn hướng đó -> trùng hệt STAY -> bỏ
                if self.is_cell_blocked(nr, nc) and tank.direction == (dr, dc):
                    continue
            effective.append(act)
        return tuple(effective)

    def apply_action(self, action: Action) -> "GameState":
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
                    remaining = []
                    for b in next_state.bullets:
                        if b.owner_id != pid and b.row == nr and b.col == nc:
                            tank.take_damage(DAMAGE_PER_HIT)
                        else:
                            remaining.append(b)
                    next_state.bullets = remaining
            elif action == Action.FIRE:
                next_state.bullets.append(Bullet(pid, tank.row, tank.col, tank.direction))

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

                wall = self.walls.get((nr, nc))
                if wall is not None:
                    wall.take_damage(DAMAGE_PER_HIT)
                    if not wall.is_alive:
                        del self.walls[(nr, nc)]
                    hit = True
                    break

                hit_base = False
                for base in self.bases.values():
                    if base.is_alive and base.row == nr and base.col == nc:
                        base.take_damage(DAMAGE_PER_HIT)
                        hit_base = True
                        break
                if hit_base:
                    hit = True
                    break

                hit_tank = False
                for tank in self.tanks.values():
                    if tank.is_alive and tank.row == nr and tank.col == nc:
                        tank.take_damage(DAMAGE_PER_HIT)
                        hit_tank = True
                        break
                if hit_tank:
                    hit = True
                    break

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
            return 0
        return None

    def utility(self, max_player_id: int = 1) -> float:
        """
        UTILITY(s, p) thuần Zero-Sum (không phụ thuộc turn_count để tránh sai lệch TT).
        Việc ưu tiên thắng sớm được xử lý bằng mate-distance normalization trong thuật toán tìm kiếm.
        """
        winner = self.get_winner()
        if winner == max_player_id:
            return WIN_UTILITY
        if winner == (2 if max_player_id == 1 else 1):
            return LOSS_UTILITY
        return DRAW_UTILITY

    def state_key(self) -> tuple:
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
        rows, cols = 11, 11
        tanks = {
            1: Tank(1, 9, 3, (-1, 0), TANK_INITIAL_HP),
            2: Tank(2, 1, 7, (1, 0), TANK_INITIAL_HP),
        }
        bases = {
            1: Base(1, 10, 5, BASE_INITIAL_HP),
            2: Base(2, 0, 5, BASE_INITIAL_HP),
        }
        wall_coords = [
            (10, 4), (9, 4), (9, 5), (9, 6), (10, 6),
            (0, 4), (1, 4), (1, 5), (1, 6), (0, 6),
            (3, 2), (3, 3), (3, 7), (3, 8),
            (5, 1), (5, 4), (5, 5), (5, 6), (5, 9),
            (7, 2), (7, 3), (7, 7), (7, 8),
        ]
        walls = {pos: Wall(pos[0], pos[1], WALL_INITIAL_HP) for pos in wall_coords}
        return GameState(rows, cols, tanks, bases, walls, [], current_player=1, max_turns=200)

    @staticmethod
    def create_endgame_scenario() -> "GameState":
        """Kịch bản 1: Tàn cuộc 5x5 (HP=1, max_turns=6) - Pure Minimax & AB đều hội tụ hoàn toàn."""
        rows, cols = 5, 5
        tanks = {
            1: Tank(1, 3, 1, (-1, 0), hp=1),
            2: Tank(2, 1, 3, (1, 0), hp=1),
        }
        bases = {
            1: Base(1, 4, 2, hp=1),
            2: Base(2, 0, 2, hp=1),
        }
        walls = {(2, 2): Wall(2, 2, hp=1), (2, 1): Wall(2, 1, hp=1)}
        return GameState(rows, cols, tanks, bases, walls, [], current_player=1, max_turns=6)

    @staticmethod
    def create_medium_scenario() -> "GameState":
        """Kịch bản 2: Trung gian 7x7 (HP vừa) - Thể hiện rõ đường cong bùng nổ chi phí."""
        rows, cols = 7, 7
        tanks = {
            1: Tank(1, 5, 2, (-1, 0), hp=2),
            2: Tank(2, 1, 4, (1, 0), hp=2),
        }
        bases = {
            1: Base(1, 6, 3, hp=3),
            2: Base(2, 0, 3, hp=3),
        }
        wall_coords = [(5, 3), (1, 3), (3, 2), (3, 3), (3, 4)]
        walls = {pos: Wall(pos[0], pos[1], hp=2) for pos in wall_coords}
        return GameState(rows, cols, tanks, bases, walls, [], current_player=1, max_turns=40)

    @staticmethod
    def create_benchmark_states() -> List[Tuple[str, "GameState"]]:
        """Tập nhiều trạng thái khởi đầu (Opening, Midgame, Base Siege) để đo trung bình & độ lệch chuẩn."""
        s1 = GameState.create_standard_map()

        # Trạng thái 2: Midgame giao tranh ở giữa bản đồ
        s2 = GameState.create_standard_map()
        s2.tanks[1].row, s2.tanks[1].col, s2.tanks[1].direction, s2.tanks[1].hp = 6, 3, (0, 1), 5
        s2.tanks[2].row, s2.tanks[2].col, s2.tanks[2].direction, s2.tanks[2].hp = 4, 7, (0, -1), 5
        s2.walls.pop((5, 4), None)
        s2.walls.pop((5, 6), None)

        # Trạng thái 3: Công thành bất đối xứng (tường bảo vệ Base đã sứt mẻ)
        s3 = GameState.create_standard_map()
        s3.tanks[1].row, s3.tanks[1].col, s3.tanks[1].direction, s3.tanks[1].hp = 3, 5, (-1, 0), 4
        s3.tanks[2].row, s3.tanks[2].col, s3.tanks[2].direction, s3.tanks[2].hp = 7, 5, (1, 0), 4
        if (1, 5) in s3.walls:
            s3.walls[(1, 5)].hp = 1
        if (9, 5) in s3.walls:
            s3.walls[(9, 5)].hp = 2

        # Trạng thái 4: Đạn đang bay trực diện
        s4 = GameState.create_standard_map()
        s4.tanks[1].row, s4.tanks[1].col, s4.tanks[1].direction = 6, 5, (-1, 0)
        s4.tanks[2].row, s4.tanks[2].col, s4.tanks[2].direction = 2, 5, (1, 0)
        s4.walls.pop((5, 5), None)
        s4.bullets.append(Bullet(2, 4, 5, (1, 0)))

        return [
            ("Opening (11x11)", s1),
            ("Midgame Skirmish", s2),
            ("Base Siege", s3),
            ("Direct Firefight", s4),
        ]