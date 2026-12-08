import os
import sys
import pygame

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from engine.constants import (
    CELL_SIZE,
    HUD_WIDTH,
    TANK_INITIAL_HP,
    BASE_INITIAL_HP,
    WALL_INITIAL_HP,
)
from engine.game_state import GameState
from agents.minimax_agents import (
    HeuristicMinimaxAgent,
    HeuristicAlphaBetaAgent,
)
from agents.plugin_loader import AgentPluginLoader


class SpriteManager:
    """Quản lý nạp, scale, xoay và fallback sprite từ thư mục img/."""

    IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
    DIRECTION_ANGLES = {
        (-1, 0): 0,     # UP (mặc định của sprite gốc)
        (0, -1): 90,    # LEFT
        (1, 0): 180,    # DOWN
        (0, 1): -90,    # RIGHT
    }

    def __init__(self, img_dir: str, cell_size: int):
        self.img_dir = img_dir
        self.cell_size = cell_size
        self.mapped_files = {
            "base": None,
            "wall": None,
            "tanks": [],
        }
        self.base_sprite = None
        self.wall_sprite = None
        self.tank_skins = []  # Danh sách dict {direction: Surface} cho từng mẫu tank
        self.directional_tank_sprites = {}  # Dùng nếu bộ ảnh là 4 hướng (up/down/left/right)
        self._wall_damage_cache = {}
        self._load_all()

    def _discover_files(self):
        if not os.path.isdir(self.img_dir):
            return None, None, []

        entries = sorted(os.listdir(self.img_dir))
        base_file = None
        wall_file = None
        tank_files = []

        for name in entries:
            full_path = os.path.join(self.img_dir, name)
            if not os.path.isfile(full_path):
                continue
            stem, ext = os.path.splitext(name.lower())
            if ext not in self.IMAGE_EXTENSIONS:
                continue
            if stem == "base" and base_file is None:
                base_file = name
            elif stem == "wall" and wall_file is None:
                wall_file = name
            elif stem.startswith("tank"):
                tank_files.append(name)

        return base_file, wall_file, tank_files

    def _load_scaled(self, filename: str):
        if not filename:
            return None
        path = os.path.join(self.img_dir, filename)
        try:
            image = pygame.image.load(path).convert_alpha()
            return pygame.transform.smoothscale(image, (self.cell_size, self.cell_size))
        except (pygame.error, OSError):
            return None

    def _load_all(self):
        base_file, wall_file, tank_files = self._discover_files()

        self.mapped_files["base"] = base_file
        self.mapped_files["wall"] = wall_file
        self.mapped_files["tanks"] = list(tank_files)

        self.base_sprite = self._load_scaled(base_file)
        self.wall_sprite = self._load_scaled(wall_file)

        # Kiểm tra xem các file tank có phải 4 hướng riêng biệt hay là các mẫu xe tăng khác nhau
        dir_keywords = {
            "up": (-1, 0),
            "down": (1, 0),
            "left": (0, -1),
            "right": (0, 1),
        }
        dir_matched = {}
        for fname in tank_files:
            stem = os.path.splitext(fname.lower())[0]
            for kw, vec in dir_keywords.items():
                if kw in stem:
                    dir_matched[vec] = fname
                    break

        if len(dir_matched) == 4:
            for vec, fname in dir_matched.items():
                surf = self._load_scaled(fname)
                if surf is not None:
                    self.directional_tank_sprites[vec] = surf
        else:
            for fname in tank_files:
                base_surf = self._load_scaled(fname)
                if base_surf is None:
                    continue
                rotated_variants = {
                    direction: pygame.transform.rotate(base_surf, angle)
                    for direction, angle in self.DIRECTION_ANGLES.items()
                }
                self.tank_skins.append(rotated_variants)

    def get_tank_sprite(self, skin_idx: int, direction: tuple):
        if self.directional_tank_sprites:
            return self.directional_tank_sprites.get(direction)
        if not self.tank_skins:
            return None
        skin = self.tank_skins[skin_idx % len(self.tank_skins)]
        return skin.get(direction) or skin.get((-1, 0))

    def get_wall_sprite(self, hp: int, max_hp: int):
        if self.wall_sprite is None:
            return None
        clamped_hp = max(1, min(hp, max_hp))
        if clamped_hp == max_hp:
            return self.wall_sprite
        if clamped_hp not in self._wall_damage_cache:
            # Giảm độ sáng tỷ lệ theo HP còn lại để thể hiện tường bị hư hại
            ratio = clamped_hp / max_hp
            brightness = int(125 + 130 * ratio)
            darkened = self.wall_sprite.copy()
            darkened.fill((brightness, brightness, brightness, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self._wall_damage_cache[clamped_hp] = darkened
        return self._wall_damage_cache[clamped_hp]


class TankBattleGUI:
    """Giao diện PyGame vận hành Tank Battle và cho phép đổi/ghép AI của các nhóm khác."""

    TEAM_COLORS = {
        1: (88, 166, 255),
        2: (240, 136, 62),
    }

    def __init__(self):
        pygame.init()
        self.state = GameState.create_standard_map()
        self.board_w = self.state.cols * CELL_SIZE
        self.board_h = self.state.rows * CELL_SIZE
        self.screen = pygame.display.set_mode((self.board_w + HUD_WIDTH, self.board_h))
        pygame.display.set_caption("Tank Battle AI - Adversarial Search")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 16)
        self.font_bold = pygame.font.SysFont("arial", 18, bold=True)

        img_dir = os.path.join(PROJECT_ROOT, "img")
        self.sprites = SpriteManager(img_dir, CELL_SIZE)
        num_skins = len(self.sprites.tank_skins)
        self.skin_indices = {
            1: 1 if num_skins > 1 else 0,  # Mặc định P1: tank2 (xanh lá)
            2: 2 if num_skins > 2 else (1 if num_skins > 1 else 0),  # Mặc định P2: tank3 (đỏ)
        }

        # Đăng ký các thuật toán có sẵn + tự động nạp plugin từ thư mục external_agents/
        self.agent_registry = {
            "Heuristic Alpha-Beta (d=4)": lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=4),
            "Heuristic Alpha-Beta (d=3)": lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=3),
            "Heuristic Minimax (d=3)": lambda pid: HeuristicMinimaxAgent(pid, max_depth=3),
        }
        external_classes = AgentPluginLoader.discover_agents("external_agents")
        for label, cls in external_classes.items():
            self.agent_registry[label] = lambda pid, c=cls: c(pid)

        self.agent_names = list(self.agent_registry.keys())
        self.p1_idx = 0
        self.p2_idx = min(1, len(self.agent_names) - 1)
        self.agents = {}
        self.paused = True
        self.last_action_text = {1: "-", 2: "-"}
        self.reset_game()

    def reset_game(self):
        self.state = GameState.create_standard_map()
        self.agents = {
            1: self.agent_registry[self.agent_names[self.p1_idx]](1),
            2: self.agent_registry[self.agent_names[self.p2_idx]](2),
        }
        self.last_action_text = {1: "-", 2: "-"}

    def step_turn(self):
        if self.state.is_terminal():
            return
        pid = self.state.current_player
        agent = self.agents[pid]
        action = agent.select_action(self.state)
        self.last_action_text[pid] = action.value
        self.state = self.state.apply_action(action)

    def _draw_hp_bar(self, x: int, y: int, width: int, height: int, hp: int, max_hp: int, border_color=(55, 62, 72)):
        ratio = max(0.0, min(1.0, hp / max_hp)) if max_hp > 0 else 0.0
        bg_rect = pygame.Rect(x, y, width, height)
        pygame.draw.rect(self.screen, (18, 20, 24), bg_rect, border_radius=2)

        if ratio > 0.55:
            fill_color = (72, 199, 116)
        elif ratio > 0.25:
            fill_color = (245, 190, 65)
        else:
            fill_color = (235, 87, 87)

        fill_w = max(2, int((width - 2) * ratio)) if ratio > 0 else 0
        if fill_w > 0:
            fill_rect = pygame.Rect(x + 1, y + 1, fill_w, max(1, height - 2))
            pygame.draw.rect(self.screen, fill_color, fill_rect, border_radius=1)

        pygame.draw.rect(self.screen, border_color, bg_rect, 1, border_radius=2)

    def _draw_wall_cracks(self, cell_x: int, cell_y: int, hp: int, max_hp: int):
        if hp >= max_hp:
            return
        crack_color = (25, 25, 28)
        s = CELL_SIZE
        # Vết nứt cấp 1
        pygame.draw.lines(
            self.screen,
            crack_color,
            False,
            [(cell_x + int(s * 0.22), cell_y + int(s * 0.18)),
             (cell_x + int(s * 0.42), cell_y + int(s * 0.44)),
             (cell_x + int(s * 0.34), cell_y + int(s * 0.68))],
            2,
        )
        # Vết nứt cấp 2 khi tường sắp vỡ
        if hp <= 1:
            pygame.draw.lines(
                self.screen,
                crack_color,
                False,
                [(cell_x + int(s * 0.76), cell_y + int(s * 0.24)),
                 (cell_x + int(s * 0.54), cell_y + int(s * 0.52)),
                 (cell_x + int(s * 0.68), cell_y + int(s * 0.80))],
                2,
            )

    def draw_board(self):
        self.screen.fill((26, 30, 36))

        # Lưới bản đồ dịu mắt với ô xen kẽ nhẹ
        for r in range(self.state.rows):
            for c in range(self.state.cols):
                rect = pygame.Rect(c * CELL_SIZE, r * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                tile_color = (28, 33, 40) if (r + c) % 2 == 0 else (31, 36, 44)
                pygame.draw.rect(self.screen, tile_color, rect)
                pygame.draw.rect(self.screen, (42, 48, 58), rect, 1)

        bar_w = CELL_SIZE - 10
        bar_h = 5

        # Vẽ tường (sprite + làm tối & vết nứt khi mất HP + thanh máu nhỏ)
        for (r, c), wall in self.state.walls.items():
            x = c * CELL_SIZE
            y = r * CELL_SIZE
            wall_surf = self.sprites.get_wall_sprite(wall.hp, WALL_INITIAL_HP)
            if wall_surf is not None:
                self.screen.blit(wall_surf, (x, y))
                self._draw_wall_cracks(x, y, wall.hp, WALL_INITIAL_HP)
            else:
                rect = pygame.Rect(x + 3, y + 3, CELL_SIZE - 6, CELL_SIZE - 6)
                shade = 90 + wall.hp * 45
                pygame.draw.rect(self.screen, (shade, 75, 45), rect, border_radius=4)

            if wall.hp < WALL_INITIAL_HP:
                self._draw_hp_bar(x + 5, y + CELL_SIZE - bar_h - 3, bar_w, bar_h, wall.hp, WALL_INITIAL_HP)

        # Vẽ căn cứ (Base)
        base_colors = {1: (46, 160, 67), 2: (218, 54, 51)}
        for pid, base in self.state.bases.items():
            if not base.is_alive:
                continue
            x = base.col * CELL_SIZE
            y = base.row * CELL_SIZE
            team_col = self.TEAM_COLORS[pid]

            if self.sprites.base_sprite is not None:
                self.screen.blit(self.sprites.base_sprite, (x, y))
                # Viền màu đội mỏng để phân biệt Base P1 và P2
                pygame.draw.rect(self.screen, team_col, (x + 1, y + 1, CELL_SIZE - 2, CELL_SIZE - 2), 2, border_radius=6)
            else:
                rect = pygame.Rect(x + 4, y + 4, CELL_SIZE - 8, CELL_SIZE - 8)
                pygame.draw.rect(self.screen, base_colors[pid], rect, border_radius=8)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 2, border_radius=8)

            self._draw_hp_bar(x + 5, y + 3, bar_w, bar_h + 1, base.hp, BASE_INITIAL_HP, border_color=team_col)

        # Vẽ xe tăng theo hướng quay + thanh máu gọn phía trên
        for pid, tank in self.state.tanks.items():
            if not tank.is_alive:
                continue
            x = tank.col * CELL_SIZE
            y = tank.row * CELL_SIZE
            team_col = self.TEAM_COLORS[pid]
            tank_surf = self.sprites.get_tank_sprite(self.skin_indices[pid], tank.direction)

            if tank_surf is not None:
                # Vẽ điểm nhấn màu đội nhẹ ở góc dưới để luôn phân biệt P1 / P2
                pygame.draw.rect(self.screen, team_col, (x + 2, y + CELL_SIZE - 4, CELL_SIZE - 4, 2), border_radius=1)
                self.screen.blit(tank_surf, (x, y))
            else:
                cx = x + CELL_SIZE // 2
                cy = y + CELL_SIZE // 2
                body = pygame.Rect(cx - 18, cy - 18, 36, 36)
                pygame.draw.rect(self.screen, team_col, body, border_radius=6)
                dr, dc = tank.direction
                pygame.draw.line(self.screen, (255, 255, 255), (cx, cy), (cx + dc * 24, cy + dr * 24), 5)

            self._draw_hp_bar(x + 5, y + 2, bar_w, bar_h + 1, tank.hp, TANK_INITIAL_HP, border_color=team_col)

        # Vẽ đạn đồng bộ với đồ họa mới (hào quang + lõi sáng theo hướng bay)
        for b in self.state.bullets:
            cx = b.col * CELL_SIZE + CELL_SIZE // 2
            cy = b.row * CELL_SIZE + CELL_SIZE // 2
            dr, dc = b.direction
            glow_col = (80, 210, 255) if b.owner_id == 1 else (255, 110, 90)
            core_col = (255, 248, 180) if b.owner_id == 1 else (255, 220, 200)

            pygame.draw.circle(self.screen, glow_col, (cx, cy), 7)
            if dr != 0 or dc != 0:
                start_pos = (cx - dc * 5, cy - dr * 5)
                end_pos = (cx + dc * 6, cy + dr * 6)
                pygame.draw.line(self.screen, core_col, start_pos, end_pos, 5)
            pygame.draw.circle(self.screen, core_col, (cx, cy), 4)

    def draw_hud(self):
        x0 = self.board_w + 16
        y = 18
        pygame.draw.rect(self.screen, (30, 33, 40), (self.board_w, 0, HUD_WIDTH, self.board_h))

        def line(text, color=(230, 235, 240), bold=False, gap=24):
            nonlocal y
            surf = (self.font_bold if bold else self.font).render(text, True, color)
            self.screen.blit(surf, (x0, y))
            y += gap

        line("TANK BATTLE AI ARENA", (255, 215, 0), bold=True, gap=30)
        line(f"Turn: {self.state.turn_count} | Active: P{self.state.current_player}")
        status = "PAUSED" if self.paused else "RUNNING"
        if self.state.is_terminal():
            winner = self.state.get_winner()
            status = f"WINNER: Player {winner}" if winner else "DRAW"
        line(f"Status: {status}", (100, 230, 140), bold=True, gap=30)

        for pid, col in [(1, (88, 166, 255)), (2, (240, 136, 62))]:
            ag = self.agents[pid]
            st = ag.last_stats
            line(f"--- Player {pid} ---", col, bold=True)
            line(f"AI: {self.agent_names[self.p1_idx if pid == 1 else self.p2_idx][:28]}")
            line(f"Tank HP: {self.state.tanks[pid].hp} | Base HP: {self.state.bases[pid].hp}")
            line(f"Last Move: {self.last_action_text[pid]}")
            line(f"Time: {st.execution_time*1000:.1f} ms | Nodes: {st.nodes_explored}", gap=28)

        line("Controls:", (200, 200, 200), bold=True)
        line("[SPACE] Play / Pause")
        line("[N] Step 1 turn")
        line("[R] Reset match")
        line("[1] Switch P1 Agent")
        line("[2] Switch P2 Agent")
        if len(self.sprites.tank_skins) > 1:
            line("[Q] / [E] Switch P1 / P2 Skin")

    def run(self):
        step_timer = 0
        running = True
        while running:
            dt = self.clock.tick(30)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE:
                        self.paused = not self.paused
                    elif event.key == pygame.K_n:
                        self.paused = True
                        self.step_turn()
                    elif event.key == pygame.K_r:
                        self.paused = True
                        self.reset_game()
                    elif event.key == pygame.K_1:
                        self.p1_idx = (self.p1_idx + 1) % len(self.agent_names)
                        self.reset_game()
                    elif event.key == pygame.K_2:
                        self.p2_idx = (self.p2_idx + 1) % len(self.agent_names)
                        self.reset_game()
                    elif event.key == pygame.K_q and self.sprites.tank_skins:
                        self.skin_indices[1] = (self.skin_indices[1] + 1) % len(self.sprites.tank_skins)
                    elif event.key == pygame.K_e and self.sprites.tank_skins:
                        self.skin_indices[2] = (self.skin_indices[2] + 1) % len(self.sprites.tank_skins)

            if not self.paused and not self.state.is_terminal():
                step_timer += dt
                if step_timer >= 250:  # 4 lượt/giây để dễ quan sát trực quan
                    self.step_turn()
                    step_timer = 0

            self.draw_board()
            self.draw_hud()
            pygame.display.flip()

        pygame.quit()


if __name__ == "__main__":
    TankBattleGUI().run()