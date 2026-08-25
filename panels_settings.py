"""The single 'App settings' screen (center slot) -- connection management
(disconnect per workspace) for Databricks Connector. Same convention as
Snowflake Connector's / Splunk Connector's panels_settings.py.

Per ~/UI_INTERFACE_STANDARD.md: the left sidebar never wraps the connect
form in a Card, and disconnect lives here, not the sidebar. The one
secondary "App settings" button sits LAST at the bottom of the sidebar.
No setup instructions are duplicated here that already exist in the
sidebar's connect-form Empty state.
"""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
from handlers_connection import _load_connections


def _connection_row(c: dict) -> ui.UINode:
    label = c.get("label") or c.get("workspace_url", "")
    return ui.Stack(direction="v", gap=1, align="start", children=[
        ui.Text(label, variant="body"),
        ui.Text(f"{c.get('workspace_url', '')} (auth: {c.get('auth_mode', 'pat')})", variant="caption"),
        ui.Button(
            "Disconnect", variant="danger", size="sm",
            on_click=ui.Call("disconnect_databricks", {"connection_id": c.get("id")}),
        ),
    ])


def _connections_section(connections: list[dict]) -> ui.UINode:
    if not connections:
        return ui.Stack(direction="v", gap=1, children=[
            ui.Text("Connections", variant="heading"),
            ui.Text("No Databricks workspace connected yet.", variant="caption"),
        ])
    return ui.Stack(direction="v", gap=3, children=[
        ui.Text("Connections", variant="heading"),
        *[_connection_row(c) for c in connections],
    ])


@ext.panel("databricks_settings", slot="center", title="Databricks -- App settings", center_overlay=True)
async def databricks_settings_panel(ctx) -> ui.UINode:
    connections = await _load_connections(ctx)
    return ui.Stack(direction="v", gap=4, children=[
        _connections_section(connections),
    ])
