import pytest
import shlex
from fastmcp.exceptions import ToolError

from fmcp.math_parser import MAX_EXPRESSION_LENGTH, parse_expression
from fmcp.mpl_mcp.core.eqn_chart import eqn_chart
from fmcp.sympy_mcp.core.algebra import algebra_operation
from fmcp.sympy_mcp.core.calculus import calculus_operation
from fmcp.sympy_mcp.core.equations import equation_operation
from fmcp.sympy_mcp.core.matrices import matrix_operation
from fmcp.sympy_mcp.core.sets import set_operation


@pytest.mark.parametrize(
    "call",
    [
        lambda p: eqn_chart(p),
        lambda p: algebra_operation("simplify", p),
        lambda p: algebra_operation("collect", "x + 1", syms=p),
        lambda p: calculus_operation("diff", p, "x"),
        lambda p: calculus_operation("diff", "x", p),
        lambda p: calculus_operation("integrate", "x", "x", lower=p, upper=1),
        lambda p: calculus_operation("limit", "x", "x", point=p),
        lambda p: equation_operation("solve", p, "x"),
        lambda p: equation_operation("solve", "x", p),
        lambda p: equation_operation("solve", "x", "x", domain=p),
        lambda p: matrix_operation("create", [[p]]),
        lambda p: matrix_operation("create", p),
        lambda p: set_operation("finiteset", [p]),
        lambda p: set_operation("interval", start=p, end=1),
    ],
)
def test_expressions_cannot_execute_code(call, tmp_path):
    marker = tmp_path / "executed"
    payload = f"__import__('pathlib').Path({str(marker)!r}).write_text('executed')"
    with pytest.raises(ValueError):
        call(payload)
    assert not marker.exists()


def test_eqn_chart_rejects_cve_payload(tmp_path):
    marker = tmp_path / "executed"
    command = f"touch {shlex.quote(str(marker))}"
    payload = f"__import__('o'+'s').__dict__['system']({command!r})"
    with pytest.raises(ValueError):
        eqn_chart(payload)
    assert not marker.exists()


@pytest.mark.parametrize(
    "expression",
    [
        "x.__class__",
        "x[0]",
        "[x for x in (1, 2)]",
        "sin(x, evaluate=False)",
        "__import__('os')",
        "x" * (MAX_EXPRESSION_LENGTH + 1),
        "2**1001",
        "2**(2**1000)",
    ],
)
def test_rejects_unsafe_or_excessive_expression(expression):
    with pytest.raises(ValueError):
        parse_expression(expression)


def test_supported_mathematics():
    assert algebra_operation("expand", "(x + 1)^2") == "x**2 + 2*x + 1"
    assert algebra_operation("collect", "x*y + x", "x") == "x*(y + 1)"
    assert calculus_operation("diff", "sin(x) + x**2", "x") == "2*x + cos(x)"
    assert calculus_operation("integrate", "x", "x", lower="0", upper="1") == "1/2"
    assert equation_operation("solve", "Eq(x**2, 1)", "x") == "[(-1,), (1,)]"
    assert (
        equation_operation("linsolve", ["x+y=1", "x-y=0"], ["x", "y"]) == "[(1/2, 1/2)]"
    )
    assert "1" in equation_operation("solveset", "x**2 - 1", "x", domain="S.Reals")
    assert matrix_operation("det", [["x", 1], [1, "x"]]) == "x**2 - 1"
    assert eqn_chart(["sin(x)", "2"], dpi=40).data.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool, arguments",
    [
        ("mpl_mcp_eqn_chart", {"equations": "__import__('os').getcwd()"}),
        (
            "sympy_mcp_algebra_operation",
            {"operation": "simplify", "expr": "__import__('os').getcwd()"},
        ),
        (
            "sympy_mcp_matrix_operation",
            {"operation": "create", "data": [["__import__('os').getcwd()"]]},
        ),
    ],
)
async def test_mcp_rejects_unsafe_expressions(client, tool, arguments):
    with pytest.raises(ToolError):
        await client.call_tool(tool, arguments)
