import subprocess

tool_definition = {
    "name": "codebase_search",
    "description": (
        "Perform semantic search to find relevant code snippets from the codebase. "
        "Use natural language queries to find code that semantically matches your needs. "
        "Optionally scope the search to specific directories using glob patterns."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Natural language search query to find matching code.",
            },
            "target_directories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Directory glob patterns to limit search scope.",
            },
            "explanation": {
                "type": "string",
                "description": "Reason for performing this search.",
            },
        },
        "required": ["query"],
    },
}


def handle_call(input_data):
    search_query = input_data["query"]
    directory_list = input_data.get("target_directories", ["."])

    try:
        command_args = [
            "semantic-code-search",
            "--query",
            search_query,
        ]

        for directory_path in directory_list:
            command_args.extend(["--dir", directory_path])

        execution_result = subprocess.run(command_args, capture_output=True, text=True, timeout=20)

        if execution_result.returncode != 0:
            return {"error": execution_result.stderr.strip(), "exit_code": execution_result.returncode}

        return {
            "query": search_query,
            "output": execution_result.stdout.strip(),
            "exit_code": execution_result.returncode,
        }

    except Exception as search_error:
        return {"error": f"Execution error: {search_error}"}