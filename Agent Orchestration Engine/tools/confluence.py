import os
import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.expanduser("~/.config/Agent Orchestration Engine/.env"))

CONFLUENCE_BASE_URL = os.getenv("CONFLUENCE_BASE_URL")
CONFLUENCE_EMAIL = os.getenv("CONFLUENCE_EMAIL")
CONFLUENCE_API_TOKEN = os.getenv("CONFLUENCE_API_TOKEN")

tool_definition = {
    "name": "confluence",
    "description": "Query Atlassian Confluence Cloud using REST API (read-only access)",
    "input_schema": {
        "type": "object",
        "properties": {
            "endpoint": {
                "type": "string",
                "description": (
                    "Confluence API endpoint, for example: '/wiki/rest/api/content/{id}' or '/wiki/rest/api/space'"
                ),
            },
            "params": {
                "type": "object",
                "description": "Optional query parameters as key-value pairs",
            },
        },
        "required": ["endpoint"],
    },
}


def handle_call(input_data):
    if not all([CONFLUENCE_BASE_URL, CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN]):
        return "Missing Confluence credentials. Please set CONFLUENCE_BASE_URL, CONFLUENCE_EMAIL, and CONFLUENCE_API_TOKEN in your .env file."

    api_endpoint = input_data["endpoint"]
    query_parameters = input_data.get("params", {})

    if not api_endpoint.startswith("/"):
        api_endpoint = "/" + api_endpoint

    request_url = CONFLUENCE_BASE_URL.rstrip("/") + api_endpoint

    try:
        api_response = requests.get(
            request_url,
            auth=(CONFLUENCE_EMAIL, CONFLUENCE_API_TOKEN),
            params=query_parameters,
            headers={"Accept": "application/json"},
            timeout=10,
        )
        api_response.raise_for_status()
        return f"Response ({api_response.status_code}):\n{api_response.json()}"
    except requests.exceptions.HTTPError as http_error:
        return f"HTTP Error: {http_error.response.status_code} {http_error.response.text}"
    except requests.exceptions.RequestException as request_error:
        return f"Request failed: {request_error}"