import os
import http.client
import json

tool_definition = {
    "name": "serper",
    "description": "Perform web searches using Serper API (powered by Google Search)",
    "input_schema": {
        "type": "object",
        "properties": {
            "q": {"type": "string", "description": "Search query string"},
        },
        "required": ["q"],
    },
}


def handle_call(input_data):
    serper_api_key = os.environ.get("SERPER_API_KEY")
    if not serper_api_key:
        return "Error: SERPER_API_KEY environment variable not set."
    search_query = input_data["q"]
    https_connection = http.client.HTTPSConnection("google.serper.dev")
    request_payload = json.dumps({"q": search_query})
    request_headers = {"X-API-KEY": serper_api_key, "Content-Type": "application/json"}
    try:
        https_connection.request("POST", "/search", request_payload, request_headers)
        api_response = https_connection.getresponse()
        response_data = api_response.read()
        return response_data.decode("utf-8")
    except Exception as search_error:
        return f"Error executing Serper search: {search_error}"
    finally:
        https_connection.close()