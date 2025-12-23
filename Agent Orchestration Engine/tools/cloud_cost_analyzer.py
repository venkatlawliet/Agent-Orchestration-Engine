import subprocess
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import defaultdict

tool_definition = {
    "name": "cloud_cost_analyzer",
    "description": "Analyze cloud infrastructure costs and identify wasteful spending on AWS/Azure. Detects unused resources, oversized instances, and provides cost optimization recommendations.",
    "input_schema": {
        "type": "object",
        "properties": {
            "cloud_provider": {
                "type": "string",
                "description": "Cloud provider to analyze: 'aws' or 'azure'",
                "enum": ["aws", "azure"],
                "default": "aws"
            },
            "analysis_type": {
                "type": "string",
                "description": "Type of analysis: 'unused_resources', 'oversized', 'recommendations', or 'all'",
                "enum": ["unused_resources", "oversized", "recommendations", "all"],
                "default": "all"
            },
            "region": {
                "type": "string",
                "description": "Cloud region to analyze (optional, analyzes all regions if not specified)",
                "default": "all"
            }
        },
        "required": []
    }
}


def run_aws_command(command: List[str], timeout: int = 30) -> Optional[Dict]:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        if result.returncode != 0:
            return {"error": result.stderr, "exit_code": result.returncode}
        
        if result.stdout.strip():
            return json.loads(result.stdout)
        return {}
        
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out"}
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON response: {e}"}
    except FileNotFoundError:
        return {"error": "AWS CLI not installed"}
    except Exception as e:
        return {"error": str(e)}


def run_azure_command(command: List[str], timeout: int = 30) -> Optional[Dict]:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        
        if result.returncode != 0:
            return {"error": result.stderr, "exit_code": result.returncode}
        
        if result.stdout.strip():
            return json.loads(result.stdout)
        return {}
        
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out"}
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON response: {e}"}
    except FileNotFoundError:
        return {"error": "Azure CLI not installed"}
    except Exception as e:
        return {"error": str(e)}


def find_unused_aws_resources(region: str = "all") -> Dict:
    findings = {
        "unused_ebs_volumes": [],
        "unused_elastic_ips": [],
        "idle_load_balancers": [],
        "stopped_instances": [],
        "total_waste_estimate": 0.0
    }
    
    ebs_volumes = run_aws_command(["aws", "ec2", "describe-volumes", "--output", "json"])
    if ebs_volumes and not ebs_volumes.get("error"):
        for volume in ebs_volumes.get("Volumes", []):
            if volume.get("State") == "available":
                size_gb = volume.get("Size", 0)
                monthly_cost = size_gb * 0.10
                findings["unused_ebs_volumes"].append({
                    "volume_id": volume.get("VolumeId"),
                    "size_gb": size_gb,
                    "estimated_monthly_cost": round(monthly_cost, 2),
                    "availability_zone": volume.get("AvailabilityZone")
                })
                findings["total_waste_estimate"] += monthly_cost
    
    elastic_ips = run_aws_command(["aws", "ec2", "describe-addresses", "--output", "json"])
    if elastic_ips and not elastic_ips.get("error"):
        for eip in elastic_ips.get("Addresses", []):
            if not eip.get("InstanceId") and not eip.get("NetworkInterfaceId"):
                monthly_cost = 3.60
                findings["unused_elastic_ips"].append({
                    "allocation_id": eip.get("AllocationId"),
                    "public_ip": eip.get("PublicIp"),
                    "estimated_monthly_cost": monthly_cost
                })
                findings["total_waste_estimate"] += monthly_cost
    
    instances = run_aws_command(["aws", "ec2", "describe-instances", "--output", "json"])
    if instances and not instances.get("error"):
        for reservation in instances.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                if instance.get("State", {}).get("Name") == "stopped":
                    instance_type = instance.get("InstanceType", "unknown")
                    monthly_cost = estimate_instance_cost(instance_type)
                    findings["stopped_instances"].append({
                        "instance_id": instance.get("InstanceId"),
                        "instance_type": instance_type,
                        "launch_time": instance.get("LaunchTime"),
                        "estimated_storage_cost": round(monthly_cost * 0.1, 2)
                    })
    
    return findings


def find_oversized_aws_resources() -> Dict:
    findings = {
        "oversized_instances": [],
        "potential_savings": 0.0
    }
    
    instances = run_aws_command(["aws", "ec2", "describe-instances", "--filters", "Name=instance-state-name,Values=running", "--output", "json"])
    
    if instances and not instances.get("error"):
        for reservation in instances.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                instance_type = instance.get("InstanceType", "")
                
                if is_oversized_instance(instance_type):
                    current_cost = estimate_instance_cost(instance_type)
                    recommended_type = recommend_smaller_instance(instance_type)
                    recommended_cost = estimate_instance_cost(recommended_type)
                    savings = current_cost - recommended_cost
                    
                    findings["oversized_instances"].append({
                        "instance_id": instance.get("InstanceId"),
                        "current_type": instance_type,
                        "recommended_type": recommended_type,
                        "current_monthly_cost": round(current_cost, 2),
                        "recommended_monthly_cost": round(recommended_cost, 2),
                        "monthly_savings": round(savings, 2)
                    })
                    findings["potential_savings"] += savings
    
    return findings


def is_oversized_instance(instance_type: str) -> bool:
    oversized_patterns = ["xlarge", "2xlarge", "4xlarge", "8xlarge", "16xlarge"]
    return any(pattern in instance_type for pattern in oversized_patterns)


def recommend_smaller_instance(instance_type: str) -> str:
    if "16xlarge" in instance_type:
        return instance_type.replace("16xlarge", "8xlarge")
    elif "8xlarge" in instance_type:
        return instance_type.replace("8xlarge", "4xlarge")
    elif "4xlarge" in instance_type:
        return instance_type.replace("4xlarge", "2xlarge")
    elif "2xlarge" in instance_type:
        return instance_type.replace("2xlarge", "xlarge")
    elif "xlarge" in instance_type:
        return instance_type.replace("xlarge", "large")
    return instance_type


def estimate_instance_cost(instance_type: str) -> float:
    pricing_map = {
        "t2.micro": 8.35,
        "t2.small": 16.70,
        "t2.medium": 33.41,
        "t2.large": 66.82,
        "t3.micro": 7.52,
        "t3.small": 15.04,
        "t3.medium": 30.08,
        "t3.large": 60.16,
        "m5.large": 69.35,
        "m5.xlarge": 138.70,
        "m5.2xlarge": 277.40,
        "m5.4xlarge": 554.80,
        "m5.8xlarge": 1109.60,
        "c5.large": 61.20,
        "c5.xlarge": 122.40,
        "c5.2xlarge": 244.80,
        "r5.large": 90.40,
        "r5.xlarge": 180.80,
        "r5.2xlarge": 361.60
    }
    
    return pricing_map.get(instance_type, 100.0)


def generate_aws_recommendations(unused: Dict, oversized: Dict) -> List[Dict]:
    recommendations = []
    
    if unused["unused_ebs_volumes"]:
        recommendations.append({
            "category": "Storage Optimization",
            "priority": "high",
            "finding": f"{len(unused['unused_ebs_volumes'])} unused EBS volumes",
            "action": "Delete unused volumes or create snapshots and delete originals",
            "potential_savings": sum(v["estimated_monthly_cost"] for v in unused["unused_ebs_volumes"]),
            "impact": "Immediate cost reduction with no service impact"
        })
    
    if unused["unused_elastic_ips"]:
        recommendations.append({
            "category": "Network Optimization",
            "priority": "medium",
            "finding": f"{len(unused['unused_elastic_ips'])} unused Elastic IPs",
            "action": "Release unused Elastic IPs",
            "potential_savings": len(unused["unused_elastic_ips"]) * 3.60,
            "impact": "Small monthly savings"
        })
    
    if oversized["oversized_instances"]:
        recommendations.append({
            "category": "Compute Optimization",
            "priority": "high",
            "finding": f"{len(oversized['oversized_instances'])} potentially oversized instances",
            "action": "Right-size instances based on actual usage metrics",
            "potential_savings": oversized["potential_savings"],
            "impact": "Significant cost reduction, requires monitoring"
        })
    
    if unused["stopped_instances"]:
        recommendations.append({
            "category": "Instance Management",
            "priority": "medium",
            "finding": f"{len(unused['stopped_instances'])} stopped instances",
            "action": "Terminate unused instances or convert to AMIs",
            "potential_savings": 20.0,
            "impact": "Reduces storage costs"
        })
    
    return recommendations


def analyze_azure_costs() -> Dict:
    findings = {
        "unused_disks": [],
        "stopped_vms": [],
        "total_waste_estimate": 0.0
    }
    
    disks = run_azure_command(["az", "disk", "list", "--output", "json"])
    if disks and not disks.get("error"):
        for disk in disks:
            if not disk.get("managedBy"):
                size_gb = disk.get("diskSizeGb", 0)
                monthly_cost = size_gb * 0.05
                findings["unused_disks"].append({
                    "disk_name": disk.get("name"),
                    "size_gb": size_gb,
                    "resource_group": disk.get("resourceGroup"),
                    "estimated_monthly_cost": round(monthly_cost, 2)
                })
                findings["total_waste_estimate"] += monthly_cost
    
    vms = run_azure_command(["az", "vm", "list", "-d", "--output", "json"])
    if vms and not vms.get("error"):
        for vm in vms:
            power_state = vm.get("powerState", "")
            if "deallocated" in power_state or "stopped" in power_state:
                findings["stopped_vms"].append({
                    "vm_name": vm.get("name"),
                    "resource_group": vm.get("resourceGroup"),
                    "vm_size": vm.get("hardwareProfile", {}).get("vmSize"),
                    "power_state": power_state
                })
    
    return findings


def format_cost_report(analysis: Dict, provider: str) -> str:
    output = []
    output.append(f" Cloud Cost Analysis Report - {provider.upper()}")
    output.append("=" * 70)
    
    if "unused_resources" in analysis:
        unused = analysis["unused_resources"]
        output.append(f"\n  Unused Resources:")
        output.append(f"   Total estimated waste: ${unused.get('total_waste_estimate', 0):.2f}/month")
        
        if provider == "aws":
            if unused.get("unused_ebs_volumes"):
                output.append(f"\n    Unused EBS Volumes: {len(unused['unused_ebs_volumes'])}")
                for vol in unused["unused_ebs_volumes"][:5]:
                    output.append(f"      • {vol['volume_id']}: {vol['size_gb']}GB - ${vol['estimated_monthly_cost']:.2f}/month")
            
            if unused.get("unused_elastic_ips"):
                output.append(f"\n    Unused Elastic IPs: {len(unused['unused_elastic_ips'])}")
                for eip in unused["unused_elastic_ips"][:5]:
                    output.append(f"      • {eip['public_ip']} - ${eip['estimated_monthly_cost']:.2f}/month")
            
            if unused.get("stopped_instances"):
                output.append(f"\n    Stopped Instances: {len(unused['stopped_instances'])}")
                for inst in unused["stopped_instances"][:5]:
                    output.append(f"      • {inst['instance_id']} ({inst['instance_type']})")
        
        elif provider == "azure":
            if unused.get("unused_disks"):
                output.append(f"\n    Unused Disks: {len(unused['unused_disks'])}")
                for disk in unused["unused_disks"][:5]:
                    output.append(f"      • {disk['disk_name']}: {disk['size_gb']}GB - ${disk['estimated_monthly_cost']:.2f}/month")
    
    if "oversized" in analysis:
        oversized = analysis["oversized"]
        if oversized.get("oversized_instances"):
            output.append(f"\n Oversized Resources:")
            output.append(f"   Potential savings: ${oversized.get('potential_savings', 0):.2f}/month")
            output.append(f"\n   Right-sizing Opportunities: {len(oversized['oversized_instances'])}")
            for inst in oversized["oversized_instances"][:5]:
                output.append(f"      • {inst['instance_id']}: {inst['current_type']} → {inst['recommended_type']}")
                output.append(f"        Savings: ${inst['monthly_savings']:.2f}/month")
    
    if "recommendations" in analysis:
        recommendations = analysis["recommendations"]
        if recommendations:
            output.append(f"\n Recommendations ({len(recommendations)}):")
            for rec in recommendations:
                output.append(f"\n   [{rec['priority'].upper()}] {rec['category']}")
                output.append(f"      Finding: {rec['finding']}")
                output.append(f"      Action: {rec['action']}")
                output.append(f"      Potential Savings: ${rec['potential_savings']:.2f}/month")
    
    if "summary" in analysis:
        summary = analysis["summary"]
        output.append(f"\n Summary:")
        output.append(f"   Total potential monthly savings: ${summary.get('total_savings', 0):.2f}")
        output.append(f"   Total annual savings: ${summary.get('annual_savings', 0):.2f}")
    
    return "\n".join(output)


def handle_call(input_data):
    cloud_provider = input_data.get("cloud_provider", "aws").lower()
    analysis_type = input_data.get("analysis_type", "all")
    region = input_data.get("region", "all")
    
    if cloud_provider not in ["aws", "azure"]:
        return {"status": "error", "message": "cloud_provider must be 'aws' or 'azure'"}
    
    try:
        analysis = {
            "status": "success",
            "cloud_provider": cloud_provider,
            "analysis_type": analysis_type,
            "timestamp": datetime.now().isoformat()
        }
        
        if cloud_provider == "aws":
            if analysis_type in ["unused_resources", "all"]:
                analysis["unused_resources"] = find_unused_aws_resources(region)
            
            if analysis_type in ["oversized", "all"]:
                analysis["oversized"] = find_oversized_aws_resources()
            
            if analysis_type in ["recommendations", "all"]:
                unused = analysis.get("unused_resources", {})
                oversized = analysis.get("oversized", {})
                analysis["recommendations"] = generate_aws_recommendations(unused, oversized)
        
        elif cloud_provider == "azure":
            if analysis_type in ["unused_resources", "all"]:
                analysis["unused_resources"] = analyze_azure_costs()
        
        total_savings = 0.0
        if "unused_resources" in analysis:
            total_savings += analysis["unused_resources"].get("total_waste_estimate", 0)
        if "oversized" in analysis:
            total_savings += analysis["oversized"].get("potential_savings", 0)
        
        analysis["summary"] = {
            "total_savings": round(total_savings, 2),
            "annual_savings": round(total_savings * 12, 2)
        }
        
        formatted_report = format_cost_report(analysis, cloud_provider)
        analysis["report"] = formatted_report
        
        return analysis
        
    except Exception as error:
        return {"status": "error", "message": f"Error analyzing cloud costs: {error}"}