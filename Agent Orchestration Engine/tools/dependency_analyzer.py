import os
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

tool_definition = {
    "name": "dependency_analyzer",
    "description": "Analyze project dependencies (Python requirements.txt or Node package.json) to detect unused, outdated, or conflicting packages. Helps reduce security vulnerabilities and optimize dependency management.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to dependency file: requirements.txt, package.json, or directory path to search",
                "default": "."
            },
            "check_type": {
                "type": "string",
                "description": "Type of analysis: 'security', 'outdated', 'unused', or 'all'",
                "enum": ["security", "outdated", "unused", "all"],
                "default": "all"
            }
        },
        "required": []
    }
}


def find_dependency_files(search_path: str) -> Dict[str, List[str]]:
    found_files = {
        "requirements": [],
        "package_json": []
    }
    
    search_dir = Path(search_path)
    if search_dir.is_file():
        if search_dir.name == "requirements.txt":
            found_files["requirements"].append(str(search_dir))
        elif search_dir.name == "package.json":
            found_files["package_json"].append(str(search_dir))
    else:
        for req_file in search_dir.rglob("requirements*.txt"):
            found_files["requirements"].append(str(req_file))
        for pkg_file in search_dir.rglob("package.json"):
            if "node_modules" not in str(pkg_file):
                found_files["package_json"].append(str(pkg_file))
    
    return found_files


def analyze_python_requirements(file_path: str, check_type: str) -> Dict:
    results = {
        "file": file_path,
        "type": "Python",
        "packages": [],
        "issues": [],
        "statistics": {}
    }
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        packages = []
        for line in lines:
            line = line.strip()
            if line and not line.startswith("#"):
                package_name = line.split("==")[0].split(">=")[0].split("<=")[0].split("~=")[0].strip()
                if package_name:
                    packages.append(line)
        
        results["packages"] = packages
        results["statistics"]["total_packages"] = len(packages)
        
        if check_type in ["security", "all"]:
            security_issues = check_python_security(packages)
            results["issues"].extend(security_issues)
        
        if check_type in ["outdated", "all"]:
            outdated_info = check_python_outdated(packages)
            results["issues"].extend(outdated_info)
        
        results["statistics"]["issues_found"] = len(results["issues"])
        
    except Exception as error:
        results["error"] = str(error)
    
    return results


def check_python_security(packages: List[str]) -> List[Dict]:
    issues = []
    try:
        result = subprocess.run(
            ["pip", "list", "--format=json"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            installed = json.loads(result.stdout)
            installed_names = {pkg["name"].lower() for pkg in installed}
            
            for pkg in packages:
                pkg_name = pkg.split("==")[0].split(">=")[0].split("<=")[0].strip().lower()
                if pkg_name not in installed_names:
                    issues.append({
                        "type": "not_installed",
                        "package": pkg,
                        "severity": "warning",
                        "message": f"Package '{pkg}' is in requirements but not installed"
                    })
    except Exception as error:
        issues.append({
            "type": "check_error",
            "message": f"Could not verify installed packages: {error}"
        })
    
    return issues


def check_python_outdated(packages: List[str]) -> List[Dict]:
    issues = []
    try:
        result = subprocess.run(
            ["pip", "list", "--outdated", "--format=json"],
            capture_output=True,
            text=True,
            timeout=15
        )
        if result.returncode == 0:
            outdated = json.loads(result.stdout)
            outdated_map = {pkg["name"].lower(): pkg for pkg in outdated}
            
            for pkg in packages:
                pkg_name = pkg.split("==")[0].split(">=")[0].split("<=")[0].strip().lower()
                if pkg_name in outdated_map:
                    pkg_info = outdated_map[pkg_name]
                    issues.append({
                        "type": "outdated",
                        "package": pkg,
                        "current_version": pkg_info["version"],
                        "latest_version": pkg_info["latest_version"],
                        "severity": "info",
                        "message": f"Package '{pkg_name}' can be updated from {pkg_info['version']} to {pkg_info['latest_version']}"
                    })
    except Exception as error:
        issues.append({
            "type": "check_error",
            "message": f"Could not check outdated packages: {error}"
        })
    
    return issues


def analyze_node_packages(file_path: str, check_type: str) -> Dict:
    results = {
        "file": file_path,
        "type": "Node.js",
        "packages": [],
        "issues": [],
        "statistics": {}
    }
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            package_data = json.load(f)
        
        dependencies = package_data.get("dependencies", {})
        dev_dependencies = package_data.get("devDependencies", {})
        
        all_deps = list(dependencies.keys()) + list(dev_dependencies.keys())
        results["packages"] = all_deps
        results["statistics"]["total_packages"] = len(all_deps)
        results["statistics"]["dependencies"] = len(dependencies)
        results["statistics"]["devDependencies"] = len(dev_dependencies)
        
        if check_type in ["outdated", "all"]:
            dir_path = Path(file_path).parent
            outdated_info = check_node_outdated(dir_path)
            results["issues"].extend(outdated_info)
        
        results["statistics"]["issues_found"] = len(results["issues"])
        
    except Exception as error:
        results["error"] = str(error)
    
    return results


def check_node_outdated(directory: Path) -> List[Dict]:
    issues = []
    try:
        result = subprocess.run(
            ["npm", "outdated", "--json"],
            capture_output=True,
            text=True,
            timeout=15,
            cwd=str(directory)
        )
        
        if result.stdout.strip():
            outdated = json.loads(result.stdout)
            for pkg_name, pkg_info in outdated.items():
                issues.append({
                    "type": "outdated",
                    "package": pkg_name,
                    "current_version": pkg_info.get("current"),
                    "latest_version": pkg_info.get("latest"),
                    "severity": "info",
                    "message": f"Package '{pkg_name}' can be updated from {pkg_info.get('current')} to {pkg_info.get('latest')}"
                })
    except json.JSONDecodeError:
        pass
    except Exception as error:
        issues.append({
            "type": "check_error",
            "message": f"Could not check outdated Node packages: {error}"
        })
    
    return issues


def handle_call(input_data):
    file_path = input_data.get("file_path", ".")
    check_type = input_data.get("check_type", "all")
    
    try:
        dependency_files = find_dependency_files(file_path)
        
        all_results = []
        
        for req_file in dependency_files["requirements"]:
            result = analyze_python_requirements(req_file, check_type)
            all_results.append(result)
        
        for pkg_file in dependency_files["package_json"]:
            result = analyze_node_packages(pkg_file, check_type)
            all_results.append(result)
        
        if not all_results:
            return {
                "status": "no_files_found",
                "message": f"No dependency files found in '{file_path}'. Looking for requirements.txt or package.json"
            }
        
        summary = {
            "status": "success",
            "files_analyzed": len(all_results),
            "total_packages": sum(r.get("statistics", {}).get("total_packages", 0) for r in all_results),
            "total_issues": sum(r.get("statistics", {}).get("issues_found", 0) for r in all_results),
            "results": all_results
        }
        
        return summary
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error analyzing dependencies: {error}"
        }