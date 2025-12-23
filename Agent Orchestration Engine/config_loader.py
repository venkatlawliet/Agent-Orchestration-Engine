import os
import importlib.resources
def load_system_instructions() -> str:
    user_config_path = os.path.expanduser("~/.config/Agent Orchestration Engine/system_instructions.txt")
    if os.path.exists(user_config_path):
        with open(user_config_path, "r", encoding="utf-8") as instruction_file:
            return instruction_file.read()
    try:
        with (
            importlib.resources.files("Agent Orchestration Engine")
            .joinpath("system_instructions.txt")
            .open("r", encoding="utf-8") as instruction_file
        ):
            return instruction_file.read()
    except FileNotFoundError:
        raise FileNotFoundError(
            "system_instructions.txt not found in package or config directory."
        )