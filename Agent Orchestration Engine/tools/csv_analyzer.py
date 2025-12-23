import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Any

tool_definition = {
    "name": "csv_analyzer",
    "description": "Analyze CSV files for data quality, statistics, missing values, duplicates, and anomalies. Provides comprehensive data profiling for datasets. Essential for data validation and quality assurance in data pipelines.",
    "input_schema": {
        "type": "object",
        "properties": {
            "file_path": {
                "type": "string",
                "description": "Path to CSV file to analyze"
            },
            "analysis_type": {
                "type": "string",
                "description": "Type of analysis: 'basic', 'quality', 'statistics', or 'all'",
                "enum": ["basic", "quality", "statistics", "all"],
                "default": "all"
            },
            "sample_size": {
                "type": "integer",
                "description": "Number of rows to show in preview (default: 5)",
                "default": 5
            }
        },
        "required": ["file_path"]
    }
}


def load_csv_file(file_path: str) -> pd.DataFrame:
    try:
        df = pd.read_csv(file_path)
        return df
    except Exception as error:
        raise Exception(f"Failed to load CSV: {error}")


def get_basic_info(df: pd.DataFrame, sample_size: int) -> Dict:
    basic_info = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "column_names": df.columns.tolist(),
        "memory_usage_mb": round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
        "data_types": df.dtypes.astype(str).to_dict()
    }
    
    if len(df) > 0:
        basic_info["first_rows"] = df.head(sample_size).to_dict(orient="records")
        basic_info["last_rows"] = df.tail(sample_size).to_dict(orient="records")
    
    return basic_info


def analyze_data_quality(df: pd.DataFrame) -> Dict:
    quality_report = {
        "missing_values": {},
        "duplicate_rows": 0,
        "column_quality": {}
    }
    
    total_rows = len(df)
    
    for column in df.columns:
        missing_count = df[column].isna().sum()
        missing_percentage = round((missing_count / total_rows) * 100, 2) if total_rows > 0 else 0
        
        quality_report["missing_values"][column] = {
            "count": int(missing_count),
            "percentage": missing_percentage
        }
        
        unique_count = df[column].nunique()
        unique_percentage = round((unique_count / total_rows) * 100, 2) if total_rows > 0 else 0
        
        quality_report["column_quality"][column] = {
            "unique_values": int(unique_count),
            "unique_percentage": unique_percentage,
            "data_type": str(df[column].dtype)
        }
    
    quality_report["duplicate_rows"] = int(df.duplicated().sum())
    quality_report["duplicate_percentage"] = round((quality_report["duplicate_rows"] / total_rows) * 100, 2) if total_rows > 0 else 0
    
    total_missing = sum(item["count"] for item in quality_report["missing_values"].values())
    total_cells = total_rows * len(df.columns)
    quality_report["overall_completeness"] = round(((total_cells - total_missing) / total_cells) * 100, 2) if total_cells > 0 else 100
    
    return quality_report


def get_statistics(df: pd.DataFrame) -> Dict:
    statistics = {
        "numeric_columns": {},
        "categorical_columns": {}
    }
    
    numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
    categorical_columns = df.select_dtypes(include=["object", "category"]).columns.tolist()
    
    for col in numeric_columns:
        col_data = df[col].dropna()
        if len(col_data) > 0:
            statistics["numeric_columns"][col] = {
                "count": int(len(col_data)),
                "mean": round(float(col_data.mean()), 4),
                "median": round(float(col_data.median()), 4),
                "std": round(float(col_data.std()), 4) if len(col_data) > 1 else 0,
                "min": round(float(col_data.min()), 4),
                "max": round(float(col_data.max()), 4),
                "q25": round(float(col_data.quantile(0.25)), 4),
                "q75": round(float(col_data.quantile(0.75)), 4)
            }
            
            q1 = col_data.quantile(0.25)
            q3 = col_data.quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            outliers = col_data[(col_data < lower_bound) | (col_data > upper_bound)]
            statistics["numeric_columns"][col]["outliers_count"] = int(len(outliers))
    
    for col in categorical_columns:
        col_data = df[col].dropna()
        if len(col_data) > 0:
            value_counts = col_data.value_counts()
            top_5 = value_counts.head(5).to_dict()
            
            statistics["categorical_columns"][col] = {
                "unique_values": int(col_data.nunique()),
                "most_common": str(value_counts.index[0]) if len(value_counts) > 0 else None,
                "most_common_count": int(value_counts.iloc[0]) if len(value_counts) > 0 else 0,
                "top_5_values": {str(k): int(v) for k, v in top_5.items()}
            }
    
    return statistics


def detect_issues(df: pd.DataFrame, quality_report: Dict) -> List[Dict]:
    issues = []
    
    for column, info in quality_report["missing_values"].items():
        if info["percentage"] > 50:
            issues.append({
                "severity": "high",
                "type": "missing_data",
                "column": column,
                "message": f"Column '{column}' has {info['percentage']}% missing values"
            })
        elif info["percentage"] > 20:
            issues.append({
                "severity": "medium",
                "type": "missing_data",
                "column": column,
                "message": f"Column '{column}' has {info['percentage']}% missing values"
            })
    
    if quality_report["duplicate_percentage"] > 10:
        issues.append({
            "severity": "high",
            "type": "duplicates",
            "message": f"Dataset contains {quality_report['duplicate_percentage']}% duplicate rows"
        })
    elif quality_report["duplicate_percentage"] > 5:
        issues.append({
            "severity": "medium",
            "type": "duplicates",
            "message": f"Dataset contains {quality_report['duplicate_percentage']}% duplicate rows"
        })
    
    for column, info in quality_report["column_quality"].items():
        if info["unique_values"] == 1:
            issues.append({
                "severity": "low",
                "type": "constant_column",
                "column": column,
                "message": f"Column '{column}' contains only one unique value"
            })
        
        if info["unique_values"] == len(df):
            issues.append({
                "severity": "low",
                "type": "unique_column",
                "column": column,
                "message": f"Column '{column}' has all unique values (possible ID column)"
            })
    
    return issues


def generate_recommendations(issues: List[Dict], quality_report: Dict) -> List[str]:
    recommendations = []
    
    high_missing_columns = [
        col for col, info in quality_report["missing_values"].items()
        if info["percentage"] > 50
    ]
    if high_missing_columns:
        recommendations.append(f"Consider removing columns with >50% missing data: {', '.join(high_missing_columns)}")
    
    if quality_report["duplicate_rows"] > 0:
        recommendations.append(f"Remove {quality_report['duplicate_rows']} duplicate rows using df.drop_duplicates()")
    
    constant_columns = [
        issue["column"] for issue in issues
        if issue["type"] == "constant_column"
    ]
    if constant_columns:
        recommendations.append(f"Consider removing constant columns (no variance): {', '.join(constant_columns)}")
    
    if quality_report["overall_completeness"] < 80:
        recommendations.append("Overall data completeness is below 80%. Investigate missing data patterns.")
    
    return recommendations


def handle_call(input_data):
    file_path = input_data.get("file_path")
    analysis_type = input_data.get("analysis_type", "all")
    sample_size = input_data.get("sample_size", 5)
    
    if not file_path:
        return {
            "status": "error",
            "message": "No file path provided"
        }
    
    if not Path(file_path).exists():
        return {
            "status": "error",
            "message": f"File not found: {file_path}"
        }
    
    try:
        df = load_csv_file(file_path)
        
        result = {
            "status": "success",
            "file": file_path
        }
        
        if analysis_type in ["basic", "all"]:
            result["basic_info"] = get_basic_info(df, sample_size)
        
        if analysis_type in ["quality", "all"]:
            result["quality_report"] = analyze_data_quality(df)
        
        if analysis_type in ["statistics", "all"]:
            result["statistics"] = get_statistics(df)
        
        if analysis_type == "all":
            result["issues"] = detect_issues(df, result["quality_report"])
            result["recommendations"] = generate_recommendations(result["issues"], result["quality_report"])
            result["summary"] = {
                "total_issues": len(result["issues"]),
                "critical_issues": sum(1 for i in result["issues"] if i["severity"] == "high"),
                "data_quality_score": result["quality_report"]["overall_completeness"]
            }
        
        return result
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error analyzing CSV: {error}"
        }