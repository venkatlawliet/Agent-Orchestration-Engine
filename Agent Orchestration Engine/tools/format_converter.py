import os
import json
from pathlib import Path
from typing import Dict, Optional
import markdown2

tool_definition = {
    "name": "format_converter",
    "description": "Convert files between different formats including Markdown, HTML, TXT, JSON, and CSV. Useful for documentation workflows, data transformation, and content repurposing. Supports bidirectional conversion between common formats.",
    "input_schema": {
        "type": "object",
        "properties": {
            "input_file": {
                "type": "string",
                "description": "Path to input file to convert"
            },
            "output_format": {
                "type": "string",
                "description": "Target format: 'markdown', 'html', 'txt', 'json', 'csv'",
                "enum": ["markdown", "html", "txt", "json", "csv"]
            },
            "output_file": {
                "type": "string",
                "description": "Optional: Path for output file. If not provided, will use input filename with new extension",
                "default": ""
            },
            "options": {
                "type": "object",
                "description": "Format-specific options (e.g., HTML styling, JSON indent)",
                "default": {}
            }
        },
        "required": ["input_file", "output_format"]
    }
}


def detect_input_format(file_path: str) -> str:
    extension = Path(file_path).suffix.lower()
    format_map = {
        ".md": "markdown",
        ".markdown": "markdown",
        ".html": "html",
        ".htm": "html",
        ".txt": "txt",
        ".json": "json",
        ".csv": "csv"
    }
    return format_map.get(extension, "unknown")


def generate_output_path(input_file: str, output_format: str, custom_output: str) -> str:
    if custom_output:
        return custom_output
    
    input_path = Path(input_file)
    extension_map = {
        "markdown": ".md",
        "html": ".html",
        "txt": ".txt",
        "json": ".json",
        "csv": ".csv"
    }
    
    new_extension = extension_map.get(output_format, ".out")
    output_path = input_path.with_suffix(new_extension)
    
    return str(output_path)


def read_file_content(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as error:
        raise Exception(f"Failed to read file: {error}")


def write_file_content(file_path: str, content: str) -> None:
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as error:
        raise Exception(f"Failed to write file: {error}")


def markdown_to_html(content: str, options: Dict) -> str:
    extras = options.get("extras", ["fenced-code-blocks", "tables", "break-on-newline"])
    
    html_content = markdown2.markdown(content, extras=extras)
    
    if options.get("full_page", True):
        style = options.get("style", """
            body { font-family: Arial, sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; line-height: 1.6; }
            code { background: #f4f4f4; padding: 2px 6px; border-radius: 3px; }
            pre { background: #f4f4f4; padding: 15px; border-radius: 5px; overflow-x: auto; }
            table { border-collapse: collapse; width: 100%; margin: 20px 0; }
            th, td { border: 1px solid #ddd; padding: 12px; text-align: left; }
            th { background-color: #4CAF50; color: white; }
        """)
        
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{options.get('title', 'Converted Document')}</title>
    <style>{style}</style>
</head>
<body>
{html_content}
</body>
</html>"""
    
    return html_content


def html_to_markdown(content: str, options: Dict) -> str:
    import re
    
    md_content = content
    
    md_content = re.sub(r'<br\s*/?>', '\n', md_content)
    md_content = re.sub(r'<p>(.*?)</p>', r'\1\n\n', md_content, flags=re.DOTALL)
    md_content = re.sub(r'<h1>(.*?)</h1>', r'# \1\n', md_content)
    md_content = re.sub(r'<h2>(.*?)</h2>', r'## \1\n', md_content)
    md_content = re.sub(r'<h3>(.*?)</h3>', r'### \1\n', md_content)
    md_content = re.sub(r'<strong>(.*?)</strong>', r'**\1**', md_content)
    md_content = re.sub(r'<b>(.*?)</b>', r'**\1**', md_content)
    md_content = re.sub(r'<em>(.*?)</em>', r'*\1*', md_content)
    md_content = re.sub(r'<i>(.*?)</i>', r'*\1*', md_content)
    md_content = re.sub(r'<code>(.*?)</code>', r'`\1`', md_content)
    md_content = re.sub(r'<a\s+href="(.*?)".*?>(.*?)</a>', r'[\2](\1)', md_content)
    md_content = re.sub(r'<ul>(.*?)</ul>', lambda m: '\n'.join(f'- {li}' for li in re.findall(r'<li>(.*?)</li>', m.group(1))), md_content, flags=re.DOTALL)
    md_content = re.sub(r'<ol>(.*?)</ol>', lambda m: '\n'.join(f'{i+1}. {li}' for i, li in enumerate(re.findall(r'<li>(.*?)</li>', m.group(1)))), md_content, flags=re.DOTALL)
    
    md_content = re.sub(r'<[^>]+>', '', md_content)
    md_content = re.sub(r'\n{3,}', '\n\n', md_content)
    
    return md_content.strip()


def to_plain_text(content: str, input_format: str) -> str:
    if input_format == "html":
        import re
        text = re.sub(r'<[^>]+>', '', content)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()
    elif input_format == "markdown":
        import re
        text = content
        text = re.sub(r'#+\s+', '', text)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\*(.*?)\*', r'\1', text)
        text = re.sub(r'`(.*?)`', r'\1', text)
        text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)
        return text.strip()
    elif input_format == "json":
        try:
            data = json.loads(content)
            return json.dumps(data, indent=2)
        except:
            return content
    else:
        return content


def csv_to_json(content: str, options: Dict) -> str:
    import csv
    import io
    
    reader = csv.DictReader(io.StringIO(content))
    data = list(reader)
    
    indent = options.get("indent", 2)
    return json.dumps(data, indent=indent)


def json_to_csv(content: str, options: Dict) -> str:
    import csv
    import io
    
    data = json.loads(content)
    
    if not isinstance(data, list):
        data = [data]
    
    if not data:
        return ""
    
    output = io.StringIO()
    
    fieldnames = list(data[0].keys()) if data else []
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    
    writer.writeheader()
    for row in data:
        writer.writerow(row)
    
    return output.getvalue()


def handle_call(input_data):
    input_file = input_data.get("input_file")
    output_format = input_data.get("output_format")
    output_file = input_data.get("output_file", "")
    options = input_data.get("options", {})
    
    if not input_file:
        return {
            "status": "error",
            "message": "No input file provided"
        }
    
    if not os.path.exists(input_file):
        return {
            "status": "error",
            "message": f"Input file not found: {input_file}"
        }
    
    try:
        input_format = detect_input_format(input_file)
        
        if input_format == "unknown":
            return {
                "status": "error",
                "message": f"Unsupported input format: {Path(input_file).suffix}"
            }
        
        content = read_file_content(input_file)
        
        if input_format == output_format:
            return {
                "status": "error",
                "message": f"Input and output formats are the same: {input_format}"
            }
        
        converted_content = None
        
        if input_format == "markdown" and output_format == "html":
            converted_content = markdown_to_html(content, options)
        
        elif input_format == "html" and output_format == "markdown":
            converted_content = html_to_markdown(content, options)
        
        elif output_format == "txt":
            converted_content = to_plain_text(content, input_format)
        
        elif input_format == "csv" and output_format == "json":
            converted_content = csv_to_json(content, options)
        
        elif input_format == "json" and output_format == "csv":
            converted_content = json_to_csv(content, options)
        
        elif input_format == "markdown" and output_format == "txt":
            converted_content = to_plain_text(content, "markdown")
        
        elif input_format == "html" and output_format == "txt":
            converted_content = to_plain_text(content, "html")
        
        else:
            return {
                "status": "error",
                "message": f"Conversion from {input_format} to {output_format} is not supported"
            }
        
        output_path = generate_output_path(input_file, output_format, output_file)
        
        write_file_content(output_path, converted_content)
        
        return {
            "status": "success",
            "input_file": input_file,
            "input_format": input_format,
            "output_file": output_path,
            "output_format": output_format,
            "input_size": len(content),
            "output_size": len(converted_content),
            "message": f"Successfully converted {input_format} to {output_format}"
        }
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error during conversion: {error}"
        }