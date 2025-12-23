import openai
import json
from tools import TOOLS
from config_loader import load_system_instructions
def initialize_openai_client(model_name: str, api_key: str, model_temperature: float):
    openai_client = openai.OpenAI(api_key=api_key)
    conversation_history = []
    MAX_HISTORY_MESSAGES = 20
    print(f"Using OpenAI model: {model_name} (temperature: {model_temperature})")
    def trim_conversation_history():
        nonlocal conversation_history
        if len(conversation_history) > MAX_HISTORY_MESSAGES:
            system_messages = [msg for msg in conversation_history if msg.get("role") == "system"]
            recent_messages = conversation_history[-MAX_HISTORY_MESSAGES:]
            conversation_history = system_messages + recent_messages
    def execute_llm_call(message_content):
        if isinstance(message_content, list) and any(
            item.get("type") == "tool_result"
            for item in message_content
            if isinstance(item, dict)
        ):
            for tool_response in message_content:
                if tool_response.get("type") == "tool_result":
                    tool_content = tool_response.get("content", [])
                    if isinstance(tool_content, list) and len(tool_content) > 0:
                        content_text = tool_content[0].get("text", "") if isinstance(tool_content[0], dict) else str(tool_content[0])
                    else:
                        content_text = str(tool_content)
                    
                    if len(content_text) > 2000:
                        content_text = content_text[:2000] + "\n... [truncated]"
                    
                    conversation_history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_response["tool_use_id"],
                            "content": content_text,
                        }
                    )
        else:
            user_message_text = message_content
            if isinstance(message_content, list):
                user_message_text = " ".join([
                    item.get("text", "") if isinstance(item, dict) else str(item)
                    for item in message_content
                ])
            conversation_history.append({"role": "user", "content": user_message_text})
        trim_conversation_history()
        system_instructions = load_system_instructions()
        complete_message_list = [{"role": "system", "content": system_instructions}] + conversation_history
        formatted_tools = [
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["input_schema"],
                },
            }
            for tool in TOOLS
        ]
        api_response = openai_client.chat.completions.create(
            model="gpt-4o" if model_name.startswith("claude") else model_name,
            messages=complete_message_list,
            tools=formatted_tools,
            tool_choice="auto",
            temperature=model_temperature,
        )
        assistant_response = api_response.choices[0].message.content or ""
        requested_tools = []
        if (
            hasattr(api_response.choices[0].message, "tool_calls")
            and api_response.choices[0].message.tool_calls
        ):
            for tool_call_item in api_response.choices[0].message.tool_calls:
                if tool_call_item.type == "function":
                    requested_tools.append(
                        {
                            "id": tool_call_item.id,
                            "name": tool_call_item.function.name,
                            "input": json.loads(tool_call_item.function.arguments),
                        }
                    )
        conversation_history.append(
            {
                "role": "assistant",
                "content": assistant_response,
                "tool_calls": (
                    [
                        {
                            "id": tool_call_item.id,
                            "type": "function",
                            "function": {
                                "name": tool_call_item.function.name,
                                "arguments": tool_call_item.function.arguments,
                            },
                        }
                        for tool_call_item in api_response.choices[0].message.tool_calls
                        if tool_call_item.type == "function"
                    ]
                    if api_response.choices[0].message.tool_calls
                    else None
                ),
            }
        )
        return assistant_response, requested_tools
    return execute_llm_call