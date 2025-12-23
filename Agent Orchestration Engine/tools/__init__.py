import importlib.util
import sys
from pathlib import Path
BUILTIN_TOOLS_DIRECTORY = Path(__file__).parent
USER_TOOLS_DIRECTORY = Path.home() / ".config/Agent Orchestration Engine/tools"
TOOLS = []
TOOL_HANDLERS = {}
CUSTOM_TOOLS = []
def scan_and_load_tools(directory_path, is_custom_tool=False):
    if not directory_path.exists() or not directory_path.is_dir():
        return []
    discovered_tools = []
    for file_path in directory_path.iterdir():
        if file_path.suffix != ".py" or not file_path.is_file():
            continue
        if file_path.name == "__init__.py":
            continue
        module_spec = importlib.util.spec_from_file_location(file_path.stem, str(file_path))
        tool_module = importlib.util.module_from_spec(module_spec)
        try:
            module_spec.loader.exec_module(tool_module)
        except Exception as load_error:
            print(f"[Agent Orchestration Engine] Failed to import {file_path}: {load_error}", file=sys.stderr)
            continue
        if hasattr(tool_module, "tool_definition") and hasattr(tool_module, "handle_call"):
            tool_metadata = {
                "definition": tool_module.tool_definition,
                "handler": tool_module.handle_call,
                "file_name": file_path.name,
                "is_custom": is_custom_tool,
            }
            discovered_tools.append(tool_metadata)
    return discovered_tools
def display_custom_tools():
    if not CUSTOM_TOOLS:
        return
    print(
        f"\n[Custom Tools] Loaded {len(CUSTOM_TOOLS)} custom tool(s) from ~/.config/Agent Orchestration Engine/tools:"
    )
    for tool_entry in CUSTOM_TOOLS:
        tool_specification = tool_entry["definition"]
        tool_description = tool_specification.get("description", "No description")
        if len(tool_description) > 60:
            tool_description = tool_description[:57] + "..."
        print(f"  • {tool_specification['name']} ({tool_entry['file_name']}) - {tool_description}")
builtin_tool_list = scan_and_load_tools(BUILTIN_TOOLS_DIRECTORY, is_custom_tool=False)
custom_tool_list = scan_and_load_tools(USER_TOOLS_DIRECTORY, is_custom_tool=True)
CUSTOM_TOOLS = custom_tool_list.copy()
combined_tools = builtin_tool_list + custom_tool_list
for tool_metadata in combined_tools:
    tool_specification = tool_metadata["definition"]
    tool_handler = tool_metadata["handler"]
    TOOLS.append(tool_specification)
    TOOL_HANDLERS[tool_specification["name"]] = tool_handler