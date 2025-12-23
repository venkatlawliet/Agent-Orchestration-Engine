import os
import json
from rich.console import Console
from rich.markdown import Markdown
from rich.theme import Theme
from typing import Optional, Dict
PLAIN_TEXT_FORMAT = "(Format your answer as plain ASCII text, optimized for CLI readability. Do not use markdown or special formatting.)"
MARKDOWN_FORMAT = "(Format your answer using markdown syntax. Use markdown features for clarity and readability in a terminal that supports markdown rendering.)"
STARTUP_HELP_TEXT = "[Agent Orchestration Engine] Press CTRL+C to interrupt and return to prompt. Press CTRL+D or type 'exit'/'quit' to quit.\n"
DEFAULT_THEME = {
    "agent.reply": "bold cyan",
    "agent.tool": "bold magenta",
    "agent.confirm": "bold yellow",
    "agent.error": "bold red",
    "agent.info": "dim white",
}
THEME_CONFIG_PATH = os.path.expanduser("~/.config/Agent Orchestration Engine/theme.json")
def read_theme_file(theme_path: str = THEME_CONFIG_PATH) -> Dict[str, str]:
    try:
        with open(theme_path, "r") as theme_file:
            theme_data = json.load(theme_file)
        if not isinstance(theme_data, dict):
            raise ValueError("Theme JSON must be a dict of style names to style strings.")
        return theme_data
    except Exception:
        return DEFAULT_THEME
def load_display_theme() -> Theme:
    theme_configuration = read_theme_file()
    return Theme(theme_configuration)
terminal_console = Console(theme=load_display_theme())
def render_message(message_text: str, display_style: Optional[str] = None, plain_text: bool = False) -> None:
    if plain_text or display_style is None:
        print(message_text)
    else:
        terminal_console.print(message_text, style=display_style)
def show_reply(message_text: str, plain_text: bool = False) -> None:
    if plain_text:
        print(message_text)
    else:
        terminal_console.print(Markdown(message_text), style="agent.reply")
def show_tool_execution(message_text: str, plain_text: bool = False) -> None:
    render_message(message_text, display_style="agent.tool", plain_text=plain_text)
def show_confirmation(message_text: str, plain_text: bool = False) -> None:
    render_message(message_text, display_style="agent.confirm", plain_text=plain_text)
def show_error(message_text: str, plain_text: bool = False) -> None:
    render_message(message_text, display_style="agent.error", plain_text=plain_text)
def show_info(message_text: str, plain_text: bool = False) -> None:
    render_message(message_text, display_style="agent.info", plain_text=plain_text)