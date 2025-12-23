import os
import requests
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.expanduser("~/.config/Agent Orchestration Engine/.env"))

JIRA_BASE_URL = os.getenv("JIRA_BASE_URL")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")

tool_definition = {
    "name": "jira",
    "description": "Query JIRA using REST API with read-only access",
    "input_schema": {
        "type": "object",
        "properties": {
            "endpoint": {
                "type": "string",
                "description": (
                    "JIRA API endpoint, for example: '/rest/api/3/issue/ISSUE-123' or '/rest/api/3/project'"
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
    if not all([JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN]):
        return "Missing JIRA credentials. Please set JIRA_BASE_URL, JIRA_EMAIL, and JIRA_API_TOKEN in your .env file."

    api_endpoint = input_data["endpoint"]
    query_parameters = input_data.get("params", {})

    if not api_endpoint.startswith("/"):
        api_endpoint = "/" + api_endpoint

    request_url = JIRA_BASE_URL.rstrip("/") + api_endpoint

    try:
        api_response = requests.get(
            request_url,
            auth=(JIRA_EMAIL, JIRA_API_TOKEN),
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