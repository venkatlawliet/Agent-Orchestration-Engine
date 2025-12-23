import subprocess

tool_definition = {
    "name": "curl",
    "description": "Execute HTTP requests using curl command-line tool",
    "input_schema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Target URL for the request"},
            "method": {
                "type": "string",
                "description": "HTTP method (GET, POST, PUT, DELETE, etc.)",
                "default": "GET",
            },
            "headers": {
                "type": "string",
                "description": "Optional HTTP headers, one per line in 'Key: Value' format",
                "default": "",
            },
            "data": {
                "type": "string",
                "description": "Request body data for POST, PUT, etc.",
                "default": "",
            },
        },
        "required": ["url"],
    },
}


def handle_call(input_data):
    target_url = input_data["url"]
    http_method = input_data.get("method", "GET").upper()
    request_headers = input_data.get("headers", "")
    request_data = input_data.get("data", "")

    command_list = ["curl", "-X", http_method, target_url, "-i", "--max-time", "10"]

    if request_headers:
        for header_line in request_headers.strip().splitlines():
            command_list.extend(["-H", header_line])

    if request_data:
        command_list.extend(["--data", request_data])

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=15)
        return f"STDOUT:\n{execution_result.stdout}\nSTDERR:\n{execution_result.stderr}\nEXIT CODE: {execution_result.returncode}"
    except Exception as curl_error:
        return f"Error executing curl: {curl_error}"