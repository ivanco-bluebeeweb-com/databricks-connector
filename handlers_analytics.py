"""Workspace audit -- aggregated health report. Same shape as Snowflake
Connector's handlers_analytics.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import AuditWorkspaceParams, AuditReport, AuditFinding


@chat.function(
    "audit_workspace",
    "Build one aggregated health report across the connected Databricks workspace: clusters running without auto-termination, idle SQL warehouses, and recent failed job runs.",
    action_type="read",
    chain_callable=True,
    data_model=AuditReport,
    event="databricks-connector.audit_workspace",
)
async def audit_workspace(ctx, params: AuditWorkspaceParams) -> ActionResult:
    """Audit the connected workspace."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    findings: list[AuditFinding] = []

    try:
        clusters = await dbc.list_clusters(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    for c in clusters:
        if c.get("state") == "RUNNING" and not c.get("autotermination_minutes"):
            findings.append(AuditFinding(
                kind="cluster_no_autotermination",
                detail=f"Cluster '{c.get('cluster_name', c.get('cluster_id', ''))}' is running with no auto-termination -- costs accrue indefinitely.",
                severity="high",
            ))

    try:
        warehouses = await dbc.list_sql_warehouses(ctx, conn)
    except dbc.ClientFail:
        warehouses = []
    for w in warehouses:
        if w.get("state") == "RUNNING" and not w.get("auto_stop_mins"):
            findings.append(AuditFinding(
                kind="warehouse_no_autostop",
                detail=f"SQL warehouse '{w.get('name', '')}' has no auto-stop configured.",
                severity="medium",
            ))

    try:
        jobs = await dbc.list_jobs(ctx, conn)
    except dbc.ClientFail:
        jobs = []
    failed_recent = 0
    for j in jobs[:20]:
        try:
            runs = await dbc.list_runs(ctx, conn, job_id=j.get("job_id"), limit=1)
        except dbc.ClientFail:
            continue
        if runs and (runs[0].get("state", {}) or {}).get("result_state") == "FAILED":
            failed_recent += 1
            findings.append(AuditFinding(
                kind="job_last_run_failed",
                detail=f"Job '{(j.get('settings', {}) or {}).get('name', j.get('job_id', ''))}' most recent run failed.",
                severity="high",
            ))

    summary = (
        f"{len(clusters)} cluster(s), {len(warehouses)} SQL warehouse(s), {len(jobs)} job(s) scanned. "
        f"{len(findings)} finding(s): "
        f"{sum(1 for f in findings if f.kind == 'cluster_no_autotermination')} cluster(s) without auto-termination, "
        f"{sum(1 for f in findings if f.kind == 'warehouse_no_autostop')} warehouse(s) without auto-stop, "
        f"{failed_recent} job(s) with a failed last run."
    )
    return ActionResult.success(data=AuditReport(findings=findings, summary=summary), summary="Workspace audit ready.")
