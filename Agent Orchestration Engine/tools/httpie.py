import subprocess

tool_definition = {
    "name": "http",
    "description": "Execute HTTP requests using HTTPie CLI tool with simplified JSON and header handling",
    "input_schema": {
        "type": "object",
        "properties": {
            "method": {
                "type": "string",
                "description": "HTTP method (GET, POST, PUT, DELETE, PATCH, etc.)",
            },
            "url": {"type": "string", "description": "Target URL for the request"},
            "headers": {
                "type": "string",
                "description": "Optional headers, one per line in 'Key:Value' format",
                "default": "",
            },
            "body": {
                "type": "string",
                "description": "Optional request body (JSON string or key=value format)",
                "default": "",
            },
        },
        "required": ["method", "url"],
    },
}


def handle_call(input_data):
    http_method = input_data["method"].upper()
    target_url = input_data["url"]
    request_headers = input_data.get("headers", "")
    request_body = input_data.get("body", "")

    command_parts = ["http", http_method, target_url, "--print=hb"]

    if request_headers:
        for header_line in request_headers.strip().splitlines():
            if ":" in header_line:
                command_parts.append(f"{header_line.strip()}")

    if request_body:
        if request_body.strip().startswith("{"):
            command_parts.append(f"'{request_body.strip()}'")
        else:
            for body_part in request_body.strip().splitlines():
                command_parts.append(body_part.strip())

    try:
        execution_result = subprocess.run(
            " ".join(command_parts), shell=True, capture_output=True, text=True, timeout=15
        )
        return (
            f"STDOUT:\n{execution_result.stdout}\n"
            f"STDERR:\n{execution_result.stderr}\n"
            f"EXIT CODE: {execution_result.returncode}"
        )
    except subprocess.TimeoutExpired:
        return "HTTPie command timed out."
    except Exception as httpie_error:
        return f"Error executing HTTPie command: {httpie_error}"