import subprocess

tool_definition = {
    "name": "bash",
    "description": "Execute shell commands using bash",
    "input_schema": {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to execute"},
        },
        "required": ["command"],
    },
}


def handle_call(input_data):
    shell_command = input_data["command"]
    try:
        execution_result = subprocess.run(
            ["bash", "-c", shell_command], capture_output=True, text=True, timeout=10
        )
        return f"STDOUT:\n{execution_result.stdout}\nSTDERR:\n{execution_result.stderr}\nEXIT CODE: {execution_result.returncode}"
    except Exception as execution_error:
        return f"Error executing bash: {execution_error}"