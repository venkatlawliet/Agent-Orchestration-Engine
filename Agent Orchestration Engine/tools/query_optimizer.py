import re
from typing import Dict, List, Optional

try:
    import sqlparse
    from sqlparse.sql import IdentifierList, Identifier, Where, Comparison
    from sqlparse.tokens import Keyword, DML
    SQLPARSE_AVAILABLE = True
except ImportError:
    SQLPARSE_AVAILABLE = False

tool_definition = {
    "name": "query_optimizer",
    "description": "Analyze SQL queries for performance issues and suggest optimizations. Detects missing indexes, N+1 queries, inefficient JOINs, and provides actionable recommendations to improve database performance.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "SQL query to analyze and optimize"
            },
            "database_type": {
                "type": "string",
                "description": "Database type: 'postgresql', 'mysql', 'sqlite', or 'generic'",
                "enum": ["postgresql", "mysql", "sqlite", "generic"],
                "default": "generic"
            }
        },
        "required": ["query"]
    }
}


def parse_query(query: str) -> Dict:
    if not SQLPARSE_AVAILABLE:
        return {
            "error": "sqlparse_not_installed",
            "message": "sqlparse library not installed. Run: pip install sqlparse"
        }
    
    try:
        parsed = sqlparse.parse(query)
        if not parsed:
            return {"error": "empty_query", "message": "No valid SQL query found"}
        
        statement = parsed[0]
        
        query_info = {
            "type": statement.get_type(),
            "tables": extract_tables(statement),
            "columns": extract_columns(statement),
            "where_clauses": extract_where_clauses(statement),
            "joins": extract_joins(statement),
            "has_subquery": has_subquery(statement),
            "formatted": sqlparse.format(query, reindent=True, keyword_case='upper')
        }
        
        return query_info
        
    except Exception as e:
        return {"error": "parse_failed", "message": f"Failed to parse query: {str(e)}"}


def extract_tables(statement) -> List[str]:
    tables = []
    from_seen = False
    
    for token in statement.tokens:
        if from_seen:
            if isinstance(token, IdentifierList):
                for identifier in token.get_identifiers():
                    tables.append(str(identifier.get_real_name()))
            elif isinstance(token, Identifier):
                tables.append(str(token.get_real_name()))
            elif token.ttype is Keyword:
                break
        
        if token.ttype is Keyword and token.value.upper() == 'FROM':
            from_seen = True
    
    return tables


def extract_columns(statement) -> List[str]:
    columns = []
    select_seen = False
    
    for token in statement.tokens:
        if select_seen:
            if isinstance(token, IdentifierList):
                for identifier in token.get_identifiers():
                    columns.append(str(identifier))
            elif isinstance(token, Identifier):
                columns.append(str(token))
            elif token.ttype is Keyword:
                break
        
        if token.ttype is DML and token.value.upper() == 'SELECT':
            select_seen = True
    
    return columns


def extract_where_clauses(statement) -> List[str]:
    where_clauses = []
    
    for token in statement.tokens:
        if isinstance(token, Where):
            where_clauses.append(str(token).strip())
    
    return where_clauses


def extract_joins(statement) -> List[Dict]:
    joins = []
    query_str = str(statement).upper()
    
    join_types = ['INNER JOIN', 'LEFT JOIN', 'RIGHT JOIN', 'FULL JOIN', 'CROSS JOIN', 'JOIN']
    
    for join_type in join_types:
        if join_type in query_str:
            joins.append({"type": join_type, "found": True})
    
    return joins


def has_subquery(statement) -> bool:
    query_str = str(statement).upper()
    return 'SELECT' in query_str[query_str.find('SELECT') + 6:]


def analyze_performance_issues(query_info: Dict, query: str) -> List[Dict]:
    issues = []
    query_upper = query.upper()
    
    if '*' in query_info.get('columns', []):
        issues.append({
            "type": "select_star",
            "severity": "medium",
            "message": "Using SELECT * retrieves all columns, which may be inefficient",
            "recommendation": "Select only the columns you need: SELECT col1, col2 FROM table",
            "impact": "Reduces network traffic and memory usage"
        })
    
    where_clauses = query_info.get('where_clauses', [])
    if where_clauses:
        for clause in where_clauses:
            if 'LIKE' in clause.upper() and clause.strip().startswith("LIKE '%"):
                issues.append({
                    "type": "leading_wildcard",
                    "severity": "high",
                    "message": "LIKE with leading wildcard (LIKE '%...') cannot use indexes",
                    "recommendation": "Avoid leading wildcards or use full-text search",
                    "impact": "Forces full table scan"
                })
            
            if 'OR' in clause.upper():
                issues.append({
                    "type": "or_condition",
                    "severity": "medium",
                    "message": "OR conditions can prevent index usage",
                    "recommendation": "Consider using UNION or IN clause instead",
                    "impact": "May cause inefficient query execution"
                })
    
    if not where_clauses and 'WHERE' not in query_upper:
        if query_info.get('type') == 'SELECT':
            issues.append({
                "type": "missing_where",
                "severity": "high",
                "message": "SELECT without WHERE clause will scan entire table",
                "recommendation": "Add WHERE clause to filter results, or add LIMIT",
                "impact": "Full table scan on large tables"
            })
    
    if len(query_info.get('joins', [])) > 3:
        issues.append({
            "type": "multiple_joins",
            "severity": "medium",
            "message": f"Query has {len(query_info['joins'])} joins",
            "recommendation": "Review if all joins are necessary, consider denormalization",
            "impact": "Complex joins can be slow on large datasets"
        })
    
    if query_info.get('has_subquery'):
        issues.append({
            "type": "subquery",
            "severity": "medium",
            "message": "Query contains subquery",
            "recommendation": "Consider using JOIN instead of subquery for better performance",
            "impact": "Subqueries may execute multiple times"
        })
    
    if 'ORDER BY' in query_upper and 'WHERE' not in query_upper:
        issues.append({
            "type": "order_without_filter",
            "severity": "low",
            "message": "ORDER BY on unfiltered results",
            "recommendation": "Ensure there's an index on the ORDER BY column",
            "impact": "Sorting large result sets is expensive"
        })
    
    if 'DISTINCT' in query_upper:
        issues.append({
            "type": "distinct_usage",
            "severity": "low",
            "message": "Using DISTINCT requires sorting/grouping",
            "recommendation": "Verify if DISTINCT is necessary, fix data issues if possible",
            "impact": "Adds overhead for deduplication"
        })
    
    if re.search(r'WHERE.*\(.*SELECT', query_upper):
        issues.append({
            "type": "correlated_subquery",
            "severity": "high",
            "message": "Correlated subquery detected",
            "recommendation": "Rewrite as JOIN for better performance",
            "impact": "Subquery executes once per outer row (N+1 problem)"
        })
    
    if 'UNION' in query_upper and 'UNION ALL' not in query_upper:
        issues.append({
            "type": "union_without_all",
            "severity": "low",
            "message": "UNION without ALL removes duplicates",
            "recommendation": "Use UNION ALL if duplicates are acceptable",
            "impact": "UNION is slower than UNION ALL"
        })
    
    return issues


def suggest_indexes(query_info: Dict, query: str) -> List[Dict]:
    suggestions = []
    
    where_clauses = query_info.get('where_clauses', [])
    if where_clauses:
        for clause in where_clauses:
            clause_upper = clause.upper()
            
            column_match = re.search(r'WHERE\s+(\w+)', clause_upper)
            if column_match:
                column = column_match.group(1)
                suggestions.append({
                    "type": "index_on_where",
                    "column": column,
                    "reason": "Column used in WHERE clause",
                    "sql": f"CREATE INDEX idx_{column.lower()} ON {query_info['tables'][0] if query_info.get('tables') else 'table_name'}({column.lower()});"
                })
    
    if 'ORDER BY' in query.upper():
        order_match = re.search(r'ORDER BY\s+(\w+)', query.upper())
        if order_match:
            column = order_match.group(1)
            suggestions.append({
                "type": "index_on_order",
                "column": column,
                "reason": "Column used in ORDER BY clause",
                "sql": f"CREATE INDEX idx_{column.lower()} ON {query_info['tables'][0] if query_info.get('tables') else 'table_name'}({column.lower()});"
            })
    
    joins = query_info.get('joins', [])
    if joins:
        join_match = re.search(r'ON\s+(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)', query.upper())
        if join_match:
            table1, col1, table2, col2 = join_match.groups()
            suggestions.append({
                "type": "index_on_join",
                "column": f"{col1}, {col2}",
                "reason": "Columns used in JOIN condition",
                "sql": f"CREATE INDEX idx_{col1.lower()} ON {table1.lower()}({col1.lower()});\nCREATE INDEX idx_{col2.lower()} ON {table2.lower()}({col2.lower()});"
            })
    
    return suggestions


def generate_optimization_tips(query_info: Dict, database_type: str) -> List[str]:
    tips = []
    
    tips.append(" General Optimization Tips:")
    tips.append("  • Use EXPLAIN or EXPLAIN ANALYZE to understand query execution plan")
    tips.append("  • Ensure statistics are up-to-date (ANALYZE TABLE in MySQL, VACUUM ANALYZE in PostgreSQL)")
    tips.append("  • Monitor slow query logs to identify problematic queries")
    
    if database_type == "postgresql":
        tips.append("\n PostgreSQL Specific:")
        tips.append("  • Use pg_stat_statements extension to track query performance")
        tips.append("  • Consider partial indexes for frequently filtered queries")
        tips.append("  • Use EXPLAIN (ANALYZE, BUFFERS) for detailed execution info")
    
    elif database_type == "mysql":
        tips.append("\n MySQL Specific:")
        tips.append("  • Use EXPLAIN with FORMAT=JSON for detailed output")
        tips.append("  • Check if query cache is beneficial (MySQL 5.x)")
        tips.append("  • Consider using covering indexes")
    
    if len(query_info.get('tables', [])) > 1:
        tips.append("\n Join Optimization:")
        tips.append("  • Ensure foreign key columns are indexed")
        tips.append("  • Join on indexed columns when possible")
        tips.append("  • Consider join order (smaller tables first)")
    
    return tips


def format_optimization_report(query_info: Dict, issues: List[Dict], suggestions: List[Dict], tips: List[str]) -> str:
    output = []
    output.append(" SQL Query Optimization Report")
    output.append("=" * 70)
    
    output.append(f"\n Query Type: {query_info.get('type', 'UNKNOWN')}")
    
    if query_info.get('tables'):
        output.append(f" Tables: {', '.join(query_info['tables'])}")
    
    if query_info.get('joins'):
        output.append(f" Joins: {len(query_info['joins'])} detected")
    
    if query_info.get('has_subquery'):
        output.append("  Contains subquery")
    
    if issues:
        output.append(f"\n  Performance Issues Found: {len(issues)}")
        for i, issue in enumerate(issues, 1):
            severity_icon = "" if issue['severity'] == 'high' else "" if issue['severity'] == 'medium' else "🟢"
            output.append(f"\n{i}. {severity_icon} [{issue['severity'].upper()}] {issue['type']}")
            output.append(f"   Problem: {issue['message']}")
            output.append(f"   Fix: {issue['recommendation']}")
            output.append(f"   Impact: {issue['impact']}")
    else:
        output.append("\n No major performance issues detected")
    
    if suggestions:
        output.append(f"\n Index Suggestions: {len(suggestions)}")
        for i, suggestion in enumerate(suggestions, 1):
            output.append(f"\n{i}. {suggestion['type']}: {suggestion['column']}")
            output.append(f"   Reason: {suggestion['reason']}")
            output.append(f"   SQL: {suggestion['sql']}")
    
    if tips:
        output.append("\n" + "\n".join(tips))
    
    if query_info.get('formatted'):
        output.append("\n Formatted Query:")
        output.append("```sql")
        output.append(query_info['formatted'])
        output.append("```")
    
    return "\n".join(output)


def handle_call(input_data):
    query = input_data.get("query")
    database_type = input_data.get("database_type", "generic")
    
    if not query:
        return {"status": "error", "message": "query is required"}
    
    if not SQLPARSE_AVAILABLE:
        return {
            "status": "error",
            "message": "sqlparse library not installed. Install with: pip install sqlparse"
        }
    
    try:
        query_info = parse_query(query)
        
        if "error" in query_info:
            return {
                "status": "error",
                "message": query_info.get("message", "Query parsing failed")
            }
        
        issues = analyze_performance_issues(query_info, query)
        
        suggestions = suggest_indexes(query_info, query)
        
        tips = generate_optimization_tips(query_info, database_type)
        
        report = format_optimization_report(query_info, issues, suggestions, tips)
        
        return {
            "status": "success",
            "query_info": query_info,
            "issues": issues,
            "index_suggestions": suggestions,
            "optimization_tips": tips,
            "report": report,
            "summary": {
                "total_issues": len(issues),
                "high_severity": len([i for i in issues if i['severity'] == 'high']),
                "medium_severity": len([i for i in issues if i['severity'] == 'medium']),
                "low_severity": len([i for i in issues if i['severity'] == 'low']),
                "index_suggestions": len(suggestions)
            }
        }
        
    except Exception as error:
        return {
            "status": "error",
            "message": f"Error analyzing query: {str(error)}"
        }