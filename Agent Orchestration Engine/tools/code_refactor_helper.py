import os
import subprocess
import ast
from pathlib import Path
from typing import Dict, List

tool_definition = {
    "name": "code_refactor_helper",
    "description": "Analyze code quality and suggest refactoring improvements. Detects code smells, complexity issues, duplicate code, and provides actionable recommendations to reduce technical debt.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to source file or directory to analyze"
            },
            "analysis_type": {
                "type": "string",
                "description": "Type of analysis: 'quality', 'complexity', 'duplicates', or 'all'",
                "enum": ["quality", "complexity", "duplicates", "all"],
                "default": "all"
            }
        },
        "required": ["file_path"]
    }
}


def analyze_code_quality(file_path: str) -> Dict:
    issues = []
    
    try:
        result = subprocess.run(
            ["pylint", file_path, "--output-format=json"],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.stdout:
            import json
            pylint_results = json.loads(result.stdout)
            
            for issue in pylint_results[:20]:
                issues.append({
                    "type": issue.get("type", "unknown"),
                    "line": issue.get("line"),
                    "column": issue.get("column"),
                    "message": issue.get("message"),
                    "symbol": issue.get("symbol"),
                    "severity": map_pylint_severity(issue.get("type"))
                })
        
        return {
            "status": "success",
            "tool": "pylint",
            "issues_found": len(issues),
            "issues": issues
        }
        
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "message": "Analysis timed out"}
    except FileNotFoundError:
        return {"status": "tool_not_found", "message": "pylint not installed. Run: pip install pylint"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def analyze_complexity(file_path: str) -> Dict:
    try:
        result = subprocess.run(
            ["radon", "cc", file_path, "-j"],
            capture_output=True,
            text=True,
            timeout=15
        )
        
        if result.stdout:
            import json
            complexity_data = json.loads(result.stdout)
            
            complex_functions = []
            total_complexity = 0
            
            for file, functions in complexity_data.items():
                for func in functions:
                    complexity = func.get("complexity", 0)
                    total_complexity += complexity
                    
                    if complexity > 10:
                        complex_functions.append({
                            "name": func.get("name"),
                            "complexity": complexity,
                            "line": func.get("lineno"),
                            "grade": func.get("rank"),
                            "recommendation": get_complexity_recommendation(complexity)
                        })
            
            avg_complexity = total_complexity / len(complexity_data.get(file_path, [])) if complexity_data.get(file_path) else 0
            
            return {
                "status": "success",
                "tool": "radon",
                "average_complexity": round(avg_complexity, 2),
                "complex_functions": complex_functions,
                "total_functions": len(complexity_data.get(file_path, []))
            }
    
    except FileNotFoundError:
        return {"status": "tool_not_found", "message": "radon not installed. Run: pip install radon"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def detect_code_smells(file_path: str) -> Dict:
    smells = []
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            source_code = f.read()
        
        tree = ast.parse(source_code)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                params = len(node.args.args)
                if params > 5:
                    smells.append({
                        "type": "too_many_parameters",
                        "function": node.name,
                        "line": node.lineno,
                        "count": params,
                        "severity": "warning",
                        "recommendation": f"Function '{node.name}' has {params} parameters. Consider reducing to 5 or fewer."
                    })
                
                body_lines = node.end_lineno - node.lineno if hasattr(node, 'end_lineno') else 0
                if body_lines > 50:
                    smells.append({
                        "type": "long_function",
                        "function": node.name,
                        "line": node.lineno,
                        "lines": body_lines,
                        "severity": "warning",
                        "recommendation": f"Function '{node.name}' is {body_lines} lines long. Consider breaking it into smaller functions."
                    })
            
            if isinstance(node, ast.ClassDef):
                methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
                if len(methods) > 20:
                    smells.append({
                        "type": "god_class",
                        "class": node.name,
                        "line": node.lineno,
                        "methods": len(methods),
                        "severity": "error",
                        "recommendation": f"Class '{node.name}' has {len(methods)} methods. Consider splitting responsibilities."
                    })
        
        lines = source_code.splitlines()
        for i, line in enumerate(lines, 1):
            if len(line) > 120:
                smells.append({
                    "type": "long_line",
                    "line": i,
                    "length": len(line),
                    "severity": "info",
                    "recommendation": f"Line {i} is {len(line)} characters. Consider breaking it up."
                })
        
        return {
            "status": "success",
            "smells_found": len(smells),
            "smells": smells[:30]
        }
        
    except Exception as e:
        return {"status": "error", "message": str(e)}


def find_duplicate_code(file_path: str) -> Dict:
    duplicates = []
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        line_hashes = {}
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if len(stripped) > 20 and not stripped.startswith("#"):
                if stripped in line_hashes:
                    duplicates.append({
                        "type": "duplicate_line",
                        "line1": line_hashes[stripped],
                        "line2": i,
                        "content": stripped[:80]
                    })
                else:
                    line_hashes[stripped] = i
        
        return {
            "status": "success",
            "duplicates_found": len(duplicates),
            "duplicates": duplicates[:20]
        }
        
    except Exception as e:
        return {"status": "error", "message": str(e)}


def map_pylint_severity(issue_type: str) -> str:
    severity_map = {
        "error": "error",
        "warning": "warning",
        "refactor": "info",
        "convention": "info",
        "info": "info"
    }
    return severity_map.get(issue_type, "info")


def get_complexity_recommendation(complexity: int) -> str:
    if complexity > 20:
        return "CRITICAL: Refactor immediately - very high complexity"
    elif complexity > 15:
        return "HIGH: Consider refactoring - high complexity"
    elif complexity > 10:
        return "MEDIUM: Review and simplify if possible"
    else:
        return "LOW: Acceptable complexity"


def format_refactoring_report(results: Dict) -> str:
    output = []
    output.append(" Code Refactoring Analysis Report")
    output.append("=" * 50)
    
    if "quality" in results:
        quality = results["quality"]
        if quality.get("status") == "success":
            output.append(f"\n Code Quality Analysis ({quality['tool']})")
            output.append(f"   Issues found: {quality['issues_found']}")
            for issue in quality.get("issues", [])[:10]:
                output.append(f"   Line {issue['line']}: [{issue['severity']}] {issue['message']}")
        elif quality.get("status") == "tool_not_found":
            output.append(f"\n  {quality['message']}")
    
    if "complexity" in results:
        complexity = results["complexity"]
        if complexity.get("status") == "success":
            output.append(f"\n Complexity Analysis ({complexity['tool']})")
            output.append(f"   Average complexity: {complexity['average_complexity']}")
            output.append(f"   Total functions: {complexity['total_functions']}")
            if complexity.get("complex_functions"):
                output.append(f"   High complexity functions: {len(complexity['complex_functions'])}")
                for func in complexity['complex_functions'][:5]:
                    output.append(f"   • {func['name']} (Line {func['line']}): Complexity {func['complexity']} - {func['recommendation']}")
        elif complexity.get("status") == "tool_not_found":
            output.append(f"\n  {complexity['message']}")
    
    if "smells" in results:
        smells = results["smells"]
        if smells.get("status") == "success" and smells['smells_found'] > 0:
            output.append(f"\n Code Smells Detected: {smells['smells_found']}")
            for smell in smells.get("smells", [])[:10]:
                output.append(f"   [{smell['severity']}] {smell['type']}: {smell['recommendation']}")
    
    if "duplicates" in results:
        duplicates = results["duplicates"]
        if duplicates.get("status") == "success" and duplicates['duplicates_found'] > 0:
            output.append(f"\n Duplicate Code: {duplicates['duplicates_found']} instances")
            for dup in duplicates.get("duplicates", [])[:5]:
                output.append(f"   Lines {dup['line1']} and {dup['line2']}: {dup['content']}")
    
    return "\n".join(output)


def handle_call(input_data):
    file_path = input_data.get("file_path")
    analysis_type = input_data.get("analysis_type", "all")
    
    if not file_path:
        return {"status": "error", "message": "file_path is required"}
    
    if not os.path.exists(file_path):
        return {"status": "error", "message": f"File not found: {file_path}"}
    
    try:
        results = {}
        
        if analysis_type in ["quality", "all"]:
            results["quality"] = analyze_code_quality(file_path)
        
        if analysis_type in ["complexity", "all"]:
            results["complexity"] = analyze_complexity(file_path)
        
        if analysis_type in ["all"]:
            results["smells"] = detect_code_smells(file_path)
            results["duplicates"] = find_duplicate_code(file_path)
        
        formatted_report = format_refactoring_report(results)
        
        return {
            "status": "success",
            "file": file_path,
            "analysis_type": analysis_type,
            "results": results,
            "report": formatted_report
        }
        
    except Exception as error:
        return {"status": "error", "message": f"Error analyzing file: {error}"}
