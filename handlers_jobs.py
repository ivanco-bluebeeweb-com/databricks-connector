"""Jobs handlers -- list/get/create/delete/run/cancel/list_runs. Same
ActionResult shape as handlers_clusters.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import (
    ListJobsParams, JobList, DatabricksJob, GetJobParams, RunJobParams,
    RunResult, DeleteJobParams, DeleteResult, CancelRunParams,
    ListJobRunsParams, JobRunList, DatabricksJobRun,
)


def _to_job(j: dict) -> DatabricksJob:
    settings = j.get("settings", {}) or {}
    schedule = settings.get("schedule", {}) or {}
    return DatabricksJob(
        job_id=str(j.get("job_id", "")),
        name=settings.get("name", ""),
        creator=(j.get("creator_user_name", "")),
        schedule_summary=schedule.get("quartz_cron_expression", "") or "manual",
        last_run_status="",
        last_run_result="",
    )


@chat.function(
    "list_jobs",
    "List jobs configured in the connected Databricks workspace.",
    action_type="read",
    chain_callable=True,
    data_model=JobList,
    event="databricks-connector.list_jobs",
)
async def list_jobs(ctx, params: ListJobsParams) -> ActionResult:
    """List jobs."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_jobs(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=JobList(items=[_to_job(j) for j in rows]), summary="Jobs listed.")


@chat.function(
    "get_job",
    "Read one job in full by its id.",
    action_type="read",
    chain_callable=True,
    data_model=DatabricksJob,
    event="databricks-connector.get_job",
)
async def get_job(ctx, params: GetJobParams) -> ActionResult:
    """Read one job."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        j = await dbc.get_job(ctx, conn, int(params.job_id))
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    except ValueError:
        return ActionResult.error("job_id must be numeric.")
    return ActionResult.success(data=_to_job(j), summary="Job retrieved.")


@chat.function(
    "delete_job",
    "Permanently delete a job. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.delete_job",
    effects=["databricks.job.deleted"],
)
async def delete_job(ctx, params: DeleteJobParams) -> ActionResult:
    """Permanently delete a job."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_job(ctx, conn, int(params.job_id))
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    except ValueError:
        return ActionResult.error("job_id must be numeric.")
    return ActionResult.success(data=DeleteResult(ok=True), summary="Job permanently deleted.", refresh_panels=["databricks_jobs"])


@chat.function(
    "run_job",
    "Run a job right now, on demand, regardless of its schedule.",
    action_type="write",
    chain_callable=True,
    data_model=RunResult,
    event="databricks-connector.run_job",
    effects=["databricks.job.run_triggered"],
)
async def run_job(ctx, params: RunJobParams) -> ActionResult:
    """Run a job now."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        result = await dbc.run_job_now(ctx, conn, int(params.job_id))
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    except ValueError:
        return ActionResult.error("job_id must be numeric.")
    return ActionResult.success(
        data=RunResult(run_id=str(result.get("run_id", "")), job_id=params.job_id, state="PENDING"),
        summary="Job run triggered.",
        refresh_panels=["databricks_jobs"],
    )


@chat.function(
    "cancel_run",
    "Cancel a running or pending job run.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="databricks-connector.cancel_run",
    effects=["databricks.job.run_cancelled"],
)
async def cancel_run(ctx, params: CancelRunParams) -> ActionResult:
    """Cancel a job run."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.cancel_run(ctx, conn, int(params.run_id))
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    except ValueError:
        return ActionResult.error("run_id must be numeric.")
    return ActionResult.success(data=DeleteResult(ok=True), summary="Job run cancellation requested.", refresh_panels=["databricks_jobs"])


@chat.function(
    "list_job_runs",
    "List recent job runs in the connected Databricks workspace, optionally filtered to one job.",
    action_type="read",
    chain_callable=True,
    data_model=JobRunList,
    event="databricks-connector.list_job_runs",
)
async def list_job_runs(ctx, params: ListJobRunsParams) -> ActionResult:
    """List job runs."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    job_id = None
    if params.job_id:
        try:
            job_id = int(params.job_id)
        except ValueError:
            return ActionResult.error("job_id must be numeric.")
    try:
        rows = await dbc.list_runs(ctx, conn, job_id=job_id, limit=params.limit)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [
        DatabricksJobRun(
            run_id=str(r.get("run_id", "")),
            job_id=str(r.get("job_id", "")),
            run_name=r.get("run_name", ""),
            life_cycle_state=(r.get("state", {}) or {}).get("life_cycle_state", ""),
            result_state=(r.get("state", {}) or {}).get("result_state", ""),
            start_time=str(r.get("start_time", "")),
            duration_seconds=int((r.get("run_duration", 0) or 0) / 1000),
        )
        for r in rows
    ]
    return ActionResult.success(data=JobRunList(items=items), summary="Job runs listed.")
