import subprocess

tool_definition = {
    "name": "docker",
    "description": "Execute Docker CLI commands to manage containers and images",
    "input_schema": {
        "type": "object",
        "properties": {
            "args": {
                "type": "string",
                "description": "Docker command arguments, for example: 'ps', 'images', 'compose ls'",
            }
        },
        "required": ["args"],
    },
}


def handle_call(input_data):
    command_arguments = input_data["args"]
    command_list = ["docker"] + command_arguments.strip().split()

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=15)
        return f"STDOUT:\n{execution_result.stdout}\nSTDERR:\n{execution_result.stderr}\nEXIT CODE: {execution_result.returncode}"
    except Exception as docker_error:
        return f"Error executing docker command: {docker_error}"