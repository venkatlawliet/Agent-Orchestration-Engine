import subprocess

PERMITTED_AWS_SERVICES = {
    "s3",
    "ec2",
    "iam",
    "sts",
    "cloudwatch",
    "logs",
    "ecr",
    "eks",
    "rds",
    "lambda",
}
SAFE_OPERATIONS = {"list", "describe", "get"}

tool_definition = {
    "name": "aws_cli",
    "description": "Execute AWS CLI read-only commands to query AWS services",
    "input_schema": {
        "type": "object",
        "properties": {
            "args": {
                "type": "string",
                "description": (
                    "AWS CLI arguments, for example: "
                    "'s3 ls', 'ec2 describe-instances', or 'sts get-caller-identity'. "
                    "Only safe read-only operations are permitted."
                ),
            }
        },
        "required": ["args"],
    },
}


def validate_aws_command_safety(command_parts: list) -> bool:
    if len(command_parts) < 3:
        return False
    service_name, operation_name = command_parts[1], command_parts[2]
    return service_name in PERMITTED_AWS_SERVICES and any(
        operation_name.startswith(verb) for verb in SAFE_OPERATIONS
    )


def handle_call(input_data):
    command_arguments = input_data["args"]
    command_list = ["aws"] + command_arguments.strip().split()

    if not validate_aws_command_safety(command_list):
        return (
            " Unsafe or unsupported AWS CLI command.\n\n"
            f"Allowed services: {', '.join(sorted(PERMITTED_AWS_SERVICES))}\n"
            f"Allowed operations: {', '.join(sorted(SAFE_OPERATIONS))}\n"
            "Example: 'aws ec2 describe-instances'"
        )

    try:
        execution_result = subprocess.run(command_list, capture_output=True, text=True, timeout=15)
        return (
            f"STDOUT:\n{execution_result.stdout}\n"
            f"STDERR:\n{execution_result.stderr}\n"
            f"EXIT CODE: {execution_result.returncode}"
        )
    except subprocess.TimeoutExpired:
        return "AWS CLI command timed out."
    except Exception as execution_error:
        return f"Error executing AWS CLI command: {execution_error}"