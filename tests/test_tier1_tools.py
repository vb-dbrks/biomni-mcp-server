"""Tests for Tier 1 in-app tools (mocked subprocess)."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from src.tool_wrapper import format_error, format_tool_result, safe_execute


@pytest.mark.asyncio
async def test_safe_execute_success():
    """Test safe_execute with a simple command."""
    result = await safe_execute(["echo", "hello"])
    assert result.stdout.strip() == "hello"
    assert result.returncode == 0


@pytest.mark.asyncio
async def test_safe_execute_failure():
    """Test safe_execute raises on non-zero exit."""
    with pytest.raises(subprocess.CalledProcessError):
        await safe_execute(["false"])


@pytest.mark.asyncio
async def test_safe_execute_timeout():
    """Test safe_execute respects timeout."""
    with pytest.raises(subprocess.TimeoutExpired):
        await safe_execute(["sleep", "10"], timeout=1)


def test_format_tool_result():
    result = format_tool_result(
        "Test Tool",
        stdout="output data",
        output_path="/Volumes/test/output.txt",
    )
    assert "## Test Tool" in result
    assert "output data" in result
    assert "/Volumes/test/output.txt" in result


def test_format_error_called_process():
    err = subprocess.CalledProcessError(1, "cmd", stderr="bad input")
    msg = format_error("MyTool", err)
    assert "MyTool failed" in msg
    assert "bad input" in msg


def test_format_error_timeout():
    err = subprocess.TimeoutExpired("cmd", 60)
    msg = format_error("MyTool", err)
    assert "timed out" in msg
    assert "60" in msg


# ── Circular dichroism analysis (pure-Python, Tier 1) ──────────────────────

def test_cd_znf706_bundled_example_alpha_helical():
    """The bundled Znf706 example classifies as alpha-helical with Tm ~52 C."""
    from src.tools.tier1_biochem import _EXAMPLES, _analyze_cd

    ex = _EXAMPLES["znf706"]
    report = _analyze_cd(
        "Znf706", "protein",
        ex["wavelength_data"], ex["cd_signal_data"],
        ex["temperature_data"], ex["thermal_cd_data"],
    )
    assert "predominantly alpha-helical" in report
    assert "52.0 deg C" in report
    assert "highly cooperative" in report


def test_cd_length_mismatch_returns_error():
    from src.tools.tier1_biochem import _analyze_cd

    out = _analyze_cd("X", "protein", [190.0, 191.0], [1.0], [], [])
    assert "same length" in out


def test_cd_nucleic_acid_gquadruplex():
    from src.tools.tier1_biochem import _analyze_cd

    # positive peak in 290-300 nm => G-quadruplex
    wl = [270.0, 280.0, 295.0]
    cd = [-100.0, -50.0, 200.0]
    out = _analyze_cd("G4", "nucleic_acid", wl, cd, [], [])
    assert "G-quadruplex" in out
