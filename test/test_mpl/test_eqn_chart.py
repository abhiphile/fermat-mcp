import matplotlib

matplotlib.use("Agg")
from fastmcp.utilities.types import Image as FastImage
from fastmcp.exceptions import ToolError
import pytest

from fmcp.mpl_mcp.core.eqn_chart import eqn_chart


def test_eqn_chart_single_and_multiple():
    img1 = eqn_chart("x**2", x_min=0, x_max=2, num_points=50, dpi=80)
    assert isinstance(img1, FastImage)
    assert img1.data is not None, "eqn_chart returned FastImage with None data"
    assert img1.data[:8] == b"\x89PNG\r\n\x1a\n"

    img2 = eqn_chart(["x", "x**2"], x_min=0, x_max=3, num_points=30, dpi=80)
    assert isinstance(img2, FastImage)
    assert img2.data is not None, "eqn_chart returned FastImage with None data for multiple equations"
    assert img2.data[:8] == b"\x89PNG\r\n\x1a\n"


def test_eqn_chart_does_not_write_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    destination = tmp_path / "equation_plot.png"
    destination.write_bytes(b"existing file")

    image = eqn_chart("x", save=False, dpi=40)
    assert image.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert destination.read_bytes() == b"existing file"

    with pytest.raises(ValueError, match="Saving plots to disk is not supported"):
        eqn_chart("x", save=True, dpi=40)
    assert destination.read_bytes() == b"existing file"


@pytest.mark.asyncio
async def test_mcp_eqn_chart_rejects_file_save(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ToolError, match="Saving plots to disk is not supported"):
        await client.call_tool(
            "mpl_mcp_eqn_chart", {"equations": "x", "save": True}
        )
    assert not (tmp_path / "equation_plot.png").exists()
