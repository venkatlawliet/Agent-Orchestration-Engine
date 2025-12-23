import re
from typing import Dict, List, Tuple

tool_definition = {
    "name": "command_validator",
    "description": "Validate shell commands for safety before execution. Detects destructive operations, dangerous patterns, and provides safety warnings. Critical for production environments to prevent accidental data loss or system damage.",
    "input_schema": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Shell command to validate for safety"
            },
            "context": {
                "type": "string",
                "description": "Execution context: 'development', 'staging', or 'production'",
                "enum": ["development", "staging", "production"],
                "default": "production"
            }
        },
        "required": ["command"]
    }
}


DESTRUCTIVE_COMMANDS = {
    "rm -rf /": {
        "severity": "critical",
        "message": "EXTREMELY DANGEROUS: Will delete entire filesystem"
    },
    "rm -rf /*": {
        "severity": "critical",
        "message": "EXTREMELY DANGEROUS: Will delete entire filesystem"
    },
    "mkfs": {
        "severity": "critical",
        "message": "DANGEROUS: Creates filesystem (destroys existing data)"
    },
    "dd if=/dev/zero": {
        "severity": "critical",
        "message": "DANGEROUS: Overwrites data with zeros"
    },
    "> /dev/sda": {
        "severity": "critical",
        "message": "DANGEROUS: Writes directly to disk, destroying data"
    },
    "fork bomb": {
        "severity": "critical",
        "message": "DANGEROUS: Fork bomb pattern detected"
    }
}


RISKY_PATTERNS = [
    {
        "pattern": r"rm\s+-rf\s+/",
        "severity": "critical",
        "message": "Recursive force deletion from root directory"
    },
    {
        "pattern": r"rm\s+-rf\s+\*",
        "severity": "high",
        "message": "Recursive force deletion of all files in current directory"
    },
    {
        "pattern": r"rm\s+-rf\s+~",
        "severity": "critical",
        "message": "Recursive force deletion of home directory"
    },
    {
        "pattern": r"chmod\s+-R\s+777",
        "severity": "high",
        "message": "Setting world-writable permissions recursively (security risk)"
    },
    {
        "pattern": r"chmod\s+777",
        "severity": "medium",
        "message": "Setting world-writable permissions (security risk)"
    },
    {
        "pattern": r"curl\s+.*\|\s*bash",
        "severity": "high",
        "message": "Piping remote script directly to bash (security risk)"
    },
    {
        "pattern": r"wget\s+.*\|\s*sh",
        "severity": "high",
        "message": "Piping remote script directly to shell (security risk)"
    },
    {
        "pattern": r">\s*/dev/sd[a-z]",
        "severity": "critical",
        "message": "Writing directly to disk device"
    },
    {
        "pattern": r"dd\s+.*of=/dev/",
        "severity": "critical",
        "message": "Using dd to write to device (can destroy data)"
    },
    {
        "pattern": r":\(\)\{\s*:\|:&\s*\};:",
        "severity": "critical",
        "message": "Fork bomb detected"
    },
    {
        "pattern": r"sudo\s+rm",
        "severity": "high",
        "message": "Using sudo with rm (elevated deletion)"
    },
    {
        "pattern": r"DROP\s+DATABASE",
        "severity": "critical",
        "message": "SQL: Dropping entire database"
    },
    {
        "pattern": r"DELETE\s+FROM.*WHERE\s+1\s*=\s*1",
        "severity": "critical",
        "message": "SQL: Deleting all rows from table"
    },
    {
        "pattern": r"TRUNCATE\s+TABLE",
        "severity": "high",
        "message": "SQL: Truncating table (deletes all data)"
    }
]


WARNING_PATTERNS = [
    {
        "pattern": r"rm\s+",
        "severity": "low",
        "message": "File deletion command - verify target files"
    },
    {
        "pattern": r"mv\s+.*\s+/dev/null",
        "severity": "medium",
        "message": "Moving files to /dev/null (permanent deletion)"
    },
    {
        "pattern": r">\s*>",
        "severity": "low",
        "message": "Output redirection - may overwrite existing file"
    },
    {
        "pattern": r"docker\s+system\s+prune",
        "severity": "medium",
        "message": "Docker: Removes unused containers, networks, images"
    },
    {
        "pattern": r"kubectl\s+delete",
        "severity": "high",
        "message": "Kubernetes: Deleting resources"
    },
    {
        "pattern": r"git\s+push\s+(-f|--force)",
        "severity": "high",
        "message": "Git: Force push (may overwrite remote history)"
    },
    {
        "pattern": r"npm\s+publish",
        "severity": "medium",
        "message": "NPM: Publishing package (public action)"
    }
]


def check_destructive_commands(command: str) -> List[Dict]:
    issues = []
    command_lower = command.lower()
    
    for dangerous_cmd, info in DESTRUCTIVE_COMMANDS.items():
        if dangerous_cmd in command_lower:
            issues.append({
                "type": "destructive_command",
                "severity": info["severity"],
                "message": info["message"],
                "matched": dangerous_cmd
            })
    
    return issues


def check_risky_patterns(command: str) -> List[Dict]:
    issues = []
    
    for pattern_info in RISKY_PATTERNS:
        if re.search(pattern_info["pattern"], command, re.IGNORECASE):
            issues.append({
                "type": "risky_pattern",
                "severity": pattern_info["severity"],
                "message": pattern_info["message"],
                "pattern": pattern_info["pattern"]
            })
    
    return issues


def check_warning_patterns(command: str) -> List[Dict]:
    warnings = []
    
    for pattern_info in WARNING_PATTERNS:
        if re.search(pattern_info["pattern"], command, re.IGNORECASE):
            warnings.append({
                "type": "warning",
                "severity": pattern_info["severity"],
                "message": pattern_info["message"],
                "pattern": pattern_info["pattern"]
            })
    
    return warnings


def analyze_command_safety(command: str, context: str) -> Dict:
    all_issues = []
    
    destructive = check_destructive_commands(command)
    all_issues.extend(destructive)
    
    risky = check_risky_patterns(command)
    all_issues.extend(risky)
    
    warnings = check_warning_patterns(command)
    all_issues.extend(warnings)
    
    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }
    
    for issue in all_issues:
        severity = issue.get("severity", "low")
        if severity in severity_counts:
            severity_counts[severity] += 1
    
    is_safe = severity_counts["critical"] == 0 and severity_counts["high"] == 0
    
    if context == "production":
        is_safe = is_safe and severity_counts["medium"] == 0
    
    safety_level = "safe"
    if severity_counts["critical"] > 0:
        safety_level = "dangerous"
    elif severity_counts["high"] > 0:
        safety_level = "risky"
    elif severity_counts["medium"] > 0:
        safety_level = "caution"
    elif severity_counts["low"] > 0:
        safety_level = "minor_warning"
    
    return {
        "command": command,
        "context": context,
        "is_safe": is_safe,
        "safety_level": safety_level,
        "issues": all_issues,
        "severity_counts": severity_counts,
        "recommendation": get_recommendation(safety_level, context)
    }


def get_recommendation(safety_level: str, context: str) -> str:
    recommendations = {
        "dangerous": " DO NOT EXECUTE - This command is extremely dangerous and could cause catastrophic data loss or system damage.",
        "risky": " HIGH RISK - This command could cause significant damage. Review carefully and consider alternatives.",
        "caution": " PROCEED WITH CAUTION - This command has potential risks. Verify targets and have backups.",
        "minor_warning": "ℹ MINOR WARNING - This command appears safe but verify the operation.",
        "safe": " SAFE - No known dangerous patterns detected."
    }
    
    base_recommendation = recommendations.get(safety_level, "Unknown safety level")
    
    if context == "production" and safety_level in ["risky", "caution"]:
        base_recommendation += " Extra caution advised in production environment."
    
    return base_recommendation


def suggest_safer_alternatives(command: str) -> List[str]:
    alternatives = []
    
    if "rm -rf" in command:
        alternatives.append("Use 'rm -ri' for interactive deletion with confirmation")
        alternatives.append("Move files to a trash directory first: 'mv <files> ~/.trash/'")
        alternatives.append("Use a trash utility: 'trash <files>' instead of rm")
    
    if re.search(r"chmod.*777", command):
        alternatives.append("Use 'chmod 755' for directories (owner write, others read)")
        alternatives.append("Use 'chmod 644' for files (owner write, others read)")
    
    if re.search(r"curl.*\|\s*bash", command):
        alternatives.append("Download script first: 'curl <url> -o script.sh'")
        alternatives.append("Review the script: 'cat script.sh'")
        alternatives.append("Then execute: 'bash script.sh'")
    
    if "DROP DATABASE" in command.upper():
        alternatives.append("Create a backup first: 'pg_dump database > backup.sql'")
        alternatives.append("Use DROP DATABASE IF EXISTS to avoid errors")
    
    if re.search(r"git\s+push.*-f", command):
        alternatives.append("Use 'git push --force-with-lease' for safer force push")
        alternatives.append("Communicate with team before force pushing")
    
    return alternatives


def handle_call(input_data):
    command = input_data.get("command", "")
    context = input_data.get("context", "production")
    
    if not command:
        return {
            "status": "error",
            "message": "No command provided to validate"
        }
    
    try:
        analysis = analyze_command_safety(command, context)
        
        alternatives = suggest_safer_alternatives(command)
        if alternatives:
            analysis["safer_alternatives"] = alternatives
        
        analysis["status"] = "success"
        
        return analysis
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error validating command: {error}"
        }