import os

tool_definition = {
    "name": "project_inspector",
    "description": "Explore project directory structure with file content previews",
    "input_schema": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Directory path to inspect (relative or absolute)",
                "default": ".",
            },
            "max_depth": {
                "type": "integer",
                "description": "Maximum recursion depth for directory traversal",
                "default": 2,
            },
            "preview_bytes": {
                "type": "integer",
                "description": "Byte count to preview from each file",
                "default": 500,
            },
        },
        "required": [],
    },
}


def handle_call(input_data):
    target_path = input_data.get("path", ".")
    maximum_depth = input_data.get("max_depth", 2)
    preview_size = input_data.get("preview_bytes", 500)

    output_lines = []

    try:
        for current_root, subdirectories, file_list in os.walk(target_path):
            current_depth = os.path.relpath(current_root, target_path).count(os.sep)
            if current_depth > maximum_depth:
                subdirectories[:] = []
                continue

            indentation = "  " * current_depth
            output_lines.append(f"{indentation}{os.path.basename(current_root)}/")

            for filename in file_list:
                full_file_path = os.path.join(current_root, filename)
                output_lines.append(f"{indentation}  {filename}")
                try:
                    with open(full_file_path, "r", encoding="utf-8", errors="ignore") as file_handle:
                        file_content = file_handle.read(preview_size)
                        content_snippet = file_content.strip().replace("\n", " ")[:200]
                        output_lines.append(f"{indentation}    Preview: {content_snippet}")
                except Exception as read_error:
                    output_lines.append(f"{indentation}    Error reading file: {read_error}")
    except Exception as walk_error:
        return f"Error walking project directory: {walk_error}"

    return "\n".join(output_lines)