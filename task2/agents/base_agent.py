from abc import ABC, abstractmethod
from dataclasses import dataclass
from engine.constants import Action
from engine.game_state import GameState


@dataclass
class SearchStats:
    execution_time: float = 0.0
    nodes_explored: int = 0
    max_depth_reached: int = 0
    pruned_branches: int = 0
    tt_hits: int = 0
    timed_out: bool = False


class BaseAgent(ABC):
    """
    Lớp cơ sở trừu tượng (Abstract Base Class).
    Mọi thuật toán của nhóm hoặc nhóm khác chỉ cần kế thừa BaseAgent
    và cài đặt hàm select_action(state) để thi đấu trong cùng môi trường.
    """

    def __init__(self, player_id: int, name: str = "BaseAgent"):
        self.player_id = player_id
        self.name = name
        self.last_stats = SearchStats()

    @abstractmethod
    def select_action(self, state: GameState) -> Action:
        """Nhận vào trạng thái hiện tại và trả về 1 trong 6 Action hợp lệ."""
        pass