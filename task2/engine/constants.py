from enum import Enum

class Action(Enum):
    MOVE_UP = "MOVE_UP"
    MOVE_DOWN = "MOVE_DOWN"
    MOVE_LEFT = "MOVE_LEFT"
    MOVE_RIGHT = "MOVE_RIGHT"
    FIRE = "FIRE"
    STAY = "STAY"

ALL_ACTIONS = (
    Action.MOVE_UP,
    Action.MOVE_DOWN,
    Action.MOVE_LEFT,
    Action.MOVE_RIGHT,
    Action.FIRE,
    Action.STAY,
)

# Vector hướng (dr, dc)
DIR_VECTORS = {
    Action.MOVE_UP: (-1, 0),
    Action.MOVE_DOWN: (1, 0),
    Action.MOVE_LEFT: (0, -1),
    Action.MOVE_RIGHT: (0, 1),
}

# Thông số chuẩn theo đề bài
TANK_INITIAL_HP = 6
BASE_INITIAL_HP = 9
WALL_INITIAL_HP = 3
DAMAGE_PER_HIT = 1
BULLET_SPEED = 3

# Giá trị Utility cho trạng thái kết thúc
WIN_UTILITY = 100_000.0
LOSS_UTILITY = -100_000.0
DRAW_UTILITY = 0.0

# Kích thước bản đồ mặc định & màu sắc PyGame
DEFAULT_ROWS = 11
DEFAULT_COLS = 11
CELL_SIZE = 56
HUD_WIDTH = 340