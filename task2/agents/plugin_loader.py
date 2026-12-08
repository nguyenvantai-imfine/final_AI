import importlib.util
import inspect
import os
from typing import Dict, Type
from agents.base_agent import BaseAgent


class AgentPluginLoader:
    """
    Tự động quét thư mục `external_agents/` và nạp động (dynamic import)
    mọi lớp kế thừa BaseAgent do các nhóm sinh viên khác phát triển.
    """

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
                    if issubclass(obj, BaseAgent) and obj is not BaseAgent:
                        label = f"[External] {obj.__name__}"
                        discovered[label] = obj
            except Exception as exc:
                print(f"[PluginLoader] Không thể nạp {filename}: {exc}")

        return discovered