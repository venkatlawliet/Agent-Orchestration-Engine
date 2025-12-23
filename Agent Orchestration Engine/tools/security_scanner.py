import subprocess
import json
import os
from pathlib import Path
from typing import Dict, List

tool_definition = {
    "name": "security_scanner",
    "description": "Scan code for security vulnerabilities, including code security issues, dependency vulnerabilities, and common security anti-patterns. Helps prevent security breaches and comply with security standards.",
    "input_schema": {
        "type": "object",
        "properties": {
            "target_path": {
                "type": "string",
                "description": "Path to file or directory to scan for security issues"
            },
            "scan_type": {
                "type": "string",
                "description": "Type of scan: 'code', 'dependencies', or 'all'",
                "enum": ["code", "dependencies", "all"],
                "default": "all"
            },
            "severity_threshold": {
                "type": "string",
                "description": "Minimum severity to report: 'low', 'medium', or 'high'",
                "enum": ["low", "medium", "high"],
                "default": "medium"
            }
        },
        "required": ["target_path"]
    }
}


SEVERITY_LEVELS = {
    "CRITICAL": 5,
    "HIGH": 4,
    "MEDIUM": 3,
    "LOW": 2,
    "INFO": 1
}


def scan_code_security(target_path: str, severity_threshold: str) -> Dict:
    try:
        result = subprocess.run(
            ["bandit", "-r", target_path, "-f", "json"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.stdout:
            bandit_data = json.loads(result.stdout)
            
            issues = []
            for issue in bandit_data.get("results", []):
                severity = issue.get("issue_severity", "LOW")
                
                if should_include_issue(severity, severity_threshold):
                    issues.append({
                        "type": "code_security",
                        "severity": severity,
                        "confidence": issue.get("issue_confidence", "UNDEFINED"),
                        "file": issue.get("filename", "unknown"),
                        "line": issue.get("line_number", 0),
                        "issue": issue.get("issue_text", ""),
                        "cwe": issue.get("issue_cwe", {}).get("id") if issue.get("issue_cwe") else None,
                        "recommendation": issue.get("issue_text", "")
                    })
            
            metrics = bandit_data.get("metrics", {})
            total_lines = sum(m.get("SLOC", 0) for m in metrics.values())
            
            return {
                "status": "success",
                "tool": "bandit",
                "issues_found": len(issues),
                "issues": issues,
                "statistics": {
                    "files_scanned": len(metrics),
                    "lines_of_code": total_lines,
                    "severity_breakdown": count_by_severity(issues)
                }
            }
        else:
            return {
                "status": "no_issues",
                "tool": "bandit",
                "issues_found": 0,
                "message": "No security issues found"
            }
        
    except FileNotFoundError:
        return {
            "status": "tool_not_found",
            "message": "bandit not installed. Run: pip install bandit"
        }
    except json.JSONDecodeError:
        return {
            "status": "error",
            "message": "Could not parse bandit output"
        }
    except subprocess.TimeoutExpired:
        return {
            "status": "timeout",
            "message": "Security scan timed out"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error running bandit: {str(e)}"
        }


def scan_dependency_vulnerabilities(target_path: str, severity_threshold: str) -> Dict:
    requirements_files = []
    
    target = Path(target_path)
    if target.is_file() and target.name.startswith("requirements"):
        requirements_files.append(str(target))
    elif target.is_dir():
        requirements_files.extend([str(f) for f in target.rglob("requirements*.txt")])
    
    if not requirements_files:
        return {
            "status": "no_files",
            "message": "No requirements.txt files found to scan"
        }
    
    all_vulnerabilities = []
    
    for req_file in requirements_files:
        try:
            result = subprocess.run(
                ["safety", "check", "--file", req_file, "--json"],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.stdout:
                try:
                    safety_data = json.loads(result.stdout)
                    
                    for vuln in safety_data:
                        severity = classify_cve_severity(vuln)
                        
                        if should_include_issue(severity, severity_threshold):
                            all_vulnerabilities.append({
                                "type": "dependency_vulnerability",
                                "severity": severity,
                                "package": vuln[0],
                                "installed_version": vuln[2],
                                "vulnerability_id": vuln[3],
                                "description": vuln[4],
                                "file": req_file,
                                "recommendation": f"Upgrade to version {vuln[1]}"
                            })
                except json.JSONDecodeError:
                    pass
                
        except FileNotFoundError:
            return {
                "status": "tool_not_found",
                "message": "safety not installed. Run: pip install safety"
            }
        except subprocess.TimeoutExpired:
            continue
        except Exception:
            continue
    
    return {
        "status": "success",
        "tool": "safety",
        "files_scanned": len(requirements_files),
        "vulnerabilities_found": len(all_vulnerabilities),
        "vulnerabilities": all_vulnerabilities,
        "statistics": {
            "severity_breakdown": count_by_severity(all_vulnerabilities)
        }
    }


def scan_common_security_issues(target_path: str) -> Dict:
    issues = []
    
    try:
        target = Path(target_path)
        
        if target.is_file():
            files_to_check = [target]
        else:
            files_to_check = list(target.rglob("*.py"))
        
        for file_path in files_to_check[:100]:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    lines = content.splitlines()
                
                for i, line in enumerate(lines, 1):
                    if "password" in line.lower() and ("=" in line or ":" in line):
                        if not line.strip().startswith("#"):
                            issues.append({
                                "type": "hardcoded_secret",
                                "severity": "HIGH",
                                "file": str(file_path),
                                "line": i,
                                "issue": "Potential hardcoded password detected",
                                "recommendation": "Use environment variables or secret management"
                            })
                    
                    if "api_key" in line.lower() and "=" in line:
                        if not line.strip().startswith("#"):
                            issues.append({
                                "type": "hardcoded_secret",
                                "severity": "HIGH",
                                "file": str(file_path),
                                "line": i,
                                "issue": "Potential hardcoded API key detected",
                                "recommendation": "Use environment variables or secret management"
                            })
                    
                    if "eval(" in line and not line.strip().startswith("#"):
                        issues.append({
                            "type": "dangerous_function",
                            "severity": "MEDIUM",
                            "file": str(file_path),
                            "line": i,
                            "issue": "Use of eval() function detected",
                            "recommendation": "Avoid eval() - use safer alternatives like ast.literal_eval()"
                        })
                    
                    if "exec(" in line and not line.strip().startswith("#"):
                        issues.append({
                            "type": "dangerous_function",
                            "severity": "HIGH",
                            "file": str(file_path),
                            "line": i,
                            "issue": "Use of exec() function detected",
                            "recommendation": "Avoid exec() - refactor to use safer alternatives"
                        })
                    
                    if "pickle.loads(" in line or "pickle.load(" in line:
                        issues.append({
                            "type": "insecure_deserialization",
                            "severity": "MEDIUM",
                            "file": str(file_path),
                            "line": i,
                            "issue": "Pickle deserialization from untrusted data",
                            "recommendation": "Use JSON or other safe serialization formats"
                        })
                
            except Exception:
                continue
        
        return {
            "status": "success",
            "issues_found": len(issues),
            "issues": issues
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Error scanning for common issues: {str(e)}"
        }


def should_include_issue(severity: str, threshold: str) -> bool:
    severity_value = SEVERITY_LEVELS.get(severity.upper(), 0)
    threshold_value = SEVERITY_LEVELS.get(threshold.upper(), 3)
    return severity_value >= threshold_value


def classify_cve_severity(vulnerability: list) -> str:
    description = vulnerability[4].lower() if len(vulnerability) > 4 else ""
    
    if "critical" in description or "remote code execution" in description:
        return "CRITICAL"
    elif "high" in description or "sql injection" in description:
        return "HIGH"
    elif "medium" in description:
        return "MEDIUM"
    else:
        return "LOW"


def count_by_severity(issues: List[Dict]) -> Dict[str, int]:
    severity_count = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    
    for issue in issues:
        severity = issue.get("severity", "LOW").upper()
        if severity in severity_count:
            severity_count[severity] += 1
    
    return severity_count


def calculate_security_score(results: Dict) -> int:
    total_issues = 0
    severity_penalty = {"CRITICAL": 10, "HIGH": 5, "MEDIUM": 2, "LOW": 1}
    total_penalty = 0
    
    for scan_type in ["code_security", "dependency_scan", "common_issues"]:
        if scan_type in results:
            issues = results[scan_type].get("issues", []) or results[scan_type].get("vulnerabilities", [])
            total_issues += len(issues)
            
            for issue in issues:
                severity = issue.get("severity", "LOW").upper()
                total_penalty += severity_penalty.get(severity, 1)
    
    base_score = 100
    score = max(0, base_score - total_penalty)
    
    return score


def format_security_report(results: Dict, target_path: str) -> str:
    output = []
    output.append(f" Security Scan Report: {target_path}")
    output.append("=" * 70)
    
    if "security_score" in results:
        score = results["security_score"]
        if score >= 80:
            emoji = ""
        elif score >= 60:
            emoji = " "
        else:
            emoji = ""
        output.append(f"\n{emoji} Security Score: {score}/100")
    
    if "code_security" in results:
        code_scan = results["code_security"]
        if code_scan.get("status") == "success":
            output.append(f"\n Code Security Analysis ({code_scan['tool']}):")
            output.append(f"   Issues found: {code_scan['issues_found']}")
            
            if code_scan.get("statistics"):
                stats = code_scan["statistics"]
                output.append(f"   Files scanned: {stats.get('files_scanned', 0)}")
                output.append(f"   Lines of code: {stats.get('lines_of_code', 0)}")
                
                if stats.get("severity_breakdown"):
                    output.append(f"   Severity breakdown:")
                    for severity, count in stats["severity_breakdown"].items():
                        if count > 0:
                            output.append(f"      • {severity}: {count}")
            
            if code_scan.get("issues"):
                output.append(f"\n   Top Issues:")
                for issue in code_scan["issues"][:5]:
                    output.append(f"   [{issue['severity']}] {issue['file']}:{issue['line']}")
                    output.append(f"      {issue['issue']}")
        elif code_scan.get("status") == "tool_not_found":
            output.append(f"\n  {code_scan['message']}")
    
    if "dependency_scan" in results:
        dep_scan = results["dependency_scan"]
        if dep_scan.get("status") == "success":
            output.append(f"\n Dependency Vulnerability Scan ({dep_scan['tool']}):")
            output.append(f"   Vulnerabilities found: {dep_scan['vulnerabilities_found']}")
            output.append(f"   Files scanned: {dep_scan.get('files_scanned', 0)}")
            
            if dep_scan.get("statistics", {}).get("severity_breakdown"):
                output.append(f"   Severity breakdown:")
                for severity, count in dep_scan["statistics"]["severity_breakdown"].items():
                    if count > 0:
                        output.append(f"      • {severity}: {count}")
            
            if dep_scan.get("vulnerabilities"):
                output.append(f"\n   Critical Vulnerabilities:")
                for vuln in dep_scan["vulnerabilities"][:5]:
                    output.append(f"   [{vuln['severity']}] {vuln['package']} v{vuln['installed_version']}")
                    output.append(f"      {vuln['vulnerability_id']}: {vuln['description'][:100]}")
                    output.append(f"      → {vuln['recommendation']}")
        elif dep_scan.get("status") == "tool_not_found":
            output.append(f"\n  {dep_scan['message']}")
        elif dep_scan.get("status") == "no_files":
            output.append(f"\n  {dep_scan['message']}")
    
    if "common_issues" in results:
        common = results["common_issues"]
        if common.get("status") == "success" and common.get("issues_found", 0) > 0:
            output.append(f"\n  Common Security Issues:")
            output.append(f"   Issues found: {common['issues_found']}")
            
            for issue in common.get("issues", [])[:5]:
                output.append(f"   [{issue['severity']}] {issue['file']}:{issue['line']}")
                output.append(f"      {issue['issue']}")
                output.append(f"      → {issue['recommendation']}")
    
    return "\n".join(output)


def handle_call(input_data):
    target_path = input_data.get("target_path")
    scan_type = input_data.get("scan_type", "all")
    severity_threshold = input_data.get("severity_threshold", "medium")
    
    if not target_path:
        return {"status": "error", "message": "target_path is required"}
    
    if not os.path.exists(target_path):
        return {"status": "error", "message": f"Path not found: {target_path}"}
    
    try:
        results = {
            "status": "success",
            "target_path": target_path,
            "scan_type": scan_type,
            "severity_threshold": severity_threshold
        }
        
        if scan_type in ["code", "all"]:
            results["code_security"] = scan_code_security(target_path, severity_threshold)
        
        if scan_type in ["dependencies", "all"]:
            results["dependency_scan"] = scan_dependency_vulnerabilities(target_path, severity_threshold)
        
        if scan_type in ["all"]:
            results["common_issues"] = scan_common_security_issues(target_path)
        
        results["security_score"] = calculate_security_score(results)
        
        formatted_report = format_security_report(results, target_path)
        results["report"] = formatted_report
        
        return results
        
    except Exception as error:
        return {"status": "error", "message": f"Error running security scan: {error}"}