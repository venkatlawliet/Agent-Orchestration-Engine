import sympy as sp
from sympy import symbols, solve, factor, expand, simplify, limit, diff, integrate

tool_definition = {
    "name": "sympy",
    "description": (
        "Perform symbolic mathematical computations using SymPy library. "
        "Supports algebraic operations, equation solving, calculus (limits, derivatives, integrals), "
        "series expansions, and matrix operations. Performs exact symbolic computation, not numerical approximation.\n\n"
        "Supported operations: solve, factor, expand, simplify, limit, differentiate, integrate, series, matrix\n\n"
        "Example expressions: 'x**2 + 2*x + 1', 'sin(x)/x', '[[1, 2], [3, 4]]' (for matrices)"
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "Mathematical operation to perform",
                "enum": [
                    "solve",
                    "factor",
                    "expand",
                    "simplify",
                    "limit",
                    "differentiate",
                    "integrate",
                    "series",
                    "matrix",
                ],
            },
            "expression": {
                "type": "string",
                "description": "Mathematical expression as a Python string",
            },
            "variables": {
                "type": "string",
                "description": "Comma-separated variable names (default: 'x')",
                "default": "x",
            },
            "assumptions": {
                "type": "string",
                "description": "Variable assumptions: 'positive', 'real', 'integer' (comma-separated)",
                "default": "",
            },
            "point": {
                "type": "string",
                "description": "Limit evaluation point: '0', 'oo', '-oo' (limit operation only)",
                "default": "",
            },
        },
        "required": ["operation", "expression"],
    },
}


def handle_call(input_data):
    math_operation = input_data["operation"]
    expression_string = input_data["expression"]
    variables_string = input_data.get("variables", "x")
    assumptions_string = input_data.get("assumptions", "")
    limit_point_string = input_data.get("point", "")

    try:
        variable_names = [name.strip() for name in variables_string.split(",")]
        symbolic_variables = {}

        variable_assumptions = {}
        if assumptions_string:
            assumption_items = [item.strip() for item in assumptions_string.split(",")]
            for assumption_type in assumption_items:
                if assumption_type == "positive":
                    variable_assumptions["positive"] = True
                elif assumption_type == "real":
                    variable_assumptions["real"] = True
                elif assumption_type == "integer":
                    variable_assumptions["integer"] = True

        for variable_name in variable_names:
            symbolic_variables[variable_name] = symbols(variable_name, **variable_assumptions)

        primary_variable = symbolic_variables.get(variable_names[0], symbols("x"))

        parsed_expression = sp.sympify(expression_string, locals=symbolic_variables)

        if math_operation == "solve":
            computation_result = solve(parsed_expression, primary_variable)
            return f"Solutions: {computation_result}"

        elif math_operation == "factor":
            computation_result = factor(parsed_expression)
            return f"Factorized: {computation_result}"

        elif math_operation == "expand":
            computation_result = expand(parsed_expression)
            return f"Expanded: {computation_result}"

        elif math_operation == "simplify":
            computation_result = simplify(parsed_expression)
            return f"Simplified: {computation_result}"

        elif math_operation == "limit":
            if limit_point_string == "oo" or limit_point_string == "infinity":
                evaluation_point = sp.oo
            elif limit_point_string == "-oo" or limit_point_string == "-infinity":
                evaluation_point = -sp.oo
            else:
                evaluation_point = float(limit_point_string) if limit_point_string else 0

            computation_result = limit(parsed_expression, primary_variable, evaluation_point)
            return f"Limit as {primary_variable} → {evaluation_point}: {computation_result}"

        elif math_operation == "differentiate":
            computation_result = diff(parsed_expression, primary_variable)
            return f"Derivative with respect to {primary_variable}: {computation_result}"

        elif math_operation == "integrate":
            computation_result = integrate(parsed_expression, primary_variable)
            return f"Indefinite integral with respect to {primary_variable}: {computation_result}"

        elif math_operation == "series":
            computation_result = parsed_expression.series(primary_variable, n=5)
            return f"Series expansion around {primary_variable}=0: {computation_result}"

        elif math_operation == "matrix":
            try:
                matrix_object = sp.Matrix(eval(expression_string))
                matrix_determinant = matrix_object.det()
                matrix_inverse = matrix_object.inv() if matrix_determinant != 0 else "Singular matrix (no inverse)"
                matrix_eigenvalues = matrix_object.eigenvals()

                return (
                    f"Matrix:\n{matrix_object}\n"
                    f"Determinant: {matrix_determinant}\n"
                    f"Inverse:\n{matrix_inverse}\n"
                    f"Eigenvalues: {matrix_eigenvalues}"
                )
            except:
                return "Invalid matrix format. Use [[a,b],[c,d]] syntax."

        else:
            return f"Unsupported operation: {math_operation}"

    except Exception as math_error:
        return f"Error performing symbolic math operation: {math_error}"