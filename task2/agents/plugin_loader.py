import importlib.util
import inspect
import os
import time
from typing import Dict, Type
from engine.constants import Action, ALL_ACTIONS
from engine.game_state import GameState
from agents.base_agent import BaseAgent


class AgentPluginLoader:
    """Nạp động an toàn các thuật toán của nhóm khác từ thư mục external_agents/."""

    @staticmethod
    def discover_agents(directory: str = "external_agents") -> Dict[str, Type[BaseAgent]]:
        discovered: Dict[str, Type[BaseAgent]] = {}
        if not os.path.isdir(directory):
            return discovered

        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".py") or filename.startswith("_"):
                continue
            filepath = os.path.join(directory, filename)
            module_name = f"external_plugin_{filename[:-3]}"
            spec = importlib.util.spec_from_file_location(module_name, filepath)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(module)
                for _, obj in inspect.getmembers(module, inspect.isclass):
                    # Chỉ lấy class định nghĩa TRỰC TIẾP trong file ngoài và không phải abstract
                    if (
                        obj.__module__ == module.__name__
                        and issubclass(obj, BaseAgent)
                        and obj is not BaseAgent
                        and not inspect.isabstract(obj)
                    ):
                        label = f"[External] {obj.__name__}"
                        discovered[label] = obj
            except Exception as exc:
                print(f"[PluginLoader] Không thể nạp {filename}: {exc}")

        return discovered

    @staticmethod
    def instantiate_agent(agent_cls: Type[BaseAgent], player_id: int) -> BaseAgent:
        """Khởi tạo linh hoạt kể cả khi __init__ của nhóm khác khác chữ ký mặc định."""
        sig = inspect.signature(agent_cls.__init__)
        params = [
            p for name, p in sig.parameters.items()
            if name != "self" and p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
        ]
        if len(params) == 0:
            agent = agent_cls()
            agent.player_id = player_id
            return agent
        if "player_id" in sig.parameters:
            return agent_cls(player_id=player_id)
        return agent_cls(player_id)

    @staticmethod
    def safe_select_action(agent: BaseAgent, state: GameState, soft_time_limit: float = 5.0) -> Action:
        """Truyền bản clone để cô lập state thật, kiểm tra hợp lệ và tránh crash."""
        start = time.perf_counter()
        try:
            action = agent.select_action(state.clone())
        except Exception as exc:
            print(f"[SafeRunner] Agent '{agent.name}' gặp lỗi: {exc}. Fallback về STAY.")
            return Action.STAY

        elapsed = time.perf_counter() - start
        if elapsed > soft_time_limit:
            print(f"[SafeRunner] Cảnh báo: '{agent.name}' mất {elapsed:.2f}s (> {soft_time_limit}s).")

        if action not in ALL_ACTIONS:
            print(f"[SafeRunner] Hành động không hợp lệ ({action}) từ '{agent.name}'. Fallback về STAY.")
            return Action.STAY
        return action