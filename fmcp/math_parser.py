"""Restricted mathematical expression parsing without Python evaluation."""

import ast
import math
import operator
import re
from typing import Any

import numpy as np
import sympy as sp

MAX_EXPRESSION_LENGTH = 1024
MAX_EXPRESSION_NODES = 256
MAX_INTEGER_BITS = 4096
MAX_EXPONENT = 1000

_SYMBOLIC_FUNCTIONS = {
    name: getattr(sp, name)
    for name in (
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "atan",
        "atan2",
        "sinh",
        "cosh",
        "tanh",
        "asinh",
        "acosh",
        "atanh",
        "exp",
        "log",
        "sqrt",
        "Abs",
        "floor",
        "ceiling",
        "sign",
        "Min",
        "Max",
    )
}
_SYMBOLIC_FUNCTIONS["abs"] = sp.Abs
_PLOT_FUNCTIONS = {
    name: getattr(np, name)
    for name in (
        "sin",
        "cos",
        "tan",
        "arcsin",
        "arccos",
        "arctan",
        "arctan2",
        "sinh",
        "cosh",
        "tanh",
        "arcsinh",
        "arccosh",
        "arctanh",
        "exp",
        "log",
        "log10",
        "log2",
        "sqrt",
        "abs",
        "floor",
        "ceil",
    )
}
_PLOT_FUNCTIONS.update(asin=np.arcsin, acos=np.arccos, atan=np.arctan)
_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}


def _check_number(value: Any) -> None:
    if (
        isinstance(value, (int, sp.Integer))
        and int(value).bit_length() > MAX_INTEGER_BITS
    ):
        raise ValueError("Integer in expression is too large")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite numbers are not allowed")


def _evaluate(node: ast.AST, names: dict, functions: dict, symbolic: bool) -> Any:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        _check_number(node.value)
        return (
            sp.Integer(node.value)
            if symbolic and isinstance(node.value, int)
            else (sp.Float(node.value) if symbolic else node.value)
        )
    if isinstance(node, ast.Name):
        if node.id in names:
            return names[node.id]
        if (
            symbolic
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", node.id)
            and "__" not in node.id
        ):
            return sp.Symbol(node.id)
        raise ValueError(f"Unknown name: {node.id}")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _evaluate(node.operand, names, functions, symbolic)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left = _evaluate(node.left, names, functions, symbolic)
        right = _evaluate(node.right, names, functions, symbolic)
        if isinstance(node.op, ast.Pow) and isinstance(right, (int, float, sp.Number)):
            if (isinstance(right, sp.Number) and not right.is_real) or (
                isinstance(right, float) and not math.isfinite(right)
            ):
                raise ValueError("Invalid exponent")
            if abs(right) > MAX_EXPONENT:
                raise ValueError("Exponent is too large")
            if isinstance(left, (int, sp.Integer)) and isinstance(
                right, (int, sp.Integer)
            ):
                if (
                    int(right) > 0
                    and int(left).bit_length() * int(right) > MAX_INTEGER_BITS
                ):
                    raise ValueError("Integer result would be too large")
        result = _OPERATORS[type(node.op)](left, right)
        _check_number(result)
        return result
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.keywords or node.func.id not in functions:
            raise ValueError("Unsupported function or keyword argument")
        args = [_evaluate(arg, names, functions, symbolic) for arg in node.args]
        return functions[node.func.id](*args)
    raise ValueError("Unsupported expression syntax")


def _parse(expression: str, names: dict, functions: dict, symbolic: bool) -> Any:
    if not isinstance(expression, str) or not expression.strip():
        raise ValueError("Expression must be a non-empty string")
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise ValueError("Expression is too long")
    try:
        tree = ast.parse(expression.replace("^", "**").strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid mathematical expression") from exc
    if sum(1 for _ in ast.walk(tree)) > MAX_EXPRESSION_NODES:
        raise ValueError("Expression is too complex")
    try:
        return _evaluate(tree.body, names, functions, symbolic)
    except RecursionError as exc:
        raise ValueError("Expression is too deeply nested") from exc


def parse_expression(value: Any, *, allow_equation: bool = False) -> Any:
    if isinstance(value, str):
        functions = _SYMBOLIC_FUNCTIONS
        if allow_equation:
            functions = {
                **functions,
                "Eq": lambda lhs, rhs: sp.Eq(lhs, rhs, evaluate=False),
            }
        return _parse(
            value, {"pi": sp.pi, "E": sp.E, "I": sp.I, "oo": sp.oo}, functions, True
        )
    if isinstance(value, sp.Expr):
        return value
    if type(value) in (int, float):
        _check_number(value)
        return sp.Integer(value) if isinstance(value, int) else sp.Float(value)
    raise ValueError("Expected a mathematical expression")


def parse_symbol(value: Any) -> sp.Symbol:
    result = parse_expression(value)
    if not isinstance(result, sp.Symbol):
        raise ValueError("Expected a symbol")
    return result


def evaluate_plot_expression(expression: str, x: np.ndarray) -> Any:
    return _parse(expression, {"x": x, "pi": np.pi, "e": np.e}, _PLOT_FUNCTIONS, False)
