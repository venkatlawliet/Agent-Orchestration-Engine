import subprocess
import shlex
from typing import Dict, List, Optional

tool_definition = {
    "name": "dry_run_executor",
    "description": "Simulate command execution and show expected effects without actually running them. Helps prevent destructive operations by showing what would happen before execution.",
    "input_schema": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Command to simulate (e.g., 'rm -rf folder', 'git push', 'docker stop container')"
            },
            "working_directory": {
                "type": "string",
                "description": "Directory to execute command in",
                "default": "."
            }
        },
        "required": ["command"]
    }
}


DESTRUCTIVE_COMMANDS = {
    "rm": {"danger": "high", "description": "Deletes files/directories"},
    "rmdir": {"danger": "high", "description": "Removes directories"},
    "del": {"danger": "high", "description": "Deletes files (Windows)"},
    "format": {"danger": "critical", "description": "Formats disk"},
    "dd": {"danger": "critical", "description": "Direct disk write - can destroy data"},
    "mkfs": {"danger": "critical", "description": "Creates filesystem - destroys existing data"},
    "fdisk": {"danger": "high", "description": "Partition management"},
    "truncate": {"danger": "medium", "description": "Truncates files"},
    ">": {"danger": "medium", "description": "Overwrites file content"},
    "mv": {"danger": "medium", "description": "Moves/renames files"},
    "chmod": {"danger": "low", "description": "Changes file permissions"},
    "chown": {"danger": "low", "description": "Changes file ownership"}
}


COMMAND_DRY_RUN_FLAGS = {
    "apt": "--dry-run",
    "apt-get": "--dry-run",
    "yum": "--assumeno",
    "dnf": "--assumeno",
    "npm": "--dry-run",
    "pip": "--dry-run",
    "docker": "--dry-run",
    "kubectl": "--dry-run=client",
    "terraform": "plan",
    "ansible-playbook": "--check",
    "git": "--dry-run",
    "rsync": "--dry-run"
}


def parse_command(command: str) -> Dict:
    try:
        parts = shlex.split(command)
        
        return {
            "base_command": parts[0] if parts else "",
            "arguments": parts[1:] if len(parts) > 1 else [],
            "full_command": command,
            "parts": parts
        }
    except Exception as e:
        return {
            "error": "parse_error",
            "message": f"Could not parse command: {e}"
        }


def assess_command_risk(parsed_command: Dict) -> Dict:
    base_cmd = parsed_command.get("base_command", "")
    arguments = parsed_command.get("arguments", [])
    full_command = parsed_command.get("full_command", "")
    
    risk_assessment = {
        "danger_level": "safe",
        "warnings": [],
        "affected_resources": []
    }
    
    for dangerous_cmd, info in DESTRUCTIVE_COMMANDS.items():
        if dangerous_cmd in base_cmd or dangerous_cmd in full_command:
            risk_assessment["danger_level"] = info["danger"]
            risk_assessment["warnings"].append(f"{info['description']}")
    
    if base_cmd == "rm" and "-rf" in " ".join(arguments):
        risk_assessment["danger_level"] = "critical"
        risk_assessment["warnings"].append("CRITICAL: Recursive force delete detected")
    
    if "/" in arguments or "//" in arguments:
        risk_assessment["warnings"].append("WARNING: Root directory operations detected")
    
    if "*" in full_command or "?" in full_command:
        risk_assessment["warnings"].append("INFO: Wildcard patterns detected - may affect multiple files")
    
    for arg in arguments:
        if arg.startswith("/") or arg.startswith("C:\\") or arg.startswith("./"):
            risk_assessment["affected_resources"].append(arg)
    
    return risk_assessment


def simulate_git_command(parsed_command: Dict) -> Dict:
    args = parsed_command.get("arguments", [])
    
    if not args:
        return {"status": "error", "message": "No git subcommand specified"}
    
    subcommand = args[0]
    
    simulations = {
        "push": {
            "action": "Would push local commits to remote repository",
            "effects": [
                "Uploads local commits to remote",
                "Updates remote branch reference",
                "May trigger CI/CD pipelines"
            ]
        },
        "pull": {
            "action": "Would fetch and merge changes from remote",
            "effects": [
                "Downloads commits from remote",
                "Merges remote changes into current branch",
                "May cause merge conflicts"
            ]
        },
        "commit": {
            "action": "Would create a new commit",
            "effects": [
                "Creates snapshot of staged changes",
                "Adds commit to local history"
            ]
        },
        "merge": {
            "action": "Would merge specified branch into current branch",
            "effects": [
                "Combines histories of two branches",
                "May cause merge conflicts",
                "Creates merge commit"
            ]
        },
        "reset": {
            "action": "Would reset current branch",
            "effects": [
                "May discard commits (if --hard)",
                "Changes working directory (if --hard)",
                "Can lose uncommitted changes"
            ],
            "danger": "high"
        },
        "rebase": {
            "action": "Would rebase current branch",
            "effects": [
                "Rewrites commit history",
                "May cause conflicts",
                "Should not be used on public branches"
            ],
            "danger": "medium"
        }
    }
    
    return simulations.get(subcommand, {
        "action": f"Would execute: git {subcommand}",
        "effects": ["Effect simulation not available for this command"]
    })


def simulate_docker_command(parsed_command: Dict) -> Dict:
    args = parsed_command.get("arguments", [])
    
    if not args:
        return {"status": "error", "message": "No docker subcommand specified"}
    
    subcommand = args[0]
    
    simulations = {
        "stop": {
            "action": "Would stop running container(s)",
            "effects": [
                "Container processes terminated gracefully",
                "Data in container filesystem persists",
                "Network connections closed"
            ]
        },
        "rm": {
            "action": "Would remove container(s)",
            "effects": [
                "Container permanently deleted",
                "Container filesystem lost",
                "Volumes may persist (unless -v flag)"
            ],
            "danger": "high"
        },
        "rmi": {
            "action": "Would remove image(s)",
            "effects": [
                "Image layers deleted",
                "Cannot start containers from this image",
                "Disk space freed"
            ],
            "danger": "medium"
        },
        "prune": {
            "action": "Would remove unused containers/images/networks",
            "effects": [
                "Stopped containers removed",
                "Dangling images removed",
                "Unused networks removed"
            ],
            "danger": "medium"
        }
    }
    
    return simulations.get(subcommand, {
        "action": f"Would execute: docker {subcommand}",
        "effects": ["Effect simulation not available for this command"]
    })


def simulate_file_operations(parsed_command: Dict) -> Dict:
    base_cmd = parsed_command.get("base_command", "")
    args = parsed_command.get("arguments", [])
    
    if base_cmd in ["rm", "del"]:
        targets = [arg for arg in args if not arg.startswith("-")]
        return {
            "action": f"Would delete {len(targets)} file(s)/directory(ies)",
            "effects": [
                f"Files/directories to be deleted: {', '.join(targets)}",
                "Data will be permanently lost",
                "Cannot be undone without backups"
            ],
            "danger": "high"
        }
    
    elif base_cmd == "mv":
        if len(args) >= 2:
            source = args[-2]
            destination = args[-1]
            return {
                "action": f"Would move/rename: {source} → {destination}",
                "effects": [
                    f"Source '{source}' will be moved",
                    f"Will appear at '{destination}'",
                    "If destination exists, it may be overwritten"
                ]
            }
    
    elif base_cmd == "cp":
        return {
            "action": "Would copy file(s)",
            "effects": [
                "Creates duplicate of source file(s)",
                "Source files remain unchanged",
                "Destination files may be overwritten"
            ]
        }
    
    return {
        "action": f"Would execute: {parsed_command['full_command']}",
        "effects": ["File operation simulation not detailed for this command"]
    }


def try_native_dry_run(parsed_command: Dict, working_dir: str) -> Optional[Dict]:
    base_cmd = parsed_command.get("base_command", "")
    
    if base_cmd not in COMMAND_DRY_RUN_FLAGS:
        return None
    
    dry_run_flag = COMMAND_DRY_RUN_FLAGS[base_cmd]
    
    try:
        if base_cmd == "terraform" and dry_run_flag == "plan":
            command_with_flag = ["terraform", "plan"]
        else:
            command_with_flag = [base_cmd] + parsed_command.get("arguments", []) + [dry_run_flag]
        
        result = subprocess.run(
            command_with_flag,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=working_dir
        )
        
        return {
            "method": "native_dry_run",
            "output": result.stdout[:2000],
            "errors": result.stderr[:1000] if result.stderr else None,
            "exit_code": result.returncode
        }
        
    except subprocess.TimeoutExpired:
        return {"method": "native_dry_run", "error": "Command timed out"}
    except FileNotFoundError:
        return {"method": "native_dry_run", "error": f"Command '{base_cmd}' not found"}
    except Exception as e:
        return {"method": "native_dry_run", "error": str(e)}


def handle_call(input_data):
    command = input_data.get("command")
    working_dir = input_data.get("working_directory", ".")
    
    if not command:
        return {"status": "error", "message": "command is required"}
    
    try:
        parsed = parse_command(command)
        
        if "error" in parsed:
            return {"status": "error", "message": parsed["message"]}
        
        risk = assess_command_risk(parsed)
        
        base_cmd = parsed.get("base_command", "")
        simulation = None
        
        native_result = try_native_dry_run(parsed, working_dir)
        
        if native_result:
            simulation = native_result
        elif base_cmd == "git":
            simulation = simulate_git_command(parsed)
        elif base_cmd == "docker":
            simulation = simulate_docker_command(parsed)
        elif base_cmd in ["rm", "del", "mv", "cp"]:
            simulation = simulate_file_operations(parsed)
        else:
            simulation = {
                "action": f"Would execute: {command}",
                "effects": ["Custom simulation not available - use with caution"],
                "note": "No dry-run simulation available for this command"
            }
        
        result = {
            "status": "success",
            "command": command,
            "parsed": parsed,
            "risk_assessment": risk,
            "simulation": simulation,
            "recommendation": generate_recommendation(risk, simulation)
        }
        
        return result
        
    except Exception as error:
        return {"status": "error", "message": f"Error simulating command: {error}"}


def generate_recommendation(risk: Dict, simulation: Dict) -> str:
    danger = risk.get("danger_level", "safe")
    
    if danger == "critical":
        return " CRITICAL: Do NOT execute without careful review. This command can cause severe data loss."
    elif danger == "high":
        return "  HIGH RISK: Review carefully before execution. Ensure you have backups."
    elif danger == "medium":
        return "  MEDIUM RISK: Verify the command parameters before executing."
    elif simulation.get("danger") == "high":
        return "  CAUTION: This operation may have significant effects. Review before proceeding."
    else:
        return " LOW RISK: Command appears safe to execute."