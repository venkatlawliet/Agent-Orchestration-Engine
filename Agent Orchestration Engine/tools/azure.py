import subprocess

PERMITTED_AZURE_SERVICES = {
    "vm",
    "group",
    "account",
    "storage",
    "network",
    "aks",
    "monitor",
    "role",
    "ad",
}
SAFE_OPERATIONS = {"list", "show", "display", "get"}

tool_definition = {
    "name": "azure_cli",
    "description": "Execute Azure CLI read-only commands to query Azure resources.",
    "input_schema": {
        "type": "object",
        "properties": {
            "args": {
                "type": "string",
                "description": (
                    "Azure CLI arguments, for example: "
                    "'vm list', 'group show', or 'account show'. "
                    "Only safe read-only operations are permitted."
                ),
            }
        },
        "required": ["args"],
    },
}


def validate_azure_command_safety(command_parts: list) -> bool:
    if len(command_parts) < 3:
        return False
    service_name, operation_name = command_parts[1], command_parts[2]
    return service_name in PERMITTED_AZURE_SERVICES and any(
        operation_name.startswith(verb) for verb in SAFE_OPERATIONS
    )


def handle_call(input_data):
    command_arguments = input_data["args"]
    command_list = ["az"] + command_arguments.strip().split()

    if not validate_azure_command_safety(command_list):
        return (
            " Unsafe or unsupported Azure CLI command.\n\n"
            f"Allowed services: {', '.join(sorted(PERMITTED_AZURE_SERVICES))}\n"
            f"Allowed operations: {', '.join(sorted(SAFE_OPERATIONS))}\n"
            "Example: 'az vm list' or 'az group show'"
        )

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=15)
        return (
            f"STDOUT:\n{execution_result.stdout}\n"
            f"STDERR:\n{execution_result.stderr}\n"
            f"EXIT CODE: {execution_result.returncode}"
        )
    except subprocess.TimeoutExpired:
        return "Azure CLI command timed out."
    except Exception as execution_error:
        return f"Error executing Azure CLI command: {execution_error}"