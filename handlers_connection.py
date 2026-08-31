"""Connection management: connect/disconnect Databricks workspaces. Same
shape as Snowflake Connector's handlers_connection.py -- async, one
secret holding a JSON array, ActionResult.success()/.error().
"""
from __future__ import annotations

import json
import uuid

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from schemas import (
    NoParams,
    ConnectDatabricksParams, ProviderConnection, ProviderConnectionList,
    DisconnectDatabricksParams, DeleteResult,
)

_CONN_SECRET = "databricks_connections"


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(_CONN_SECRET)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


async def _save_connections(ctx, items: list[dict]) -> None:
    await ctx.secrets.set(_CONN_SECRET, json.dumps(items))


async def _resolve_connection(ctx, connection_id: str):
    conns = await _load_connections(ctx)
    if not conns:
        return ActionResult.error("No Databricks workspace connected yet.")
    if connection_id:
        for c in conns:
            if c.get("id") == connection_id:
                return c
        return ActionResult.error(f"No Databricks connection with id '{connection_id}'.")
    if len(conns) == 1:
        return conns[0]
    return ActionResult.error(
        "Multiple Databricks workspaces are connected -- pass connection_id to pick one."
    )


def _to_entity(c: dict) -> ProviderConnection:
    return ProviderConnection(
        id=c.get("id", ""),
        title=c.get("label") or c.get("workspace_url", ""),
        connected=True,
        detail=c.get("workspace_url", ""),
        workspace_url=c.get("workspace_url", ""),
    )


@chat.function(
    "connect_databricks",
    "Connect your own Databricks workspace by saving its workspace URL plus a Personal Access Token or OAuth service principal, after checking it actually works.",
    action_type="write",
    chain_callable=True,
    data_model=ProviderConnection,
    event="databricks-connector.connect_databricks",
    effects=["databricks.provider.connected"],
)
async def connect_databricks(ctx, params: ConnectDatabricksParams) -> ActionResult:
    """Connect a Databricks workspace."""
    workspace_url = (params.workspace_url or "").strip()
    if not workspace_url:
        return ActionResult.error("workspace_url is required.")
    auth_mode = params.auth_mode if params.auth_mode in ("pat", "oauth_m2m") else "pat"
    if auth_mode == "pat" and not params.access_token:
        return ActionResult.error("access_token is required when auth_mode='pat'.")
    if auth_mode == "oauth_m2m" and not (params.client_id and params.client_secret):
        return ActionResult.error("client_id and client_secret are required when auth_mode='oauth_m2m'.")

    conn = {
        "id": str(uuid.uuid4()),
        "label": params.label,
        "workspace_url": workspace_url,
        "auth_mode": auth_mode,
        "access_token": params.access_token,
        "client_id": params.client_id,
        "client_secret": params.client_secret,
    }
    try:
        conn["workspace_url"] = dbc._workspace_host(workspace_url)
        await dbc.list_clusters(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(f"Couldn't connect: {exc}")

    conns = await _load_connections(ctx)
    conns.append(conn)
    await _save_connections(ctx, conns)
    return ActionResult.success(
        data=_to_entity(conn),
        summary=f"Connected to Databricks workspace '{workspace_url}'.",
        refresh_panels=["databricks_sidebar"],
    )


@chat.function(
    "list_connections",
    "List the connected Databricks workspaces.",
    action_type="read",
    chain_callable=True,
    data_model=ProviderConnectionList,
    event="databricks-connector.list_connections",
)
async def list_connections(ctx, params: NoParams) -> ActionResult:
    """List connected Databricks workspaces."""
    conns = await _load_connections(ctx)
    return ActionResult.success(data=ProviderConnectionList(items=[_to_entity(c) for c in conns]), summary="Connections listed.")


@chat.function(
    "disconnect_databricks",
    "Disconnect a Databricks workspace: deletes the saved PAT/OAuth credentials. Nothing in Databricks itself is changed.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.disconnect_databricks",
    effects=["databricks.provider.disconnected"],
)
async def disconnect_databricks(ctx, params: DisconnectDatabricksParams) -> ActionResult:
    """Disconnect a Databricks workspace."""
    conns = await _load_connections(ctx)
    remaining = [c for c in conns if c.get("id") != params.connection_id]
    if len(remaining) == len(conns):
        return ActionResult.error(f"No Databricks connection with id '{params.connection_id}'.")
    await _save_connections(ctx, remaining)
    return ActionResult.success(data=DeleteResult(ok=True), summary="Databricks workspace disconnected.", refresh_panels=["databricks_sidebar"])
