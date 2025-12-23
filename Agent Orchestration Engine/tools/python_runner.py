import subprocess
import tempfile
import os

tool_definition = {
    "name": "python",
    "description": "Execute Python code in an isolated subprocess environment",
    "input_schema": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python code to execute"}
        },
        "required": ["code"],
    },
}


def handle_call(input_data):
    python_code = input_data["code"]

    try:
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".py") as temp_code_file:
            temp_code_file.write(python_code)
            temp_file_path = temp_code_file.name

        execution_result = subprocess.run(
            ["python", temp_file_path], capture_output=True, text=True, timeout=5
        )

        os.remove(temp_file_path)

        return (
            f"STDOUT:\n{execution_result.stdout}\n"
            f"STDERR:\n{execution_result.stderr}\n"
            f"EXIT CODE: {execution_result.returncode}"
        )
    except subprocess.TimeoutExpired:
        return "Python code execution timed out."
    except Exception as python_error:
        return f"Error executing sandboxed Python: {python_error}"