import subprocess

tool_definition = {
    "name": "kubectl",
    "description": "Execute kubectl commands to manage Kubernetes cluster resources",
    "input_schema": {
        "type": "object",
        "properties": {
            "args": {
                "type": "string",
                "description": "kubectl command arguments, for example: 'get pods -n default'",
            }
        },
        "required": ["args"],
    },
}


def handle_call(input_data):
    command_arguments = input_data["args"]
    command_list = ["kubectl"] + command_arguments.strip().split()

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=15)
        return f"STDOUT:\n{execution_result.stdout}\nSTDERR:\n{execution_result.stderr}\nEXIT CODE: {execution_result.returncode}"
    except subprocess.TimeoutExpired:
        return "kubectl command timed out."
    except Exception as kubectl_error:
        return f"Error executing kubectl command: {kubectl_error}"