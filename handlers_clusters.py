"""Cluster management handlers -- list/get/create/start/terminate/restart/
resize/delete. Same ActionResult.success()/.error() shape as Snowflake
Connector's handlers_objects.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import (
    ListClustersParams, ClusterList, DatabricksCluster,
    CreateClusterParams, ClusterActionParams, ResizeClusterParams,
    DeleteClusterParams, DeleteResult,
)


def _to_cluster(c: dict) -> DatabricksCluster:
    return DatabricksCluster(
        cluster_id=c.get("cluster_id", ""),
        cluster_name=c.get("cluster_name", ""),
        state=c.get("state", ""),
        node_type_id=c.get("node_type_id", ""),
        num_workers=c.get("num_workers", 0),
        autotermination_minutes=c.get("autotermination_minutes", 0),
        spark_version=c.get("spark_version", ""),
    )


@chat.function(
    "list_clusters",
    "List clusters in the connected Databricks workspace, with their state, size, and auto-termination setting.",
    action_type="read",
    chain_callable=True,
    data_model=ClusterList,
    event="databricks-connector.list_clusters",
)
async def list_clusters(ctx, params: ListClustersParams) -> ActionResult:
    """List clusters."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_clusters(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=ClusterList(items=[_to_cluster(c) for c in rows]), summary="Clusters listed.")


@chat.function(
    "get_cluster",
    "Read one cluster in full by its id.",
    action_type="read",
    chain_callable=True,
    data_model=DatabricksCluster,
    event="databricks-connector.get_cluster",
)
async def get_cluster(ctx, params: ClusterActionParams) -> ActionResult:
    """Read one cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        c = await dbc.get_cluster(ctx, conn, params.cluster_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=_to_cluster(c), summary="Cluster retrieved.")


@chat.function(
    "create_cluster",
    "Create a new all-purpose cluster with a given node type, worker count, and Databricks Runtime version.",
    action_type="write",
    chain_callable=True,
    data_model=DatabricksCluster,
    event="databricks-connector.create_cluster",
    effects=["databricks.cluster.created"],
)
async def create_cluster(ctx, params: CreateClusterParams) -> ActionResult:
    """Create a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    spec = {
        "cluster_name": params.cluster_name,
        "spark_version": params.spark_version,
        "node_type_id": params.node_type_id,
        "num_workers": params.num_workers,
        "autotermination_minutes": params.autotermination_minutes,
    }
    try:
        result = await dbc.create_cluster(ctx, conn, spec)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(
        data=DatabricksCluster(cluster_id=result.get("cluster_id", ""), cluster_name=params.cluster_name),
        summary=f"Cluster '{params.cluster_name}' is being created.",
        refresh_panels=["databricks_clusters"],
    )


@chat.function(
    "start_cluster",
    "Start a terminated cluster.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.start_cluster",
    effects=["databricks.cluster.started"],
)
async def start_cluster(ctx, params: ClusterActionParams) -> ActionResult:
    """Start a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.start_cluster(ctx, conn, params.cluster_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True), summary="Cluster is starting.", refresh_panels=["databricks_clusters"])


@chat.function(
    "terminate_cluster",
    "Terminate a running cluster (stops billing; can be restarted later).",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.terminate_cluster",
    effects=["databricks.cluster.terminated"],
)
async def terminate_cluster(ctx, params: ClusterActionParams) -> ActionResult:
    """Terminate a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.terminate_cluster(ctx, conn, params.cluster_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True), summary="Cluster is terminating.", refresh_panels=["databricks_clusters"])


@chat.function(
    "restart_cluster",
    "Restart a running cluster.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.restart_cluster",
    effects=["databricks.cluster.restarted"],
)
async def restart_cluster(ctx, params: ClusterActionParams) -> ActionResult:
    """Restart a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.restart_cluster(ctx, conn, params.cluster_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True), summary="Cluster is restarting.", refresh_panels=["databricks_clusters"])


@chat.function(
    "resize_cluster",
    "Change a cluster's worker count.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.resize_cluster",
    effects=["databricks.cluster.resized"],
)
async def resize_cluster(ctx, params: ResizeClusterParams) -> ActionResult:
    """Resize a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.resize_cluster(ctx, conn, params.cluster_id, params.num_workers)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True), summary=f"Cluster resized to {params.num_workers} workers.", refresh_panels=["databricks_clusters"])


@chat.function(
    "delete_cluster",
    "Permanently delete a cluster. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.delete_cluster",
    effects=["databricks.cluster.deleted"],
)
async def delete_cluster(ctx, params: DeleteClusterParams) -> ActionResult:
    """Permanently delete a cluster."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.permanently_delete_cluster(ctx, conn, params.cluster_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True), summary="Cluster permanently deleted.", refresh_panels=["databricks_clusters"])
