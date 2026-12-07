"""秤量計算の道具と、その画面（MCP Apps）の定義を確かめる。"""

from __future__ import annotations

import asyncio

import pytest

from e4m_materials import server


def _tool(name: str):
    tools = asyncio.run(server.mcp.list_tools())
    return next(t for t in tools if t.name == name)


def test_weigh_declares_panel_and_read_only():
    t = _tool("e4m_get_weigh")
    assert t.meta == {"ui": {"resourceUri": server.WEIGH_PANEL_URI}}
    assert t.annotations.readOnlyHint is True
    props = t.inputSchema["properties"]
    # 入力欄の並び（組成 → 質量 → 単位）と、欄の型（anyOf にすると JSON を書く欄になる）
    assert list(props) == ["composition", "mass", "mass_unit"]
    assert props["composition"]["type"] == "string"
    assert props["mass"]["type"] == "number"
    assert props["mass_unit"]["type"] == "string"
    assert props["mass_unit"]["default"] == "g"
    assert t.inputSchema["required"] == ["composition", "mass"]


def test_other_tools_are_unchanged():
    """画面を足したのは秤量計算だけ。ほかの道具の名前は変えない。"""
    tools = asyncio.run(server.mcp.list_tools())
    assert len(tools) == 11
    assert [t.name for t in tools if t.meta] == ["e4m_get_weigh"]


def test_panel_resource_is_mcp_app_html():
    contents = asyncio.run(server.mcp.read_resource(server.WEIGH_PANEL_URI))
    first = list(contents)[0]
    assert first.mime_type == server.PANEL_MIME
    assert "ui/initialize" in first.content
    # 画面は外から何も読み込まず、HTML を文字から組み立てない
    assert "http://" not in first.content and "https://" not in first.content
    assert "innerHTML" not in first.content


def test_weigh_splits_mass_by_composition():
    rows = server.e4m_get_weigh("Al3V", 10)
    assert [r["element"] for r in rows] == ["Al", "V"]
    assert sum(r["value"] for r in rows) == pytest.approx(10)
    # Al3V: Al 3 × 26.98 / (3 × 26.98 + 50.94)
    assert rows[0]["value"] == pytest.approx(6.1375, abs=1e-3)
    assert {r["unit"] for r in rows} == {"gram"}


def test_weigh_accepts_the_old_argument_names_and_units():
    """呼び出しは名前つきの引数で来る。並びを変えても、これまでの呼び方が通ること。"""
    _, structured = asyncio.run(
        server.mcp.call_tool("e4m_get_weigh", {"mass": 500, "mass_unit": "mg", "composition": "Fe2O3"})
    )
    rows = structured["result"]
    assert [r["element"] for r in rows] == ["Fe", "O"]
    assert sum(r["value"] for r in rows) == pytest.approx(500)
    assert rows[0]["unit"] == "milligram"


def test_weigh_rejects_bad_input():
    with pytest.raises(ValueError):
        server.e4m_get_weigh("not a formula !!", 10)
    with pytest.raises(Exception):
        asyncio.run(server.mcp.call_tool("e4m_get_weigh", {"composition": "Al3V", "mass": -1}))
