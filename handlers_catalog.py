"""Unity Catalog handlers -- list catalogs/schemas/tables, get/delete table.
Same shape as handlers_clusters.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import (
    ListCatalogsParams, CatalogList, DatabricksCatalog,
    ListSchemasParams, SchemaList, DatabricksSchema,
    ListTablesParams, TableList, DatabricksTable,
    GetTableParams, DeleteTableParams, DeleteResult,
)


@chat.function(
    "list_catalogs",
    "List Unity Catalog catalogs in the connected Databricks workspace.",
    action_type="read",
    chain_callable=True,
    data_model=CatalogList,
    event="databricks-connector.list_catalogs",
)
async def list_catalogs(ctx, params: ListCatalogsParams) -> ActionResult:
    """List catalogs."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_catalogs(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [DatabricksCatalog(
        name=c.get("name", ""), owner=c.get("owner", ""), comment=c.get("comment", ""),
    ) for c in rows]
    return ActionResult.success(data=CatalogList(items=items), summary="Catalogs listed.")


@chat.function(
    "list_uc_schemas",
    "List Unity Catalog schemas inside one catalog.",
    action_type="read",
    chain_callable=True,
    data_model=SchemaList,
    event="databricks-connector.list_uc_schemas",
)
async def list_uc_schemas(ctx, params: ListSchemasParams) -> ActionResult:
    """List schemas in a catalog."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_schemas(ctx, conn, params.catalog_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [DatabricksSchema(
        name=s.get("name", ""), catalog_name=s.get("catalog_name", ""),
        owner=s.get("owner", ""), comment=s.get("comment", ""),
    ) for s in rows]
    return ActionResult.success(data=SchemaList(items=items), summary="Uc schemas listed.")


@chat.function(
    "list_uc_tables",
    "List Unity Catalog tables inside one catalog/schema.",
    action_type="read",
    chain_callable=True,
    data_model=TableList,
    event="databricks-connector.list_uc_tables",
)
async def list_uc_tables(ctx, params: ListTablesParams) -> ActionResult:
    """List tables in a catalog/schema."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_tables(ctx, conn, params.catalog_name, params.schema_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [DatabricksTable(
        name=t.get("name", ""), catalog_name=t.get("catalog_name", ""),
        schema_name=t.get("schema_name", ""), table_type=t.get("table_type", ""),
        owner=t.get("owner", ""),
    ) for t in rows]
    return ActionResult.success(data=TableList(items=items), summary="Uc tables listed.")


@chat.function(
    "get_uc_table",
    "Read one Unity Catalog table in full by its full name (catalog.schema.table).",
    action_type="read",
    chain_callable=True,
    data_model=DatabricksTable,
    event="databricks-connector.get_uc_table",
)
async def get_uc_table(ctx, params: GetTableParams) -> ActionResult:
    """Read one table."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        t = await dbc.get_table(ctx, conn, params.full_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DatabricksTable(
        name=t.get("name", ""), catalog_name=t.get("catalog_name", ""),
        schema_name=t.get("schema_name", ""), table_type=t.get("table_type", ""),
        owner=t.get("owner", ""),
    ), summary="Uc table retrieved.")


@chat.function(
    "delete_uc_table",
    "Permanently delete a Unity Catalog table. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["delete:resource"],
    event="databricks-connector.delete_uc_table",
)
async def delete_uc_table(ctx, params: DeleteTableParams) -> ActionResult:
    """Delete a table."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_table(ctx, conn, params.full_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Table deleted."), summary="Uc table deleted.")
