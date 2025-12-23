import asyncio
import json
import os
from typing import Dict, Any
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from tools import TOOL_HANDLERS, TOOLS
MCP_CONFIG_FILE = os.path.expanduser("~/.config/Agent Orchestration Engine/mcp.json")
class MCPServerManager:
    def __init__(self, debug: bool = False):
        self.active_sessions: Dict[str, Any] = {}
        self.debug_enabled = debug
    @staticmethod
    def parse_response_content(response_data):
        if isinstance(response_data, list):
            return "\n".join(MCPServerManager.parse_response_content(item) for item in response_data)
        if hasattr(response_data, "text"):
            return response_data.text
        if isinstance(response_data, dict) and "text" in response_data:
            return response_data["text"]
        return str(response_data)
    async def read_configuration_file(self, config_path: str = MCP_CONFIG_FILE) -> Dict[str, Any]:
        def read_json_file():
            with open(config_path, "r", encoding="utf-8") as config_file:
                return json.load(config_file)
        return await asyncio.to_thread(read_json_file)
    async def initialize_server_connection(
        self, server_identifier: str, server_configuration: Dict[str, Any], context_manager: AsyncExitStack
    ):
        connection_params = StdioServerParameters(
            command=server_configuration["command"],
            args=server_configuration.get("args", []),
            env=server_configuration.get("env", None),
        )
        stdio_transport, write_func = await context_manager.enter_async_context(stdio_client(connection_params))
        client_session = await context_manager.enter_async_context(ClientSession(stdio_transport, write_func))
        await client_session.initialize()
        available_tools = (await client_session.list_tools()).tools
        return server_identifier, client_session, available_tools
    def create_tool_executor(self, server_identifier, tool_identifier):
        is_debug = self.debug_enabled
        async def execute_tool(parameters):
            current_session = self.active_sessions.get(server_identifier)
            if not current_session:
                return f"[ERROR] No MCP session for server: {server_identifier}"
            try:
                execution_result = await current_session.call_tool(tool_identifier, parameters)
                if is_debug:
                    print(
                        f"[DEBUG] MCP result for {server_identifier}-{tool_identifier}: {execution_result!r}"
                    )
                result_content = getattr(execution_result, "content", execution_result)
                return MCPServerManager.parse_response_content(result_content)
            except Exception as execution_error:
                import traceback

                print(f"[ERROR] Exception in MCP tool call: {type(execution_error).__name__}: {execution_error}")
                traceback.print_exc()
                return f"[ERROR] MCP tool call failed: {type(execution_error).__name__}: {execution_error}"
        return execute_tool
    async def register_tools(self, context_manager: AsyncExitStack, debug: bool = False):
        self.debug_enabled = debug
        configuration_data = await self.read_configuration_file()
        server_definitions = configuration_data.get("mcpServers", {})
        registered_tools = []
        for server_name, server_config in server_definitions.items():
            try:
                server_name, active_session, tool_list = await self.initialize_server_connection(
                    server_name, server_config, context_manager
                )
                self.active_sessions[server_name] = active_session
                for discovered_tool in tool_list:
                    combined_tool_name = f"{server_name}-{discovered_tool.name}"
                    tool_specification = {
                        "name": combined_tool_name,
                        "description": discovered_tool.description,
                        "input_schema": discovered_tool.inputSchema,
                    }
                    registered_tools.append(tool_specification)
                    if "-" in combined_tool_name:
                        server_part, service_part = combined_tool_name.rsplit("-", 1)
                        TOOL_HANDLERS[combined_tool_name] = self.create_tool_executor(
                            server_part, service_part
                        )
            except Exception as registration_error:
                print(f"Failed to start session for {server_name}: {registration_error}")
        TOOLS.extend(registered_tools)
        if debug:
            print(f"[INFO] Loaded {len(registered_tools)} MCP tools")
            for tool_spec in registered_tools:
                print(f"Tool: {tool_spec['name']}")
                print(f"Description: {tool_spec['description']}")
                print(f"Input Schema: {tool_spec['input_schema']}")
                print("-" * 50)
        return len(registered_tools)