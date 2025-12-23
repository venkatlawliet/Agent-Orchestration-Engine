import subprocess
import shlex

tool_definition = {
    "name": "grep_search",
    "description": (
        "Search file contents using grep for exact strings or regex patterns. "
        "Ideal for finding specific symbols, keywords, or patterns across files. "
        "Supports include/exclude filters and case sensitivity options."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search pattern (literal string or regex)",
            },
            "include_pattern": {
                "type": "string",
                "description": "Glob pattern to include specific files, e.g. '*.py'",
            },
            "exclude_pattern": {
                "type": "string",
                "description": "Glob pattern to exclude files, e.g. '*test*'",
            },
            "case_sensitive": {
                "type": "boolean",
                "description": "Enable case-sensitive matching",
            },
            "explanation": {
                "type": "string",
                "description": "Reason for performing this search",
            },
            "directory": {
                "type": "string",
                "description": "Starting directory for search (default: current directory)",
                "default": ".",
            },
        },
        "required": ["query"],
    },
}


def handle_call(input_data):
    search_pattern = input_data["query"]
    include_filter = input_data.get("include_pattern")
    exclude_filter = input_data.get("exclude_pattern")
    is_case_sensitive = input_data.get("case_sensitive", True)
    search_directory = input_data.get("directory", ".")

    command_parts = ["grep", "-r", "--line-number", "--color=never"]

    if not is_case_sensitive:
        command_parts.append("-i")

    if include_filter:
        command_parts.extend(["--include", include_filter])

    if exclude_filter:
        command_parts.extend(["--exclude", exclude_filter])

    command_parts.extend([shlex.quote(search_pattern), shlex.quote(search_directory)])

    try:
        execution_result = subprocess.run(
            " ".join(command_parts), shell=True, capture_output=True, text=True, timeout=15
        )
        result_output = execution_result.stdout.strip()
        if execution_result.returncode == 0 or result_output:
            return {
                "matches": result_output.splitlines()[:50],
                "exit_code": execution_result.returncode,
                "stderr": execution_result.stderr,
            }
        else:
            return {
                "matches": [],
                "exit_code": execution_result.returncode,
                "stderr": execution_result.stderr,
            }
    except Exception as search_error:
        return {"error": f"Execution error: {search_error}"}