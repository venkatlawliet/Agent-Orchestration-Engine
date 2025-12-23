import os

tool_definition = {
    "name": "filesystem",
    "description": "Perform file operations: read, create, update, append, delete files, or modify specific lines. Supports UTF-8 text files only.",
    "input_schema": {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "Type of file operation to execute",
                "enum": [
                    "create",
                    "read",
                    "update",
                    "append",
                    "delete",
                    "insert_line",
                    "delete_line",
                ],
            },
            "path": {"type": "string", "description": "File path"},
            "content": {
                "type": "string",
                "description": "Text content for create, update, append, or insert_line operations",
                "default": "",
            },
            "line_number": {
                "type": "integer",
                "description": "Zero-based line number for insert_line or delete_line operations",
                "default": None,
            },
        },
        "required": ["operation", "path"],
    },
}


def handle_call(input_data):
    file_operation = input_data["operation"]
    file_path = input_data["path"]
    file_content = input_data.get("content", "")
    target_line = input_data.get("line_number")

    try:
        if file_operation == "create":
            if os.path.exists(file_path):
                return f" File already exists: {file_path}"
            with open(file_path, "w", encoding="utf-8") as file_handle:
                file_handle.write(file_content)
            return f" Created file: {file_path}"

        elif file_operation == "read":
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            with open(file_path, "r", encoding="utf-8") as file_handle:
                return f" Content of {file_path}:\n\n{file_handle.read()}"

        elif file_operation == "update":
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            with open(file_path, "w", encoding="utf-8") as file_handle:
                file_handle.write(file_content)
            return f" File updated: {file_path}"

        elif file_operation == "append":
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            with open(file_path, "a", encoding="utf-8") as file_handle:
                file_handle.write(file_content)
            return f" Appended to file: {file_path}"

        elif file_operation == "delete":
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            os.remove(file_path)
            return f" Deleted file: {file_path}"

        elif file_operation == "insert_line":
            if target_line is None:
                return " Missing 'line_number' for insert_line"
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            with open(file_path, "r", encoding="utf-8") as file_handle:
                file_lines = file_handle.readlines()
            if target_line < 0 or target_line > len(file_lines):
                return f" Invalid line number: {target_line}"
            file_lines.insert(target_line, file_content + "\n")
            with open(file_path, "w", encoding="utf-8") as file_handle:
                file_handle.writelines(file_lines)
            return f" Inserted line at {target_line} in {file_path}"

        elif file_operation == "delete_line":
            if target_line is None:
                return " Missing 'line_number' for delete_line"
            if not os.path.exists(file_path):
                return f" File does not exist: {file_path}"
            with open(file_path, "r", encoding="utf-8") as file_handle:
                file_lines = file_handle.readlines()
            if target_line < 0 or target_line >= len(file_lines):
                return f" Invalid line number: {target_line}"
            removed_line = file_lines.pop(target_line)
            with open(file_path, "w", encoding="utf-8") as file_handle:
                file_handle.writelines(file_lines)
            return f" Deleted line {target_line} from {file_path}: {removed_line.strip()}"

        else:
            return f" Unsupported operation: {file_operation}"

    except Exception as file_error:
        return f" Error performing filesystem operation: {file_error}"