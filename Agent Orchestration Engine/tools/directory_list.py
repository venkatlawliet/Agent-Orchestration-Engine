import os

tool_definition = {
    "name": "list_dir",
    "description": (
        "List directory contents to explore file structure. "
        "Use this for initial discovery before diving into specific files with other tools. "
        "Helps understand project organization and locate relevant files."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "relative_workspace_path": {
                "type": "string",
                "description": "Directory path relative to workspace root",
            },
            "explanation": {
                "type": "string",
                "description": "Reason for listing this directory",
            },
        },
        "required": ["relative_workspace_path"],
    },
}


def handle_call(input_data):
    directory_path = input_data["relative_workspace_path"]

    try:
        directory_entries = os.listdir(directory_path)
        structured_entries = []
        for entry_name in sorted(directory_entries):
            full_entry_path = os.path.join(directory_path, entry_name)
            if os.path.isdir(full_entry_path):
                item_type = "directory"
            elif os.path.isfile(full_entry_path):
                item_type = "file"
            else:
                item_type = "other"
            structured_entries.append({"name": entry_name, "type": item_type})

        return {"path": directory_path, "contents": structured_entries}

    except Exception as list_error:
        return {"error": f"Could not list directory '{directory_path}': {list_error}"}