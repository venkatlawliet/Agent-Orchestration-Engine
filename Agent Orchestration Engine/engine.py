import os
import json
from typing import Dict, List, Optional, Callable
import argparse
from halo import Halo
from dotenv import load_dotenv
import asyncio
from contextlib import AsyncExitStack
import inspect
import datetime
import importlib.metadata
from llm_client import initialize_openai_client
from tools import TOOLS, TOOL_HANDLERS, display_custom_tools
from mcp_handler import MCPServerManager
from display_manager import (
    show_reply,
    show_tool_execution,
    show_confirmation,
    show_error,
    show_info,
    PLAIN_TEXT_FORMAT,
    MARKDOWN_FORMAT,
    STARTUP_HELP_TEXT,
)
from input_handler import read_user_input
class CleanShutdown(Exception):
    pass
load_dotenv(dotenv_path=os.path.expanduser("~/.config/Agent Orchestration Engine/.env"), override=True)
load_dotenv(dotenv_path=".env", override=False)
mcp_server_manager = MCPServerManager()
def show_startup_banner():
    app_version = importlib.metadata.version("Agent Orchestration Engine")
    banner = f"""What can i do for you?"""
    print(banner)
async def execute_llm_request(llm_function, message_data):
    if inspect.iscoroutinefunction(llm_function):
        return await llm_function(message_data)
    event_loop = asyncio.get_event_loop()
    return await event_loop.run_in_executor(None, llm_function, message_data)
class ApplicationCore:
    def __init__(self, debug_mode: bool = False, safe_mode: bool = False, plain_output: bool = False):
        self.debug_mode = debug_mode
        self.safe_mode = safe_mode
        self.plain_output = plain_output
        self.interrupt_signal: asyncio.Event = asyncio.Event()
    def capture_user_message(self) -> Optional[List[Dict]]:
        terminal_input = read_user_input(self.plain_output)
        if terminal_input is None:
            return None
        current_timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        format_directive = PLAIN_TEXT_FORMAT if self.plain_output else MARKDOWN_FORMAT
        constructed_message = f"{terminal_input}\n(Current date and time: {current_timestamp})\n{format_directive}"
        return [{"type": "text", "text": constructed_message}]
    def identify_tool_type(self, tool_identifier: str) -> tuple[str, str, bool]:
        is_mcp = "-" in tool_identifier
        icon = "🔌" if is_mcp else "🛠️"
        category = "MCP" if is_mcp else "Tool"
        return category, icon, is_mcp
    def fetch_tool_description(self, tool_identifier: str) -> str:
        for tool_definition in TOOLS:
            if tool_definition.get("name") == tool_identifier:
                return tool_definition.get("description", "No description available.")
        return "No description available."
    def request_user_confirmation(self, tool_identifier: str, tool_input: Dict) -> bool:
        tool_desc = self.fetch_tool_description(tool_identifier)
        show_confirmation(
            f"\n[CONFIRMATION REQUIRED]\nTool: {tool_identifier}\nDescription: {tool_desc}\nInput: {tool_input}",
            plain_text=self.plain_output,
        )
        user_response = input("Do you want to execute this command? [y/N]: ").strip().lower()
        return user_response in {"y", "yes"}
    async def process_tool_request(self, tool_request: Dict) -> Dict:
        tool_identifier = tool_request["name"]
        tool_parameters = tool_request["input"]
        category, icon, is_mcp = self.identify_tool_type(tool_identifier)
        show_tool_execution(
            f"{icon} [Agent] Calling {category.lower()}: {tool_identifier} | Input: {tool_parameters}",
            plain_text=self.plain_output,
        )
        if self.debug_mode:
            show_info(
                f"\n[{category}: {tool_identifier}] Input: {tool_parameters}\n",
                plain_text=self.plain_output,
            )
        if self.safe_mode and not self.request_user_confirmation(tool_identifier, tool_parameters):
            return {
                "type": "tool_result",
                "tool_use_id": tool_request["id"],
                "content": [
                    {
                        "type": "text",
                        "text": f"[SKIPPED] {tool_identifier} command was not executed by user request.",
                    },
                ],
            }
        tool_executor = TOOL_HANDLERS.get(tool_identifier)
        if not tool_executor:
            show_error(f"No handler for tool: {tool_identifier}", plain_text=self.plain_output)
            raise ValueError(f"No handler for tool: {tool_identifier}")
        try:
            if inspect.iscoroutinefunction(tool_executor):
                execution_result = await tool_executor(tool_parameters)
            else:
                execution_result = tool_executor(tool_parameters)
            if self.debug_mode:
                show_info(str(execution_result), plain_text=self.plain_output)
            if isinstance(execution_result, dict):
                import json
                execution_result = json.dumps(execution_result, indent=2)
            return {
                "type": "tool_result",
                "tool_use_id": tool_request["id"],
                "content": [{"type": "text", "text": str(execution_result)}],
            }
        except Exception as error:
            error_details = f"[ERROR] {category} '{tool_identifier}' failed: {type(error).__name__}: {str(error)}"
            if self.debug_mode:
                import traceback
                error_details += f"\n\nInputs: {json.dumps(tool_parameters)}\n\n"
                error_details += f"Stack trace:\n{traceback.format_exc()}"
            show_error(error_details, plain_text=self.plain_output)
            return {
                "type": "tool_result",
                "tool_use_id": tool_request["id"],
                "content": [{"type": "text", "text": error_details}],
            }
    async def start_main_loop(self, llm_function: Callable) -> None:
        print(f"\n{STARTUP_HELP_TEXT}")
        current_message = self.capture_user_message()
        if current_message is None:
            return
        while True:
            loading_spinner = Halo(text="Processing...", spinner="dots")
            loading_spinner.start()
            try:
                self.interrupt_signal.clear()
                llm_execution_task = asyncio.create_task(execute_llm_request(llm_function, current_message))
                while not llm_execution_task.done():
                    await asyncio.sleep(0.1)
                    if self.interrupt_signal.is_set():
                        break
                if self.interrupt_signal.is_set():
                    loading_spinner.stop()
                    current_message = self.capture_user_message()
                    if current_message is None:
                        return
                    continue
                llm_response, tool_requests = llm_execution_task.result()
            except Exception as error:
                loading_spinner.stop()
                error_notification = f"[LLM Error] {type(error).__name__}: {str(error)}"
                if self.debug_mode:
                    import traceback
                    error_notification += f"\n\nLLM Error Stack trace:\n{traceback.format_exc()}"
                show_error(error_notification, plain_text=self.plain_output)
                current_message = self.capture_user_message()
                if current_message is None:
                    return
                continue
            finally:
                loading_spinner.stop()
            show_reply(f"Agent: {llm_response}", plain_text=self.plain_output)
            if tool_requests:
                collected_results = []
                for individual_request in tool_requests:
                    self.interrupt_signal.clear()
                    try:
                        tool_execution_task = asyncio.create_task(self.process_tool_request(individual_request))
                        while not tool_execution_task.done():
                            await asyncio.sleep(0.1)
                            if self.interrupt_signal.is_set():
                                tool_execution_task.cancel()
                                break
                        if self.interrupt_signal.is_set():
                            break
                        task_result = await tool_execution_task
                        collected_results.append(task_result)
                    except asyncio.CancelledError:
                        if self.debug_mode:
                            category, _, _ = self.identify_tool_type(individual_request["name"])
                            show_info(
                                f"{category} '{individual_request['name']}' was cancelled",
                                plain_text=self.plain_output,
                            )
                        break
                    except asyncio.InvalidStateError as state_error:
                        category, _, _ = self.identify_tool_type(individual_request["name"])
                        error_notification = f"[Asyncio Error] {category} '{individual_request['name']}' encountered an invalid state: {str(state_error)}"
                        if self.debug_mode:
                            import traceback
                            error_notification += f"\n\nAsyncio Error Details:\n{traceback.format_exc()}"
                        show_error(error_notification, plain_text=self.plain_output)
                        collected_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": individual_request["id"],
                                "content": [{"type": "text", "text": error_notification}],
                            }
                        )
                    except Exception as general_error:
                        category, _, _ = self.identify_tool_type(individual_request["name"])
                        error_classification = type(general_error).__name__
                        error_notification = f"[Execution Error] Failed to process {category.lower()} '{individual_request['name']}': {error_classification}: {str(general_error)}"

                        if hasattr(general_error, "exceptions") and hasattr(general_error, "__cause__"):
                            error_notification += f"\nException Group Details:"
                            if hasattr(general_error, "exceptions"):
                                for idx, sub_error in enumerate(general_error.exceptions, 1):
                                    error_notification += f"\n  {idx}. {type(sub_error).__name__}: {str(sub_error)}"
                        if self.debug_mode:
                            import traceback
                            error_notification += f"\n\nFull Stack Trace:\n{traceback.format_exc()}"
                            error_notification += f"\n\n{category} Input: {json.dumps(individual_request.get('input', {}), indent=2)}"
                            error_notification += f"\n\n{category} ID: {individual_request.get('id', 'unknown')}"
                        show_error(error_notification, plain_text=self.plain_output)
                        collected_results.append(
                            {
                                "type": "tool_result",
                                "tool_use_id": individual_request["id"],
                                "content": [{"type": "text", "text": error_notification}],
                            }
                        )
                if self.interrupt_signal.is_set():
                    current_message = self.capture_user_message()
                    if current_message is None:
                        return
                    continue
                current_message = collected_results
            else:
                current_message = self.capture_user_message()
                if current_message is None:
                    return
def setup_llm_client() -> Callable:
    openai_api_key = os.getenv("OPENAI_API_KEY")
    openai_model_name = os.getenv("OPENAI_MODEL", "gpt-4o")
    model_temperature = float(os.getenv("AI_TEMPERATURE", 0.7))
    print(f"[Config] MODEL={openai_model_name}")
    print(f"[Config] TEMPERATURE={model_temperature}")
    print(f"[Config] API_KEY={'✓' if openai_api_key else '✗'}")
    if not openai_api_key:
        raise EnvironmentError(
            "OPENAI_API_KEY is not set. Please configure your API key in env"
        )
    print(f"[Provider] Using: OpenAI {openai_model_name}")
    return initialize_openai_client(openai_model_name, openai_api_key, model_temperature)
async def run_application() -> None:
    try:
        show_startup_banner()
        display_custom_tools()
        async with AsyncExitStack() as context_manager:
            argument_parser = argparse.ArgumentParser(description="AI Assistant CLI")
            argument_parser.add_argument("--debug", action="store_true", help="Show tool input/output")
            argument_parser.add_argument("--safe", action="store_true", help="Require confirmation before executing tools")
            argument_parser.add_argument("--simple-text", "-s", action="store_true", help="Use plain text output instead of Rich formatting")
            parsed_args = argument_parser.parse_args()
            mcp_loading_spinner = Halo(text="🔌 Loading MCP servers...", spinner="dots")
            mcp_loading_spinner.start()
            try:
                loaded_mcp_count = await mcp_server_manager.register_tools(context_manager, debug=parsed_args.debug)
                mcp_loading_spinner.stop()
                if loaded_mcp_count > 0:
                    print(f"[MCP] Loaded {loaded_mcp_count} MCP tool(s)")
                else:
                    print("ℹ[MCP] No MCP tools configured")
            except Exception as mcp_error:
                mcp_loading_spinner.stop()
                error_notification = f"[MCP Error] Failed to load MCP servers: {type(mcp_error).__name__}: {str(mcp_error)}"
                if parsed_args.debug:
                    import traceback
                    error_notification += f"\n\nMCP Error Stack trace:\n{traceback.format_exc()}"
                print(error_notification)
                print("Continuing without MCP servers...")
            event_loop = asyncio.get_event_loop()
            application_instance = ApplicationCore(
                debug_mode=parsed_args.debug, 
                safe_mode=parsed_args.safe, 
                plain_output=parsed_args.simple_text
            )
            def handle_interrupt_signal(signum, frame):
                print("\n[Interrupted] Returning to prompt. (Press CTRL+D to quit)")
                event_loop.call_soon_threadsafe(application_instance.interrupt_signal.set)
            import signal
            signal.signal(signal.SIGINT, handle_interrupt_signal)
            await application_instance.start_main_loop(setup_llm_client())
        print("\nsession out")
    except CleanShutdown:
        print("\nsession out")
    except asyncio.CancelledError:
        print("\nOperation cancelled")
    except Exception as critical_error:
        error_classification = type(critical_error).__name__
        error_notification = f"\n[Application Error] {error_classification}: {str(critical_error)}"
        if hasattr(critical_error, "exceptions"):
            error_notification += f"\n\nException Group Details:"
            for idx, sub_error in enumerate(critical_error.exceptions, 1):
                error_notification += f"\n  {idx}. {type(sub_error).__name__}: {str(sub_error)}"
        import traceback
        error_notification += f"\n\nStack Trace:\n{traceback.format_exc()}"
        print(error_notification)
        raise
def main() -> None:
    try:
        asyncio.run(run_application())
    except CleanShutdown:
        print("\nsession out")
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.!")
    except Exception as fatal_error:
        error_classification = type(fatal_error).__name__
        error_notification = f"\n[Critical Error] {error_classification}: {str(fatal_error)}"
        if hasattr(fatal_error, "exceptions"):
            error_notification += f"\n\nException Group Details:"
            for idx, sub_error in enumerate(fatal_error.exceptions, 1):
                error_notification += f"\n  {idx}. {type(sub_error).__name__}: {str(sub_error)}"
        import traceback
        error_notification += f"\n\nStack Trace:\n{traceback.format_exc()}"
        error_notification += f"\n\nIf this error persists, please run with --debug for more information."
        print(error_notification)
if __name__ == "__main__":
    main()