"""Pydantic params models + SDL entity contracts for Databricks Connector.

All params models are module-scope (V17 federal invariant). Organized by
domain to match handlers_*.py split (connection, clusters, jobs, sql
warehouses, unity catalog, repos, secrets, analytics/audit).
"""
from __future__ import annotations

from pydantic import BaseModel, Field
from imperal_sdk import sdl


class NoParams(BaseModel):
    """Explicit empty params model -- V17 disallows untyped handlers."""
    pass


# ── Connection ──────────────────────────────────────────────────────────

class ConnectDatabricksParams(BaseModel):
    workspace_url: str = Field(
        "", description="Your Databricks workspace URL, e.g. https://dbc-a1b2c3d4-e5f6.cloud.databricks.com",
    )
    auth_mode: str = Field(
        "pat", description="Auth mode: 'pat' (Personal Access Token) or 'oauth_m2m' (OAuth service principal).",
    )
    access_token: str = Field("", description="Personal Access Token, if auth_mode='pat'.")
    client_id: str = Field("", description="OAuth service principal Client ID, if auth_mode='oauth_m2m'.")
    client_secret: str = Field("", description="OAuth service principal Client Secret, if auth_mode='oauth_m2m'.")
    label: str = Field("", description="Optional friendly name for this connection.")


class ProviderConnection(sdl.Entity):
    id: str = ""
    title: str = ""
    connected: bool = False
    detail: str = ""
    workspace_url: str = ""


class ProviderConnectionList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[ProviderConnection] = []


class DisconnectDatabricksParams(BaseModel):
    connection_id: str = Field(..., description="Connection id from list_connections.")


class DeleteResult(sdl.Entity):
    id: str = ""
    title: str = ""
    ok: bool = True
    detail: str = ""


# ── Clusters ────────────────────────────────────────────────────────────

class ListClustersParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksCluster(sdl.Entity):
    id: str = ""
    title: str = ""
    cluster_id: str = ""
    cluster_name: str = ""
    state: str = ""
    node_type_id: str = ""
    num_workers: int = 0
    autotermination_minutes: int = 0
    spark_version: str = ""


class ClusterList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksCluster] = []


class CreateClusterParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    cluster_name: str = Field(..., description="Name for the new cluster.")
    spark_version: str = Field(..., description="Databricks Runtime version, e.g. '14.3.x-scala2.12'.")
    node_type_id: str = Field(..., description="Node type, e.g. 'i3.xlarge' (AWS) or 'Standard_DS3_v2' (Azure).")
    num_workers: int = Field(1, description="Number of worker nodes (0 for a single-node cluster).")
    autotermination_minutes: int = Field(30, description="Minutes of inactivity before auto-terminating. 0 disables it (not recommended -- costs money while idle).")


class ClusterActionParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    cluster_id: str = Field(..., description="Cluster id from list_clusters.")


class ResizeClusterParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    cluster_id: str = Field(..., description="Cluster id from list_clusters.")
    num_workers: int = Field(..., description="New target number of worker nodes.")


class DeleteClusterParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    cluster_id: str = Field(..., description="Cluster id to permanently delete.")


# ── Jobs ────────────────────────────────────────────────────────────────

class ListJobsParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksJob(sdl.Entity):
    id: str = ""
    title: str = ""
    job_id: str = ""
    name: str = ""
    creator: str = ""
    schedule_summary: str = ""
    last_run_status: str = ""
    last_run_result: str = ""


class JobList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksJob] = []


class GetJobParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    job_id: str = Field(..., description="Job id from list_jobs.")


class RunJobParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    job_id: str = Field(..., description="Job id from list_jobs.")


class RunResult(sdl.Entity):
    id: str = ""
    title: str = ""
    run_id: str = ""
    job_id: str = ""
    state: str = ""


class DeleteJobParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    job_id: str = Field(..., description="Job id to permanently delete.")


class CancelRunParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    run_id: str = Field(..., description="Run id from list_job_runs.")


class ListJobRunsParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    job_id: str = Field("", description="Optional job id to filter to one job's runs.")
    limit: int = Field(25, description="Max number of runs to return.")


class DatabricksJobRun(sdl.Entity):
    id: str = ""
    title: str = ""
    run_id: str = ""
    job_id: str = ""
    run_name: str = ""
    life_cycle_state: str = ""
    result_state: str = ""
    start_time: str = ""
    duration_seconds: int = 0


class JobRunList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksJobRun] = []


# ── SQL Warehouses ──────────────────────────────────────────────────────

class ListSqlWarehousesParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksSqlWarehouse(sdl.Entity):
    title: str = ""
    id: str = ""
    name: str = ""
    state: str = ""
    cluster_size: str = ""
    auto_stop_mins: int = 0
    num_clusters: int = 0


class SqlWarehouseList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksSqlWarehouse] = []


class SqlWarehouseActionParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    warehouse_id: str = Field(..., description="SQL warehouse id from list_sql_warehouses.")


class CreateSqlWarehouseParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    name: str = Field(..., description="Name for the new SQL warehouse.")
    cluster_size: str = Field("Small", description="Cluster size, e.g. '2X-Small', 'Small', 'Medium', 'Large'.")
    auto_stop_mins: int = Field(10, description="Minutes of inactivity before auto-stopping.")


class DeleteSqlWarehouseParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    warehouse_id: str = Field(..., description="SQL warehouse id to permanently delete.")


class ExecuteSqlParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    warehouse_id: str = Field(..., description="SQL warehouse id to run the statement on.")
    statement: str = Field(..., description="SQL statement to execute.")
    catalog: str = Field("", description="Unity Catalog catalog name to run in (optional).")
    schema_name: str = Field("", description="Schema name to run in (optional).")


class SqlStatementResult(sdl.Entity):
    id: str = ""
    title: str = ""
    statement_id: str = ""
    status: str = ""
    is_done: bool = False
    row_count: int = 0
    columns_json: str = "[]"
    rows_json: str = "[]"
    error_detail: str = ""
    columns: list[str] = []
    rows: list = []
    error_message: str = ""


class GetStatementStatusParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    statement_id: str = Field(..., description="Statement id from execute_sql.")


# ── Unity Catalog ───────────────────────────────────────────────────────

class ListCatalogsParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksCatalog(sdl.Entity):
    id: str = ""
    title: str = ""
    name: str = ""
    owner: str = ""
    comment: str = ""


class CatalogList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksCatalog] = []


class ListSchemasParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    catalog_name: str = Field(..., description="Catalog name from list_catalogs.")


class DatabricksSchema(sdl.Entity):
    id: str = ""
    title: str = ""
    name: str = ""
    catalog_name: str = ""
    owner: str = ""
    comment: str = ""


class SchemaList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksSchema] = []


class ListTablesParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    catalog_name: str = Field(..., description="Catalog name.")
    schema_name: str = Field(..., description="Schema name.")


class DatabricksTable(sdl.Entity):
    id: str = ""
    title: str = ""
    name: str = ""
    full_name: str = ""
    catalog_name: str = ""
    schema_name: str = ""
    table_type: str = ""
    data_source_format: str = ""
    owner: str = ""


class TableList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksTable] = []


class GetTableParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    full_name: str = Field(..., description="Fully qualified table name, e.g. catalog.schema.table.")


class DeleteTableParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    full_name: str = Field(..., description="Fully qualified table name to permanently delete.")


# ── Repos ───────────────────────────────────────────────────────────────

class ListReposParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksRepo(sdl.Entity):
    title: str = ""
    id: str = ""
    path: str = ""
    url: str = ""
    branch: str = ""
    provider: str = ""


class RepoList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksRepo] = []


class CreateRepoParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    url: str = Field(..., description="Git repository URL to clone.")
    provider: str = Field(..., description="Git provider, e.g. 'gitHub', 'gitLab', 'bitbucketCloud'.")
    path: str = Field("", description="Workspace path to clone into (optional -- Databricks picks a default).")


class UpdateRepoParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    repo_id: str = Field(..., description="Repo id from list_repos.")
    branch: str = Field(..., description="Branch or tag to pull/checkout.")


class DeleteRepoParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    repo_id: str = Field(..., description="Repo id to permanently remove from the workspace.")


# ── Secrets scopes ──────────────────────────────────────────────────────

class ListSecretScopesParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class DatabricksSecretScope(sdl.Entity):
    id: str = ""
    title: str = ""
    name: str = ""
    backend_type: str = ""


class SecretScopeList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksSecretScope] = []


class CreateSecretScopeParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    scope_name: str = Field(..., description="Name for the new secret scope.")


class DeleteSecretScopeParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    scope_name: str = Field(..., description="Secret scope name to permanently delete.")


class ListSecretsParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    scope_name: str = Field(..., description="Secret scope name from list_secret_scopes.")


class DatabricksSecret(sdl.Entity):
    id: str = ""
    title: str = ""
    key: str = ""
    last_updated_timestamp: str = ""


class SecretList(sdl.Entity):
    id: str = ""
    title: str = ""
    items: list[DatabricksSecret] = []


class PutSecretParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    scope_name: str = Field(..., description="Secret scope name.")
    key: str = Field(..., description="Secret key name.")
    string_value: str = Field(..., description="Secret value to store.")


class DeleteSecretParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")
    scope_name: str = Field(..., description="Secret scope name.")
    key: str = Field(..., description="Secret key name to permanently delete.")


# ── Analytics / audit ───────────────────────────────────────────────────

class AuditWorkspaceParams(BaseModel):
    connection_id: str = Field("", description="Connection id; omit to use the only connected workspace.")


class AuditFinding(sdl.Entity):
    id: str = ""
    title: str = ""
    kind: str = ""
    detail: str = ""
    severity: str = "medium"


class AuditReport(sdl.Entity):
    id: str = ""
    title: str = ""
    findings: list[AuditFinding] = []
    summary: str = ""
