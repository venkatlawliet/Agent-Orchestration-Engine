import subprocess

tool_definition = {
    "name": "git",
    "description": "Execute Git version control commands in the current repository",
    "input_schema": {
        "type": "object",
        "properties": {
            "args": {
                "type": "string",
                "description": "Git command arguments, for example: 'status', 'log --oneline', 'branch -a'",
            }
        },
        "required": ["args"],
    },
}


def handle_call(input_data):
    command_arguments = input_data["args"]
    command_list = ["git"] + command_arguments.strip().split()

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=10)
        return f"STDOUT:\n{execution_result.stdout}\nSTDERR:\n{execution_result.stderr}\nEXIT CODE: {execution_result.returncode}"
    except Exception as git_error:
        return f"Error executing git command: {git_error}"