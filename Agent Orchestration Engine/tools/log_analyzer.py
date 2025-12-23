import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path

try:
    from dateutil import parser as date_parser
except ImportError:
    date_parser = None

tool_definition = {
    "name": "log_analyzer",
    "description": "Analyze application logs to identify errors, warnings, patterns, and anomalies. Useful for troubleshooting production issues, detecting trends, and finding root causes of failures.",
    "input_schema": {
        "type": "object",
        "properties": {
            "log_file": {
                "type": "string",
                "description": "Path to log file to analyze"
            },
            "analysis_type": {
                "type": "string",
                "description": "Type of analysis: 'errors', 'patterns', 'timeline', or 'all'",
                "enum": ["errors", "patterns", "timeline", "all"],
                "default": "all"
            },
            "time_window": {
                "type": "string",
                "description": "Time window to analyze (e.g., 'last_hour', 'last_day', 'all')",
                "default": "all"
            },
            "max_lines": {
                "type": "integer",
                "description": "Maximum number of log lines to analyze",
                "default": 10000
            }
        },
        "required": ["log_file"]
    }
}


LOG_LEVEL_PATTERNS = {
    "ERROR": re.compile(r"\b(ERROR|ERR|FATAL|CRITICAL)\b", re.IGNORECASE),
    "WARN": re.compile(r"\b(WARN|WARNING)\b", re.IGNORECASE),
    "INFO": re.compile(r"\b(INFO|INFORMATION)\b", re.IGNORECASE),
    "DEBUG": re.compile(r"\bDEBUG\b", re.IGNORECASE)
}


TIMESTAMP_PATTERNS = [
    re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"),
    re.compile(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}"),
    re.compile(r"\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\]"),
    re.compile(r"\d{2}-\w{3}-\d{4} \d{2}:\d{2}:\d{2}")
]


COMMON_ERROR_PATTERNS = {
    "connection_error": re.compile(r"connection (refused|timeout|failed|reset)", re.IGNORECASE),
    "database_error": re.compile(r"(database|sql|query).*(error|exception|failed)", re.IGNORECASE),
    "authentication_error": re.compile(r"(auth|authentication|login).*(failed|error|denied)", re.IGNORECASE),
    "timeout": re.compile(r"timeout|timed out", re.IGNORECASE),
    "null_pointer": re.compile(r"null\s*pointer|NullPointerException", re.IGNORECASE),
    "out_of_memory": re.compile(r"out of memory|OutOfMemoryError", re.IGNORECASE),
    "file_not_found": re.compile(r"file not found|FileNotFoundException|no such file", re.IGNORECASE),
    "permission_denied": re.compile(r"permission denied|access denied", re.IGNORECASE)
}


def read_log_file(log_file: str, max_lines: int) -> List[str]:
    try:
        with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
            lines = []
            for i, line in enumerate(f):
                if i >= max_lines:
                    break
                lines.append(line.rstrip())
            return lines
    except Exception as e:
        raise Exception(f"Error reading log file: {e}")


def extract_timestamp(line: str) -> Optional[str]:
    for pattern in TIMESTAMP_PATTERNS:
        match = pattern.search(line)
        if match:
            return match.group(0)
    return None


def classify_log_level(line: str) -> str:
    for level, pattern in LOG_LEVEL_PATTERNS.items():
        if pattern.search(line):
            return level
    return "UNKNOWN"


def analyze_errors(log_lines: List[str]) -> Dict:
    error_lines = []
    error_patterns = Counter()
    error_types = Counter()
    
    for i, line in enumerate(log_lines):
        level = classify_log_level(line)
        
        if level in ["ERROR", "FATAL", "CRITICAL"]:
            error_lines.append({
                "line_number": i + 1,
                "content": line[:200],
                "timestamp": extract_timestamp(line)
            })
            
            for error_type, pattern in COMMON_ERROR_PATTERNS.items():
                if pattern.search(line):
                    error_types[error_type] += 1
            
            error_msg = line.split("ERROR")[-1] if "ERROR" in line.upper() else line
            error_msg = error_msg[:100]
            error_patterns[error_msg.strip()] += 1
    
    return {
        "total_errors": len(error_lines),
        "error_samples": error_lines[:20],
        "error_types": dict(error_types.most_common(10)),
        "frequent_errors": dict(error_patterns.most_common(10))
    }


def analyze_patterns(log_lines: List[str]) -> Dict:
    level_distribution = Counter()
    ip_addresses = Counter()
    user_agents = Counter()
    status_codes = Counter()
    
    ip_pattern = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    status_pattern = re.compile(r"\b[2-5]\d{2}\b")
    
    for line in log_lines:
        level = classify_log_level(line)
        level_distribution[level] += 1
        
        ip_match = ip_pattern.search(line)
        if ip_match:
            ip_addresses[ip_match.group(0)] += 1
        
        status_match = status_pattern.search(line)
        if status_match:
            status_codes[status_match.group(0)] += 1
    
    return {
        "log_level_distribution": dict(level_distribution),
        "top_ip_addresses": dict(ip_addresses.most_common(10)),
        "http_status_codes": dict(status_codes.most_common(10))
    }


def analyze_timeline(log_lines: List[str]) -> Dict:
    timeline = defaultdict(lambda: {"total": 0, "errors": 0, "warnings": 0})
    
    for line in log_lines:
        timestamp_str = extract_timestamp(line)
        if not timestamp_str:
            continue
        
        try:
            if date_parser:
                dt = date_parser.parse(timestamp_str)
                hour_key = dt.strftime("%Y-%m-%d %H:00")
            else:
                hour_key = timestamp_str[:13] if len(timestamp_str) >= 13 else timestamp_str
            
            level = classify_log_level(line)
            
            timeline[hour_key]["total"] += 1
            if level == "ERROR":
                timeline[hour_key]["errors"] += 1
            elif level == "WARN":
                timeline[hour_key]["warnings"] += 1
                
        except Exception:
            continue
    
    sorted_timeline = dict(sorted(timeline.items()))
    
    return {
        "timeline": sorted_timeline,
        "total_time_periods": len(sorted_timeline)
    }


def detect_anomalies(analysis: Dict) -> List[Dict]:
    anomalies = []
    
    errors = analysis.get("errors", {})
    if errors.get("total_errors", 0) > 100:
        anomalies.append({
            "type": "high_error_rate",
            "severity": "high",
            "message": f"Detected {errors['total_errors']} errors in log file",
            "recommendation": "Investigate error patterns and address root causes"
        })
    
    patterns = analysis.get("patterns", {})
    level_dist = patterns.get("log_level_distribution", {})
    
    error_ratio = level_dist.get("ERROR", 0) / max(sum(level_dist.values()), 1)
    if error_ratio > 0.1:
        anomalies.append({
            "type": "high_error_ratio",
            "severity": "medium",
            "message": f"Error ratio: {error_ratio:.1%} of all log entries",
            "recommendation": "Error rate is elevated - review application health"
        })
    
    error_types = errors.get("error_types", {})
    if "connection_error" in error_types and error_types["connection_error"] > 10:
        anomalies.append({
            "type": "connection_issues",
            "severity": "high",
            "message": f"Detected {error_types['connection_error']} connection errors",
            "recommendation": "Check network connectivity and service availability"
        })
    
    if "database_error" in error_types and error_types["database_error"] > 5:
        anomalies.append({
            "type": "database_issues",
            "severity": "high",
            "message": f"Detected {error_types['database_error']} database errors",
            "recommendation": "Review database connectivity and query performance"
        })
    
    return anomalies


def format_analysis_report(analysis: Dict, log_file: str) -> str:
    output = []
    output.append(f" Log Analysis Report: {log_file}")
    output.append("=" * 70)
    
    if "statistics" in analysis:
        stats = analysis["statistics"]
        output.append(f"\n Statistics:")
        output.append(f"   Total lines analyzed: {stats.get('total_lines', 0)}")
        output.append(f"   Time window: {stats.get('time_window', 'all')}")
    
    if "errors" in analysis:
        errors = analysis["errors"]
        output.append(f"\n Error Analysis:")
        output.append(f"   Total errors found: {errors.get('total_errors', 0)}")
        
        if errors.get("error_types"):
            output.append(f"\n   Error Types:")
            for error_type, count in list(errors["error_types"].items())[:5]:
                output.append(f"      • {error_type}: {count} occurrences")
        
        if errors.get("error_samples"):
            output.append(f"\n   Recent Error Samples:")
            for sample in errors["error_samples"][:5]:
                output.append(f"      Line {sample['line_number']}: {sample['content'][:100]}")
    
    if "patterns" in analysis:
        patterns = analysis["patterns"]
        output.append(f"\n Pattern Analysis:")
        
        if patterns.get("log_level_distribution"):
            output.append(f"   Log Level Distribution:")
            for level, count in patterns["log_level_distribution"].items():
                output.append(f"      • {level}: {count}")
        
        if patterns.get("http_status_codes"):
            output.append(f"\n   HTTP Status Codes:")
            for code, count in list(patterns["http_status_codes"].items())[:5]:
                output.append(f"      • {code}: {count}")
    
    if "timeline" in analysis:
        timeline_data = analysis["timeline"]
        output.append(f"\n Timeline Analysis:")
        output.append(f"   Time periods analyzed: {timeline_data.get('total_time_periods', 0)}")
        
        if timeline_data.get("timeline"):
            output.append(f"\n   Activity by Time Period:")
            for period, data in list(timeline_data["timeline"].items())[:10]:
                output.append(f"      {period}: {data['total']} total, {data['errors']} errors, {data['warnings']} warnings")
    
    if "anomalies" in analysis and analysis["anomalies"]:
        output.append(f"\n  Anomalies Detected: {len(analysis['anomalies'])}")
        for anomaly in analysis["anomalies"]:
            output.append(f"   [{anomaly['severity'].upper()}] {anomaly['message']}")
            output.append(f"      → {anomaly['recommendation']}")
    
    return "\n".join(output)


def handle_call(input_data):
    log_file = input_data.get("log_file")
    analysis_type = input_data.get("analysis_type", "all")
    time_window = input_data.get("time_window", "all")
    max_lines = input_data.get("max_lines", 10000)
    
    if not log_file:
        return {"status": "error", "message": "log_file is required"}
    
    if not Path(log_file).exists():
        return {"status": "error", "message": f"Log file not found: {log_file}"}
    
    try:
        log_lines = read_log_file(log_file, max_lines)
        
        if not log_lines:
            return {"status": "error", "message": "Log file is empty"}
        
        analysis = {
            "status": "success",
            "log_file": log_file,
            "statistics": {
                "total_lines": len(log_lines),
                "time_window": time_window
            }
        }
        
        if analysis_type in ["errors", "all"]:
            analysis["errors"] = analyze_errors(log_lines)
        
        if analysis_type in ["patterns", "all"]:
            analysis["patterns"] = analyze_patterns(log_lines)
        
        if analysis_type in ["timeline", "all"]:
            analysis["timeline"] = analyze_timeline(log_lines)
        
        analysis["anomalies"] = detect_anomalies(analysis)
        
        formatted_report = format_analysis_report(analysis, log_file)
        analysis["report"] = formatted_report
        
        return analysis
        
    except Exception as error:
        return {"status": "error", "message": f"Error analyzing log file: {error}"}