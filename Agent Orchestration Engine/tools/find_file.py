import subprocess

tool_definition = {
    "name": "file_search",
    "description": (
        "Quickly locate files using fuzzy path matching. "
        "Useful when you know part of a filename but not its exact location. "
        "Returns up to 10 matching results."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Partial filename or path to search for"},
            "explanation": {
                "type": "string",
                "description": "Reason for performing this search.",
            },
        },
        "required": ["query", "explanation"],
    },
}


def handle_call(input_data):
    search_query = input_data["query"]

    try:
        execution_result = subprocess.run(
            ["fdfind", search_query], capture_output=True, text=True, timeout=10
        )

        if execution_result.returncode not in [0, 1]:
            return {"error": execution_result.stderr.strip(), "exit_code": execution_result.returncode}

        matching_files = execution_result.stdout.strip().splitlines()[:10]

        return {"query": search_query, "matches": matching_files, "exit_code": execution_result.returncode}

    except Exception as search_error:
        return {"error": f"Execution error: {search_error}"}