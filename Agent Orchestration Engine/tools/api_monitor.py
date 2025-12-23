import time
import statistics
from typing import Dict, List, Optional
from datetime import datetime
try:
    import requests
except ImportError:
    requests = None
tool_definition = {
    "name": "api_monitor",
    "description": "Monitor API endpoint performance including response times, status codes, and availability. Useful for detecting performance degradation and service issues.",
    "input_schema": {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "API endpoint URL to monitor"
            },
            "method": {
                "type": "string",
                "description": "HTTP method to use",
                "enum": ["GET", "POST", "PUT", "DELETE", "PATCH"],
                "default": "GET"
            },
            "headers": {
                "type": "object",
                "description": "Optional HTTP headers as key-value pairs",
                "default": {}
            },
            "body": {
                "type": "string",
                "description": "Optional request body for POST/PUT requests",
                "default": ""
            },
            "num_requests": {
                "type": "integer",
                "description": "Number of requests to send for performance testing",
                "default": 10
            },
            "timeout": {
                "type": "integer",
                "description": "Request timeout in seconds",
                "default": 10
            }
        },
        "required": ["url"]
    }
}
def perform_single_request(url: str, method: str, headers: Dict, body: str, timeout: int) -> Dict:
    if not requests:
        return {"error": "requests library not installed"}
    start_time = time.time()
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=timeout)
        elif method.upper() == "POST":
            response = requests.post(url, headers=headers, data=body, timeout=timeout)
        elif method.upper() == "PUT":
            response = requests.put(url, headers=headers, data=body, timeout=timeout)
        elif method.upper() == "DELETE":
            response = requests.delete(url, headers=headers, timeout=timeout)
        elif method.upper() == "PATCH":
            response = requests.patch(url, headers=headers, data=body, timeout=timeout)
        else:
            return {"error": f"Unsupported HTTP method: {method}"}
        end_time = time.time()
        response_time = (end_time - start_time) * 1000
        return {
            "success": True,
            "status_code": response.status_code,
            "response_time_ms": round(response_time, 2),
            "content_length": len(response.content),
            "headers": dict(response.headers)
        }
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "error": "timeout",
            "message": f"Request timed out after {timeout} seconds"
        }
    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "error": "connection_error",
            "message": "Could not connect to the server"
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": "request_failed",
            "message": str(e)
        }
    except Exception as e:
        return {
            "success": False,
            "error": "unknown_error",
            "message": str(e)
        }
def analyze_performance(results: List[Dict]) -> Dict:
    successful_requests = [r for r in results if r.get("success")]
    failed_requests = [r for r in results if not r.get("success")]
    if not successful_requests:
        return {
            "success_rate": 0,
            "total_requests": len(results),
            "successful": 0,
            "failed": len(failed_requests),
            "failure_reasons": count_failure_reasons(failed_requests)
        }
    response_times = [r["response_time_ms"] for r in successful_requests]
    status_codes = [r["status_code"] for r in successful_requests]
    analysis = {
        "success_rate": round((len(successful_requests) / len(results)) * 100, 2),
        "total_requests": len(results),
        "successful": len(successful_requests),
        "failed": len(failed_requests),
        "response_times": {
            "min": round(min(response_times), 2),
            "max": round(max(response_times), 2),
            "mean": round(statistics.mean(response_times), 2),
            "median": round(statistics.median(response_times), 2),
            "std_dev": round(statistics.stdev(response_times), 2) if len(response_times) > 1 else 0
        },
        "status_codes": count_status_codes(status_codes)
    }
    if failed_requests:
        analysis["failure_reasons"] = count_failure_reasons(failed_requests)
    return analysis
def count_status_codes(status_codes: List[int]) -> Dict[str, int]:
    code_counts = {}
    for code in status_codes:
        code_str = str(code)
        code_counts[code_str] = code_counts.get(code_str, 0) + 1
    return code_counts
def count_failure_reasons(failed_requests: List[Dict]) -> Dict[str, int]:
    reasons = {}
    for request in failed_requests:
        error_type = request.get("error", "unknown")
        reasons[error_type] = reasons.get(error_type, 0) + 1
    return reasons
def assess_health(analysis: Dict) -> Dict:
    health_status = {
        "overall": "healthy",
        "issues": [],
        "recommendations": []
    }
    success_rate = analysis.get("success_rate", 0)
    if success_rate < 95:
        health_status["overall"] = "degraded"
        health_status["issues"].append(f"Low success rate: {success_rate}%")
        health_status["recommendations"].append("Investigate connection issues and server errors")
    if success_rate < 50:
        health_status["overall"] = "critical"
    response_times = analysis.get("response_times", {})
    mean_response = response_times.get("mean", 0)
    if mean_response > 2000:
        health_status["overall"] = "degraded" if health_status["overall"] == "healthy" else health_status["overall"]
        health_status["issues"].append(f"Slow response times: {mean_response}ms average")
        health_status["recommendations"].append("Optimize backend performance or scale resources")
    if mean_response > 5000:
        health_status["overall"] = "critical"
    status_codes = analysis.get("status_codes", {})
    error_codes = sum(count for code, count in status_codes.items() if code.startswith("4") or code.startswith("5"))
    if error_codes > 0:
        error_rate = (error_codes / analysis.get("successful", 1)) * 100
        if error_rate > 10:
            health_status["issues"].append(f"High error rate: {error_rate:.1f}%")
            health_status["recommendations"].append("Check server logs for errors")
    std_dev = response_times.get("std_dev", 0)
    if std_dev > mean_response * 0.5 and mean_response > 0:
        health_status["issues"].append(f"Inconsistent response times (high variance: {std_dev}ms)")
        health_status["recommendations"].append("Investigate what causes response time spikes")
    return health_status
def format_monitoring_report(results: Dict, url: str) -> str:
    output = []
    output.append(f"API Performance Report: {url}")
    output.append("=" * 70)
    if "timestamp" in results:
        output.append(f"Tested at: {results['timestamp']}")
    if "performance" in results:
        perf = results["performance"]
        output.append(f"\n Success Rate: {perf['success_rate']}%")
        output.append(f"   Total requests: {perf['total_requests']}")
        output.append(f"   Successful: {perf['successful']}")
        output.append(f"   Failed: {perf['failed']}")
        if perf.get("response_times"):
            rt = perf["response_times"]
            output.append(f"\n Response Times (ms):")
            output.append(f"   Min: {rt['min']}")
            output.append(f"   Max: {rt['max']}")
            output.append(f"   Mean: {rt['mean']}")
            output.append(f"   Median: {rt['median']}")
            output.append(f"   Std Dev: {rt['std_dev']}")
        if perf.get("status_codes"):
            output.append(f"\n Status Codes:")
            for code, count in perf["status_codes"].items():
                output.append(f"   {code}: {count} requests")
        if perf.get("failure_reasons"):
            output.append(f"\n Failure Reasons:")
            for reason, count in perf["failure_reasons"].items():
                output.append(f"   {reason}: {count} occurrences")
    if "health" in results:
        health = results["health"]
        status_emoji = {
            "healthy": "ok",
            "degraded": "nope ",
            "critical": "bad"
        }
        emoji = status_emoji.get(health["overall"], ".")
        output.append(f"\n{emoji} Health Status: {health['overall'].upper()}")
        if health.get("issues"):
            output.append(f"\n  Issues Detected:")
            for issue in health["issues"]:
                output.append(f"   • {issue}")
        if health.get("recommendations"):
            output.append(f"\n Recommendations:")
            for rec in health["recommendations"]:
                output.append(f"   • {rec}")
    return "\n".join(output)
def handle_call(input_data):
    if not requests:
        return {
            "status": "error",
            "message": "requests library not installed. Run: pip install requests"
        }
    url = input_data.get("url")
    method = input_data.get("method", "GET")
    headers = input_data.get("headers", {})
    body = input_data.get("body", "")
    num_requests = input_data.get("num_requests", 10)
    timeout = input_data.get("timeout", 10)
    if not url:
        return {"status": "error", "message": "url is required"}
    if not url.startswith(("http://", "https://")):
        return {"status": "error", "message": "URL must start with http:// or https://"}
    if num_requests > 100:
        return {"status": "error", "message": "num_requests cannot exceed 100"}
    try:
        results = []
        for i in range(num_requests):
            result = perform_single_request(url, method, headers, body, timeout)
            results.append(result)
            if i < num_requests - 1:
                time.sleep(0.1)
        performance_analysis = analyze_performance(results)
        health_assessment = assess_health(performance_analysis)
        monitoring_results = {
            "status": "success",
            "url": url,
            "method": method,
            "timestamp": datetime.now().isoformat(),
            "performance": performance_analysis,
            "health": health_assessment,
            "raw_results": results
        }
        formatted_report = format_monitoring_report(monitoring_results, url)
        monitoring_results["report"] = formatted_report
        return monitoring_results
    except Exception as error:
        return {"status": "error", "message": f"Error monitoring API: {error}"}