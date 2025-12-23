import subprocess
import tempfile
import os

tool_definition = {
    "name": "node",
    "description": "Execute Node.js code in an isolated subprocess environment",
    "input_schema": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Node.js code to execute"}
        },
        "required": ["code"],
    },
}


def handle_call(input_data):
    javascript_code = input_data["code"]

    try:
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".js") as temp_code_file:
            temp_code_file.write(javascript_code)
            temp_file_path = temp_code_file.name

        execution_result = subprocess.run(
            ["node", temp_file_path], capture_output=True, text=True, timeout=5
        )

        os.remove(temp_file_path)

        return (
            f"STDOUT:\n{execution_result.stdout}\n"
            f"STDERR:\n{execution_result.stderr}\n"
            f"EXIT CODE: {execution_result.returncode}"
        )
    except subprocess.TimeoutExpired:
        return "Node.js code execution timed out."
    except Exception as node_error:
        return f"Error executing sandboxed Node.js: {node_error}"