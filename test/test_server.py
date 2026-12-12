import asyncio
import base64
import os
import shutil
import subprocess
import sysconfig

from fastmcp import Client
from fastmcp.client.transports import StdioTransport
import pytest


EXPECTED_TOOLS = {
    "mpl_mcp_eqn_chart",
    "mpl_mcp_plot_barchart",
    "mpl_mcp_plot_chart",
    "mpl_mcp_plot_scatter",
    "mpl_mcp_plot_stack",
    "mpl_mcp_plot_stem",
    "numpy_mcp_matlib_operation",
    "numpy_mcp_numerical_operation",
    "sympy_mcp_algebra_operation",
    "sympy_mcp_calculus_operation",
    "sympy_mcp_equation_operation",
    "sympy_mcp_matrix_operation",
}


@pytest.mark.asyncio
async def test_server_initialization(client):
    """Tests that the main fmcp server initializes correctly and all sub-servers are mounted."""
    tools = await client.list_tools()
    assert {tool.name for tool in tools} == EXPECTED_TOOLS


def test_invalid_transport_is_rejected():
    executable = shutil.which("fermat-mcp", path=sysconfig.get_path("scripts"))
    assert executable is not None
    env = os.environ.copy()
    env["FERMAT_MCP_TRANSPORT"] = "invalid"
    result = subprocess.run(
        [executable], env=env, capture_output=True, text=True, timeout=30
    )
    assert result.returncode != 0
    assert "Unsupported transport" in result.stderr


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["legacy", "2026-07-28"])
@pytest.mark.parametrize("transport", ["stdio", "http"])
async def test_server_transports(mode, transport, unused_tcp_port):
    executable = shutil.which("fermat-mcp", path=sysconfig.get_path("scripts"))
    assert executable is not None
    process = None
    if transport == "http":
        env = os.environ.copy()
        env.update(
            FERMAT_MCP_TRANSPORT="http",
            HOST="127.0.0.1",
            PORT=str(unused_tcp_port),
            MPLBACKEND="Agg",
        )
        process = await asyncio.create_subprocess_exec(
            executable,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        target = f"http://127.0.0.1:{unused_tcp_port}/mcp"
    else:
        target = StdioTransport(
            executable, args=[], env={"MPLBACKEND": "Agg"}, keep_alive=False
        )

    try:
        if process is not None:
            for _ in range(100):
                if process.returncode is not None:
                    pytest.fail(f"HTTP server exited with {process.returncode}")
                try:
                    _, writer = await asyncio.open_connection(
                        "127.0.0.1", unused_tcp_port
                    )
                except ConnectionRefusedError:
                    await asyncio.sleep(0.1)
                else:
                    writer.close()
                    await writer.wait_closed()
                    break
            else:
                pytest.fail("HTTP server did not start")

        async with Client(target, mode=mode) as client:
            assert {tool.name for tool in await client.list_tools()} == EXPECTED_TOOLS
            result = await client.call_tool(
                "numpy_mcp_numerical_operation",
                {"operation": "add", "a": [1, 2], "b": [3, 4]},
            )
            assert result.data == [4, 6]
            symbolic = await client.call_tool(
                "sympy_mcp_algebra_operation",
                {"operation": "expand", "expr": "(x + 1)**2"},
            )
            assert "x**2" in str(symbolic) and "2*x" in str(symbolic)
            image = await client.call_tool(
                "mpl_mcp_plot_barchart", {"values": [1, 2], "dpi": 40}
            )
            assert image.content[0].type == "image"
            assert image.content[0].mime_type == "image/png"
            assert base64.b64decode(image.content[0].data).startswith(b"\x89PNG\r\n\x1a\n")
    finally:
        if process is not None and process.returncode is None:
            process.terminate()
            await process.wait()
