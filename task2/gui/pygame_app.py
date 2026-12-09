import os
import sys
import pygame

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT_DIR)

from engine.constants import Action, CELL_SIZE, HUD_WIDTH
from engine.game_state import GameState
from agents.base_agent import BaseAgent
from agents.minimax_agents import (
    MinimaxAgent,
    AlphaBetaAgent,
    HeuristicMinimaxAgent,
    HeuristicAlphaBetaAgent,
    IterativeDeepeningAgent,
)
from agents.plugin_loader import AgentPluginLoader


class HumanAgent(BaseAgent):
    """Chế độ người chơi điều khiển trực tiếp bằng bàn phím để test/demo."""

    def __init__(self, player_id: int):
        super().__init__(player_id, name="Human (Keyboard)")

    def select_action(self, state: GameState) -> Action:
        return Action.STAY  # Nhận hành động qua sự kiện phím của GUI


class SpriteBank:
    """Tự động nạp ảnh từ thư mục img/ (base, wall, tank1..4) có fallback an toàn."""

    def __init__(self, img_dir: str, cell_size: int):
        self.cell_size = cell_size
        self.base_img = None
        self.wall_img = None
        self.tank_imgs = {}
        self._load_all(img_dir)

    def _load_image(self, path: str):
        try:
            img = pygame.image.load(path).convert_alpha()
            return pygame.transform.smoothscale(img, (self.cell_size - 4, self.cell_size - 4))
        except Exception:
            return None

    def _load_all(self, img_dir: str):
        if not os.path.isdir(img_dir):
            return
        files = sorted(os.listdir(img_dir))
        tank_candidates = []
        for fn in files:
            low = fn.lower()
            if not low.endswith((".png", ".jpg", ".jpeg", ".webp")):
                continue
            full = os.path.join(img_dir, fn)
            if "base" in low and self.base_img is None:
                self.base_img = self._load_image(full)
            elif "wall" in low and self.wall_img is None:
                self.wall_img = self._load_image(full)
            elif "tank" in low:
                tank_candidates.append(full)

        if len(tank_candidates) >= 1:
            self.tank_imgs[1] = self._load_image(tank_candidates[0])
        if len(tank_candidates) >= 2:
            self.tank_imgs[2] = self._load_image(tank_candidates[1])
        elif 1 in self.tank_imgs:
            self.tank_imgs[2] = self.tank_imgs[1]

    def get_rotated_tank(self, player_id: int, direction: tuple):
        img = self.tank_imgs.get(player_id)
        if img is None:
            return None
        # Giả định sprite gốc hướng LÊN (-1, 0)
        angle_map = {(-1, 0): 0, (0, -1): 90, (1, 0): 180, (0, 1): 270}
        return pygame.transform.rotate(img, angle_map.get(direction, 0))


class TankBattleGUI:
    def __init__(self):
        pygame.init()
        self.state = GameState.create_standard_map()
        self.board_w = self.state.cols * CELL_SIZE
        self.board_h = self.state.rows * CELL_SIZE
        self.screen = pygame.display.set_mode((self.board_w + HUD_WIDTH, self.board_h))
        pygame.display.set_caption("Tank Battle AI - Adversarial Search Arena")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 15)
        self.font_bold = pygame.font.SysFont("arial", 17, bold=True)
        self.sprites = SpriteBank(os.path.join(ROOT_DIR, "img"), CELL_SIZE)

        # Đầy đủ tất cả cấu hình + Human + External Plugins
        self.agent_registry = {
            "H-AlphaBeta (d=4)": lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=4),
            "H-AlphaBeta (d=3)": lambda pid: HeuristicAlphaBetaAgent(pid, max_depth=3),
            "H-Minimax (d=3)": lambda pid: HeuristicMinimaxAgent(pid, max_depth=3),
            "IterDeepening (0.4s)": lambda pid: IterativeDeepeningAgent(pid, time_limit=0.4),
            "Pure Alpha-Beta (1.5s)": lambda pid: AlphaBetaAgent(pid, time_limit=1.5),
            "Pure Minimax (1.5s)": lambda pid: MinimaxAgent(pid, time_limit=1.5),
            "Human (Keyboard)": lambda pid: HumanAgent(pid),
        }

        external_dir = os.path.join(ROOT_DIR, "external_agents")
        for label, cls in AgentPluginLoader.discover_agents(external_dir).items():
            self.agent_registry[label] = lambda pid, c=cls: AgentPluginLoader.instantiate_agent(c, pid)

        self.agent_names = list(self.agent_registry.keys())
        self.p1_idx = 0
        self.p2_idx = 1 if len(self.agent_names) > 1 else 0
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

    def hot_swap_agent(self, player_id: int):
        """Đổi AI giữa trận mà KHÔNG reset trạng thái bàn cờ."""
        if player_id == 1:
            self.p1_idx = (self.p1_idx + 1) % len(self.agent_names)
            self.agents[1] = self.agent_registry[self.agent_names[self.p1_idx]](1)
        else:
            self.p2_idx = (self.p2_idx + 1) % len(self.agent_names)
            self.agents[2] = self.agent_registry[self.agent_names[self.p2_idx]](2)

    def apply_human_action(self, action: Action):
        if self.state.is_terminal():
            return
        pid = self.state.current_player
        if isinstance(self.agents[pid], HumanAgent):
            self.last_action_text[pid] = action.value
            self.state = self.state.apply_action(action)

    def step_ai_turn(self):
        if self.state.is_terminal():
            return
        pid = self.state.current_player
        agent = self.agents[pid]
        if isinstance(agent, HumanAgent):
            return  # Đang chờ người chơi bấm phím
        action = AgentPluginLoader.safe_select_action(agent, self.state, soft_time_limit=5.0)
        self.last_action_text[pid] = action.value
        self.state = self.state.apply_action(action)

    def _draw_hp_bar(self, x: int, y: int, w: int, hp: int, max_hp: int, color):
        bg = pygame.Rect(x, y, w, 5)
        fg = pygame.Rect(x, y, int(w * max(0, hp) / max_hp), 5)
        pygame.draw.rect(self.screen, (20, 20, 20), bg)
        pygame.draw.rect(self.screen, color, fg)

    def draw_board(self):
        self.screen.fill((22, 24, 28))

        for r in range(self.state.rows):
            for c in range(self.state.cols):
                rect = pygame.Rect(c * CELL_SIZE, r * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                pygame.draw.rect(self.screen, (36, 40, 46), rect, 1)

        # Vẽ tường
        for (r, c), wall in self.state.walls.items():
            x, y = c * CELL_SIZE + 2, r * CELL_SIZE + 2
            if self.sprites.wall_img is not None:
                self.screen.blit(self.sprites.wall_img, (x, y))
            else:
                shade = 90 + wall.hp * 45
                pygame.draw.rect(self.screen, (shade, 75, 45), (x + 1, y + 1, CELL_SIZE - 6, CELL_SIZE - 6), border_radius=4)
            self._draw_hp_bar(x + 4, y + CELL_SIZE - 10, CELL_SIZE - 12, wall.hp, 3, (230, 150, 70))

        # Vẽ Base
        base_colors = {1: (46, 160, 67), 2: (218, 54, 51)}
        for pid, base in self.state.bases.items():
            if not base.is_alive:
                continue
            x, y = base.col * CELL_SIZE + 2, base.row * CELL_SIZE + 2
            if self.sprites.base_img is not None:
                self.screen.blit(self.sprites.base_img, (x, y))
                pygame.draw.rect(self.screen, base_colors[pid], (x, y, CELL_SIZE - 4, CELL_SIZE - 4), 2, border_radius=6)
            else:
                pygame.draw.rect(self.screen, base_colors[pid], (x + 2, y + 2, CELL_SIZE - 8, CELL_SIZE - 8), border_radius=8)
            self._draw_hp_bar(x + 4, y + 2, CELL_SIZE - 12, base.hp, 9, base_colors[pid])

        # Vẽ Tank
        tank_colors = {1: (88, 166, 255), 2: (240, 136, 62)}
        for pid, tank in self.state.tanks.items():
            if not tank.is_alive:
                continue
            x, y = tank.col * CELL_SIZE + 2, tank.row * CELL_SIZE + 2
            rot_sprite = self.sprites.get_rotated_tank(pid, tank.direction)
            if rot_sprite is not None:
                self.screen.blit(rot_sprite, (x, y))
                pygame.draw.rect(self.screen, tank_colors[pid], (x, y, CELL_SIZE - 4, CELL_SIZE - 4), 2, border_radius=6)
            else:
                cx, cy = tank.col * CELL_SIZE + CELL_SIZE // 2, tank.row * CELL_SIZE + CELL_SIZE // 2
                pygame.draw.rect(self.screen, tank_colors[pid], (cx - 18, cy - 18, 36, 36), border_radius=6)
                dr, dc = tank.direction
                pygame.draw.line(self.screen, (255, 255, 255), (cx, cy), (cx + dc * 24, cy + dr * 24), 5)
            self._draw_hp_bar(x + 4, y + 2, CELL_SIZE - 12, tank.hp, 6, tank_colors[pid])

        # Vẽ đạn
        for b in self.state.bullets:
            cx, cy = b.col * CELL_SIZE + CELL_SIZE // 2, b.row * CELL_SIZE + CELL_SIZE // 2
            color = (255, 235, 59) if b.owner_id == 1 else (255, 105, 180)
            pygame.draw.circle(self.screen, color, (cx, cy), 6)

    def draw_hud(self):
        x0 = self.board_w + 16
        y = 16
        pygame.draw.rect(self.screen, (30, 33, 40), (self.board_w, 0, HUD_WIDTH, self.board_h))

        def line(text, color=(230, 235, 240), bold=False, gap=22):
            nonlocal y
            surf = (self.font_bold if bold else self.font).render(text, True, color)
            self.screen.blit(surf, (x0, y))
            y += gap

        line("TANK BATTLE AI ARENA", (255, 215, 0), bold=True, gap=28)
        line(f"Turn: {self.state.turn_count}/{self.state.max_turns} | Active: P{self.state.current_player}")

        active_is_human = isinstance(self.agents[self.state.current_player], HumanAgent)
        if self.state.is_terminal():
            winner = self.state.get_winner()
            status = f"WINNER: Player {winner}" if winner else "DRAW"
        elif active_is_human:
            status = f"WAITING HUMAN (P{self.state.current_player})"
        else:
            status = "PAUSED" if self.paused else "RUNNING"
        line(f"Status: {status}", (100, 230, 140), bold=True, gap=28)

        for pid, col in [(1, (88, 166, 255)), (2, (240, 136, 62))]:
            ag = self.agents[pid]
            st = ag.last_stats
            line(f"--- Player {pid} ---", col, bold=True)
            line(f"AI: {self.agent_names[self.p1_idx if pid == 1 else self.p2_idx][:28]}")
            line(f"Tank HP: {self.state.tanks[pid].hp}/6 | Base HP: {self.state.bases[pid].hp}/9")
            line(f"Last Move: {self.last_action_text[pid]}")
            line(f"Time: {st.execution_time*1000:.1f}ms | Nodes: {st.nodes_explored} | D:{st.max_depth_reached}", gap=26)

        line("Controls:", (200, 200, 200), bold=True)
        line("[SPACE] Play/Pause | [N] Step | [R] Reset")
        line("[1]/[2] Hot-swap P1/P2 (no reset)")
        line("Human: WASD/Arrows, [F] Fire, [X] Stay")

    def run(self):
        step_timer = 0
        running = True
        human_key_map = {
            pygame.K_w: Action.MOVE_UP,
            pygame.K_UP: Action.MOVE_UP,
            pygame.K_s: Action.MOVE_DOWN,
            pygame.K_DOWN: Action.MOVE_DOWN,
            pygame.K_a: Action.MOVE_LEFT,
            pygame.K_LEFT: Action.MOVE_LEFT,
            pygame.K_d: Action.MOVE_RIGHT,
            pygame.K_RIGHT: Action.MOVE_RIGHT,
            pygame.K_f: Action.FIRE,
            pygame.K_RETURN: Action.FIRE,
            pygame.K_x: Action.STAY,
        }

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
                        self.step_ai_turn()
                    elif event.key == pygame.K_r:
                        self.paused = True
                        self.reset_game()
                    elif event.key == pygame.K_1:
                        self.hot_swap_agent(1)
                    elif event.key == pygame.K_2:
                        self.hot_swap_agent(2)
                    elif event.key in human_key_map:
                        self.apply_human_action(human_key_map[event.key])

            if not self.paused and not self.state.is_terminal():
                if not isinstance(self.agents[self.state.current_player], HumanAgent):
                    step_timer += dt
                    if step_timer >= 200:
                        self.step_ai_turn()
                        step_timer = 0

            self.draw_board()
            self.draw_hud()
            pygame.display.flip()

        pygame.quit()


if __name__ == "__main__":
    TankBattleGUI().run()