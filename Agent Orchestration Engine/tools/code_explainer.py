import ast
import os
from pathlib import Path
from typing import Dict, List, Optional

tool_definition = {
    "name": "code_explainer",
    "description": "Analyze and explain source code structure, functions, classes, and logic. Useful for code reviews, onboarding new developers, and understanding unfamiliar codebases.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to source code file (.py, .js, .java, etc.)"
            },
            "detail_level": {
                "type": "string",
                "description": "Level of detail: 'summary', 'detailed', or 'full'",
                "enum": ["summary", "detailed", "full"],
                "default": "detailed"
            }
        },
        "required": ["file_path"]
    }
}


def analyze_python_file(file_path: str, detail_level: str) -> Dict:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
        
        tree = ast.parse(source_code)
        
        analysis = {
            "language": "Python",
            "file": file_path,
            "lines_of_code": len(source_code.splitlines()),
            "imports": [],
            "classes": [],
            "functions": [],
            "global_variables": [],
            "complexity_score": 0
        }
        
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    analysis["imports"].append(alias.name)
            
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    analysis["imports"].append(f"{module}.{alias.name}")
            
            elif isinstance(node, ast.ClassDef):
                class_info = {
                    "name": node.name,
                    "line_number": node.lineno,
                    "methods": [],
                    "docstring": ast.get_docstring(node)
                }
                
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        method_info = {
                            "name": item.name,
                            "parameters": [arg.arg for arg in item.args.args],
                            "line_number": item.lineno
                        }
                        if detail_level == "full":
                            method_info["docstring"] = ast.get_docstring(item)
                        class_info["methods"].append(method_info)
                
                analysis["classes"].append(class_info)
            
            elif isinstance(node, ast.FunctionDef):
                if not any(isinstance(parent, ast.ClassDef) for parent in ast.walk(tree)):
                    function_info = {
                        "name": node.name,
                        "parameters": [arg.arg for arg in node.args.args],
                        "line_number": node.lineno,
                        "returns": True if node.returns else False
                    }
                    if detail_level == "full":
                        function_info["docstring"] = ast.get_docstring(node)
                    analysis["functions"].append(function_info)
            
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        analysis["global_variables"].append(target.id)
        
        analysis["complexity_score"] = calculate_complexity(analysis)
        
        return analysis
        
    except SyntaxError as e:
        return {
            "error": "syntax_error",
            "message": f"Python syntax error: {str(e)}",
            "line": e.lineno
        }
    except Exception as e:
        return {
            "error": "analysis_failed",
            "message": str(e)
        }


def analyze_javascript_file(file_path: str, detail_level: str) -> Dict:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
        
        lines = source_code.splitlines()
        
        analysis = {
            "language": "JavaScript",
            "file": file_path,
            "lines_of_code": len(lines),
            "imports": [],
            "functions": [],
            "classes": [],
            "exports": []
        }
        
        for i, line in enumerate(lines, 1):
            line_stripped = line.strip()
            
            if line_stripped.startswith("import ") or line_stripped.startswith("const ") and " = require(" in line_stripped:
                analysis["imports"].append({"line": i, "statement": line_stripped[:80]})
            
            if line_stripped.startswith("function "):
                func_name = line_stripped.split("function ")[1].split("(")[0].strip()
                analysis["functions"].append({"name": func_name, "line": i})
            
            if line_stripped.startswith("const ") and " => " in line_stripped or line_stripped.startswith("const ") and " = function" in line_stripped:
                func_name = line_stripped.split("const ")[1].split("=")[0].strip()
                analysis["functions"].append({"name": func_name, "line": i, "type": "arrow/const"})
            
            if line_stripped.startswith("class "):
                class_name = line_stripped.split("class ")[1].split("{")[0].split(" extends ")[0].strip()
                analysis["classes"].append({"name": class_name, "line": i})
            
            if line_stripped.startswith("export "):
                analysis["exports"].append({"line": i, "statement": line_stripped[:80]})
        
        return analysis
        
    except Exception as e:
        return {
            "error": "analysis_failed",
            "message": str(e)
        }


def analyze_generic_file(file_path: str) -> Dict:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
        
        lines = source_code.splitlines()
        
        return {
            "language": "Generic",
            "file": file_path,
            "lines_of_code": len(lines),
            "non_empty_lines": len([l for l in lines if l.strip()]),
            "comment_lines": len([l for l in lines if l.strip().startswith("#") or l.strip().startswith("//")]),
            "message": "Basic analysis only - advanced features require language-specific parser"
        }
    except Exception as e:
        return {
            "error": "read_failed",
            "message": str(e)
        }


def calculate_complexity(analysis: Dict) -> int:
    score = 0
    score += len(analysis.get("classes", [])) * 3
    score += len(analysis.get("functions", [])) * 2
    score += len(analysis.get("imports", [])) * 1
    
    for cls in analysis.get("classes", []):
        score += len(cls.get("methods", [])) * 2
    
    return score


def format_analysis_output(analysis: Dict, detail_level: str) -> str:
    if "error" in analysis:
        return f" Error: {analysis['message']}"
    
    output = []
    output.append(f" File: {analysis['file']}")
    output.append(f" Language: {analysis['language']}")
    output.append(f" Lines of Code: {analysis['lines_of_code']}")
    
    if "complexity_score" in analysis:
        output.append(f" Complexity Score: {analysis['complexity_score']}")
    
    if analysis.get("imports"):
        output.append(f"\n Imports ({len(analysis['imports'])}):")
        if detail_level == "summary":
            output.append(f"   {', '.join(analysis['imports'][:5])}")
            if len(analysis['imports']) > 5:
                output.append(f"   ... and {len(analysis['imports']) - 5} more")
        else:
            for imp in analysis['imports'][:10]:
                if isinstance(imp, dict):
                    output.append(f"   Line {imp['line']}: {imp['statement']}")
                else:
                    output.append(f"   • {imp}")
    
    if analysis.get("classes"):
        output.append(f"\n Classes ({len(analysis['classes'])}):")
        for cls in analysis['classes']:
            if isinstance(cls, dict):
                if "methods" in cls:
                    output.append(f"   • {cls['name']} (Line {cls['line_number']}) - {len(cls['methods'])} methods")
                    if detail_level == "full" and cls.get("docstring"):
                        output.append(f"     Docstring: {cls['docstring'][:100]}")
                else:
                    output.append(f"   • {cls['name']} (Line {cls['line']})")
    
    if analysis.get("functions"):
        output.append(f"\n Functions ({len(analysis['functions'])}):")
        for func in analysis['functions'][:15]:
            if isinstance(func, dict):
                if "parameters" in func:
                    params = ", ".join(func['parameters'])
                    output.append(f"   • {func['name']}({params}) - Line {func['line_number']}")
                    if detail_level == "full" and func.get("docstring"):
                        output.append(f"     Docstring: {func['docstring'][:100]}")
                else:
                    func_type = f" [{func.get('type', '')}]" if func.get('type') else ""
                    output.append(f"   • {func['name']}{func_type} - Line {func['line']}")
    
    if analysis.get("exports"):
        output.append(f"\n Exports ({len(analysis['exports'])}):")
        for exp in analysis['exports'][:10]:
            output.append(f"   Line {exp['line']}: {exp['statement']}")
    
    return "\n".join(output)


def handle_call(input_data):
    file_path = input_data.get("file_path")
    detail_level = input_data.get("detail_level", "detailed")
    
    if not file_path:
        return {
            "status": "error",
            "message": "file_path is required"
        }
    
    if not os.path.exists(file_path):
        return {
            "status": "error",
            "message": f"File not found: {file_path}"
        }
    
    try:
        file_extension = Path(file_path).suffix.lower()
        
        if file_extension == ".py":
            analysis = analyze_python_file(file_path, detail_level)
        elif file_extension in [".js", ".jsx", ".ts", ".tsx"]:
            analysis = analyze_javascript_file(file_path, detail_level)
        else:
            analysis = analyze_generic_file(file_path)
        
        formatted_output = format_analysis_output(analysis, detail_level)
        
        return {
            "status": "success",
            "analysis": analysis,
            "formatted_output": formatted_output
        }
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error analyzing file: {error}"
        }