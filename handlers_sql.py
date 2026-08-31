"""SQL warehouses + statement execution handlers. Same shape as
handlers_clusters.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import (
    ListSqlWarehousesParams, SqlWarehouseList, DatabricksSqlWarehouse,
    SqlWarehouseActionParams, CreateSqlWarehouseParams,
    DeleteSqlWarehouseParams, DeleteResult, ExecuteSqlParams,
    SqlStatementResult, GetStatementStatusParams,
)


def _to_wh(w: dict) -> DatabricksSqlWarehouse:
    return DatabricksSqlWarehouse(
        id=w.get("id", ""),
        name=w.get("name", ""),
        state=w.get("state", ""),
        cluster_size=w.get("cluster_size", ""),
        auto_stop_mins=w.get("auto_stop_mins", 0),
        num_clusters=w.get("num_clusters", 0),
    )


@chat.function(
    "list_sql_warehouses",
    "List SQL warehouses (Databricks SQL compute) in the connected workspace.",
    action_type="read",
    chain_callable=True,
    data_model=SqlWarehouseList,
    event="databricks-connector.list_sql_warehouses",
)
async def list_sql_warehouses(ctx, params: ListSqlWarehousesParams) -> ActionResult:
    """List SQL warehouses."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_sql_warehouses(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=SqlWarehouseList(items=[_to_wh(w) for w in rows]), summary="Sql warehouses listed.")


@chat.function(
    "create_sql_warehouse",
    "Create a new SQL warehouse (Databricks SQL compute cluster).",
    action_type="write",
    chain_callable=True,
    data_model=DatabricksSqlWarehouse,
    effects=["create:resource"],
    event="databricks-connector.create_sql_warehouse",
)
async def create_sql_warehouse(ctx, params: CreateSqlWarehouseParams) -> ActionResult:
    """Create a SQL warehouse."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    spec = {
        "name": params.name,
        "cluster_size": params.cluster_size or "2X-Small",
        "auto_stop_mins": params.auto_stop_mins if params.auto_stop_mins else 10,
        "min_num_clusters": 1,
        "max_num_clusters": params.max_num_clusters if params.max_num_clusters else 1,
        "enable_serverless_compute": params.enable_serverless_compute,
    }
    try:
        row = await dbc.create_sql_warehouse(ctx, conn, spec)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=_to_wh(row), summary="Sql warehouse created.")


@chat.function(
    "start_sql_warehouse",
    "Start a stopped SQL warehouse.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["update:resource"],
    event="databricks-connector.start_sql_warehouse",
)
async def start_sql_warehouse(ctx, params: SqlWarehouseActionParams) -> ActionResult:
    """Start a SQL warehouse."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.start_sql_warehouse(ctx, conn, params.warehouse_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="SQL warehouse starting."), summary="Sql warehouse start requested.")


@chat.function(
    "stop_sql_warehouse",
    "Stop a running SQL warehouse.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["update:resource"],
    event="databricks-connector.stop_sql_warehouse",
)
async def stop_sql_warehouse(ctx, params: SqlWarehouseActionParams) -> ActionResult:
    """Stop a SQL warehouse."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.stop_sql_warehouse(ctx, conn, params.warehouse_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="SQL warehouse stopping."), summary="Sql warehouse stop requested.")


@chat.function(
    "delete_sql_warehouse",
    "Permanently delete a SQL warehouse. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["delete:resource"],
    event="databricks-connector.delete_sql_warehouse",
)
async def delete_sql_warehouse(ctx, params: DeleteSqlWarehouseParams) -> ActionResult:
    """Delete a SQL warehouse."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_sql_warehouse(ctx, conn, params.warehouse_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="SQL warehouse deleted."), summary="Sql warehouse deleted.")


@chat.function(
    "execute_sql",
    "Execute a SQL statement against a SQL warehouse. Returns a statement id -- poll get_statement_status for results if not immediately done.",
    action_type="write",
    chain_callable=True,
    data_model=SqlStatementResult,
    effects=["create:resource"],
    event="databricks-connector.execute_sql",
)
async def execute_sql(ctx, params: ExecuteSqlParams) -> ActionResult:
    """Run a SQL statement."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    if not params.statement.strip():
        return ActionResult.error("statement is required.")
    if not params.warehouse_id:
        return ActionResult.error("warehouse_id is required -- pick one from list_sql_warehouses.")
    try:
        row = await dbc.execute_sql_statement(ctx, conn, params.warehouse_id, params.statement, params.catalog, params.schema_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=SqlStatementResult(
        statement_id=row.get("statement_id", ""),
        status=(row.get("status", {}) or {}).get("state", ""),
        is_done=(row.get("status", {}) or {}).get("state", "") in ("SUCCEEDED", "FAILED", "CANCELED", "CLOSED"),
        row_count=len((row.get("result", {}) or {}).get("data_array", []) or []),
        columns=[c.get("name", "") for c in ((row.get("manifest", {}) or {}).get("schema", {}) or {}).get("columns", [])],
        rows=(row.get("result", {}) or {}).get("data_array", []) or [],
        error_message=((row.get("status", {}) or {}).get("error", {}) or {}).get("message", ""),
    ), summary="Execute sql done.")


@chat.function(
    "get_statement_status",
    "Read a SQL statement's current status and result rows, by statement id from execute_sql -- poll if is_done is False.",
    action_type="read",
    chain_callable=True,
    data_model=SqlStatementResult,
    event="databricks-connector.get_statement_status",
)
async def get_statement_status(ctx, params: GetStatementStatusParams) -> ActionResult:
    """Read SQL statement status/result."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        row = await dbc.get_statement(ctx, conn, params.statement_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=SqlStatementResult(
        statement_id=row.get("statement_id", ""),
        status=(row.get("status", {}) or {}).get("state", ""),
        is_done=(row.get("status", {}) or {}).get("state", "") in ("SUCCEEDED", "FAILED", "CANCELED", "CLOSED"),
        row_count=len((row.get("result", {}) or {}).get("data_array", []) or []),
        columns=[c.get("name", "") for c in ((row.get("manifest", {}) or {}).get("schema", {}) or {}).get("columns", [])],
        rows=(row.get("result", {}) or {}).get("data_array", []) or [],
        error_message=((row.get("status", {}) or {}).get("error", {}) or {}).get("message", ""),
    ), summary="Statement status retrieved.")


@chat.function(
    "cancel_statement",
    "Cancel a running SQL statement.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["update:resource"],
    event="databricks-connector.cancel_statement",
)
async def cancel_statement(ctx, params: GetStatementStatusParams) -> ActionResult:
    """Cancel a running statement."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.cancel_statement(ctx, conn, params.statement_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Statement canceled."), summary="Cancel statement done.")
