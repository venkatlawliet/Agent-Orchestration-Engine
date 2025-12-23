import json

tool_definition = {
    "name": "json",
    "description": "Validate, format, and manipulate JSON data with pretty-printing, minification, and key sorting",
    "input_schema": {
        "type": "object",
        "properties": {
            "json_string": {
                "type": "string",
                "description": "Raw JSON string to process",
            },
            "mode": {
                "type": "string",
                "description": "Operation to perform: 'pretty', 'minify', or 'validate'",
                "enum": ["pretty", "minify", "validate"],
            },
            "sort_keys": {
                "type": "boolean",
                "description": "Alphabetically sort JSON object keys (for pretty or minify modes)",
                "default": False,
            },
        },
        "required": ["json_string", "mode"],
    },
}


def handle_call(input_data):
    json_input = input_data["json_string"]
    operation_mode = input_data["mode"]
    should_sort_keys = input_data.get("sort_keys", False)

    try:
        parsed_data = json.loads(json_input)
    except json.JSONDecodeError as json_error:
        return f" Invalid JSON: {json_error}"

    if operation_mode == "validate":
        return " JSON is valid."

    if operation_mode == "pretty":
        return json.dumps(parsed_data, indent=2, sort_keys=should_sort_keys)

    if operation_mode == "minify":
        return json.dumps(parsed_data, separators=(",", ":"), sort_keys=should_sort_keys)

    return " Unknown mode. Please use 'pretty', 'minify', or 'validate'."