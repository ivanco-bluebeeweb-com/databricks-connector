"""Databricks HTTP client -- REST API 2.x/2.1 under the workspace's own
host, PAT bearer or OAuth M2M (service principal) auth. Uses the
platform's own `ctx.http` (async), never `requests`. Same
ProviderError/ClientFail shape as snowflake_client.py / gcp_client.py.

WHY SSRF-VALIDATING workspace_url, SAME REASONING AS SNOWFLAKE/SPLUNK.

Every Databricks customer's workspace lives at its own
`<instance>.cloud.databricks.com` (or Azure `.azuredatabricks.net` / GCP
`.gcp.databricks.com`) host -- there is no single multi-tenant hosted
endpoint. `_workspace_host` normalizes and rejects anything that isn't a
plausible Databricks workspace host before ever calling it.

WHY A SEPARATE 'oauth_m2m' MODE.

Personal Access Tokens are the simplest BYOK path but are tied to a human
user and can expire/get revoked silently. OAuth M2M (service principal
client_id/client_secret) exchanges for a short-lived Bearer token via
`/oidc/v1/token` -- the enterprise-recommended path for long-lived
automation. Token is cached per (workspace_url, client_id) like GCP
Connector's Service-Account token cache.
"""
from __future__ import annotations

import time
from typing import Any


class ClientFail(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.message = message
        self.status = status


def fail(message: str, status: int = 0):
    raise ClientFail(message, status)


_TOKEN_CACHE: dict[tuple[str, str], tuple[str, float]] = {}


def _workspace_host(workspace_url: str) -> str:
    url = (workspace_url or "").strip()
    if not url:
        fail("Missing workspace_url for this Databricks connection.")
    if "accounts.cloud.databricks.com" in url or "accounts.azuredatabricks.net" in url:
        fail(
            "This looks like the Databricks account console URL, not a workspace -- "
            "use the URL of the specific workspace (e.g. https://dbc-a1b2c3d4-e5f6.cloud.databricks.com)."
        )
    if not url.startswith("https://"):
        url = f"https://{url}"
    host = url.rstrip("/")
    if not any(dom in host for dom in (".cloud.databricks.com", ".azuredatabricks.net", ".gcp.databricks.com")):
        fail(
            "This doesn't look like a Databricks workspace URL -- expected something "
            "like https://dbc-a1b2c3d4-e5f6.cloud.databricks.com."
        )
    return host


async def _oauth_m2m_token(ctx, host: str, client_id: str, client_secret: str) -> str:
    cache_key = (host, client_id)
    cached = _TOKEN_CACHE.get(cache_key)
    now = time.time()
    if cached and cached[1] > now + 60:
        return cached[0]
    resp = await ctx.http.post(
        f"{host}/oidc/v1/token",
        data={"grant_type": "client_credentials", "scope": "all-apis"},
        auth=(client_id, client_secret),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if resp.status_code == 401:
        fail("Databricks rejected these OAuth service principal credentials -- check client_id/client_secret.", 401)
    if resp.status_code >= 400:
        fail(f"Databricks OAuth token exchange failed ({resp.status_code}): {resp.text[:300]}", resp.status_code)
    body = resp.json()
    token = body.get("access_token", "")
    expires_in = float(body.get("expires_in", 3600))
    if not token:
        fail("Databricks OAuth token exchange returned no access_token.")
    _TOKEN_CACHE[cache_key] = (token, now + expires_in)
    return token


async def _bearer_token(ctx, conn: dict) -> str:
    auth_mode = conn.get("auth_mode", "pat")
    host = _workspace_host(conn.get("workspace_url", ""))
    if auth_mode == "oauth_m2m":
        client_id = conn.get("client_id", "")
        client_secret = conn.get("client_secret", "")
        if not client_id or not client_secret:
            fail("Missing client_id/client_secret for OAuth M2M auth.")
        return await _oauth_m2m_token(ctx, host, client_id, client_secret)
    token = conn.get("access_token", "")
    if not token:
        fail("Missing access_token (Personal Access Token) for this connection.")
    return token


async def _request(ctx, conn: dict, method: str, path: str, *, params: dict | None = None, json_body: Any = None) -> Any:
    host = _workspace_host(conn.get("workspace_url", ""))
    token = await _bearer_token(ctx, conn)
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{host}{path}"
    resp = await ctx.http.request(method, url, headers=headers, params=params, json=json_body)
    if resp.status_code == 401:
        fail("Databricks rejected this token -- it may have expired or been revoked. Reconnect this account.", 401)
    if resp.status_code == 403:
        fail("This token doesn't have permission for that action on this workspace.", 403)
    if resp.status_code == 404:
        fail("Not found on this Databricks workspace.", 404)
    if resp.status_code >= 400:
        try:
            detail = resp.json().get("message", resp.text[:300])
        except Exception:
            detail = resp.text[:300]
        fail(f"Databricks API error ({resp.status_code}): {detail}", resp.status_code)
    if not resp.text:
        return {}
    try:
        return resp.json()
    except Exception:
        return {}


# ── Clusters ────────────────────────────────────────────────────────────

async def list_clusters(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/clusters/list")
    return data.get("clusters", [])


async def get_cluster(ctx, conn: dict, cluster_id: str) -> dict:
    return await _request(ctx, conn, "GET", "/api/2.1/clusters/get", params={"cluster_id": cluster_id})


async def create_cluster(ctx, conn: dict, spec: dict) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/create", json_body=spec)


async def start_cluster(ctx, conn: dict, cluster_id: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/start", json_body={"cluster_id": cluster_id})


async def terminate_cluster(ctx, conn: dict, cluster_id: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/delete", json_body={"cluster_id": cluster_id})


async def restart_cluster(ctx, conn: dict, cluster_id: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/restart", json_body={"cluster_id": cluster_id})


async def resize_cluster(ctx, conn: dict, cluster_id: str, num_workers: int) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/resize", json_body={"cluster_id": cluster_id, "num_workers": num_workers})


async def permanently_delete_cluster(ctx, conn: dict, cluster_id: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/clusters/permanent-delete", json_body={"cluster_id": cluster_id})


async def list_node_types(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/clusters/list-node-types")
    return data.get("node_types", [])


async def list_spark_versions(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/clusters/spark-versions")
    return data.get("versions", [])


# ── Jobs ────────────────────────────────────────────────────────────────

async def list_jobs(ctx, conn: dict, limit: int = 50) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/jobs/list", params={"limit": limit})
    return data.get("jobs", [])


async def get_job(ctx, conn: dict, job_id: int) -> dict:
    return await _request(ctx, conn, "GET", "/api/2.1/jobs/get", params={"job_id": job_id})


async def create_job(ctx, conn: dict, spec: dict) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/jobs/create", json_body=spec)


async def delete_job(ctx, conn: dict, job_id: int) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/jobs/delete", json_body={"job_id": job_id})


async def run_job_now(ctx, conn: dict, job_id: int, notebook_params: dict | None = None) -> dict:
    body: dict[str, Any] = {"job_id": job_id}
    if notebook_params:
        body["notebook_params"] = notebook_params
    return await _request(ctx, conn, "POST", "/api/2.1/jobs/run-now", json_body=body)


async def cancel_run(ctx, conn: dict, run_id: int) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.1/jobs/runs/cancel", json_body={"run_id": run_id})


async def list_runs(ctx, conn: dict, job_id: int | None = None, limit: int = 25) -> list[dict]:
    params: dict[str, Any] = {"limit": limit}
    if job_id:
        params["job_id"] = job_id
    data = await _request(ctx, conn, "GET", "/api/2.1/jobs/runs/list", params=params)
    return data.get("runs", [])


async def get_run(ctx, conn: dict, run_id: int) -> dict:
    return await _request(ctx, conn, "GET", "/api/2.1/jobs/runs/get", params={"run_id": run_id})


async def get_run_output(ctx, conn: dict, run_id: int) -> dict:
    return await _request(ctx, conn, "GET", "/api/2.1/jobs/runs/get-output", params={"run_id": run_id})


# ── SQL Warehouses ──────────────────────────────────────────────────────

async def list_sql_warehouses(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/sql/warehouses")
    return data.get("warehouses", [])


async def get_sql_warehouse(ctx, conn: dict, warehouse_id: str) -> dict:
    return await _request(ctx, conn, "GET", f"/api/2.0/sql/warehouses/{warehouse_id}")


async def create_sql_warehouse(ctx, conn: dict, spec: dict) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/sql/warehouses", json_body=spec)


async def start_sql_warehouse(ctx, conn: dict, warehouse_id: str) -> dict:
    return await _request(ctx, conn, "POST", f"/api/2.0/sql/warehouses/{warehouse_id}/start")


async def stop_sql_warehouse(ctx, conn: dict, warehouse_id: str) -> dict:
    return await _request(ctx, conn, "POST", f"/api/2.0/sql/warehouses/{warehouse_id}/stop")


async def delete_sql_warehouse(ctx, conn: dict, warehouse_id: str) -> dict:
    return await _request(ctx, conn, "DELETE", f"/api/2.0/sql/warehouses/{warehouse_id}")


async def execute_sql_statement(ctx, conn: dict, warehouse_id: str, statement: str, catalog: str = "", schema: str = "") -> dict:
    body: dict[str, Any] = {"warehouse_id": warehouse_id, "statement": statement, "wait_timeout": "10s"}
    if catalog:
        body["catalog"] = catalog
    if schema:
        body["schema"] = schema
    return await _request(ctx, conn, "POST", "/api/2.0/sql/statements", json_body=body)


async def get_statement_status(ctx, conn: dict, statement_id: str) -> dict:
    return await _request(ctx, conn, "GET", f"/api/2.0/sql/statements/{statement_id}")


async def cancel_statement(ctx, conn: dict, statement_id: str) -> dict:
    return await _request(ctx, conn, "POST", f"/api/2.0/sql/statements/{statement_id}/cancel")


async def list_query_history(ctx, conn: dict, max_results: int = 50) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/sql/history/queries", params={"max_results": max_results})
    return data.get("res", [])


# ── Unity Catalog ───────────────────────────────────────────────────────

async def list_catalogs(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/unity-catalog/catalogs")
    return data.get("catalogs", [])


async def create_catalog(ctx, conn: dict, name: str, comment: str = "") -> dict:
    body: dict[str, Any] = {"name": name}
    if comment:
        body["comment"] = comment
    return await _request(ctx, conn, "POST", "/api/2.1/unity-catalog/catalogs", json_body=body)


async def delete_catalog(ctx, conn: dict, name: str) -> dict:
    return await _request(ctx, conn, "DELETE", f"/api/2.1/unity-catalog/catalogs/{name}", params={"force": True})


async def list_schemas(ctx, conn: dict, catalog_name: str) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/unity-catalog/schemas", params={"catalog_name": catalog_name})
    return data.get("schemas", [])


async def create_schema(ctx, conn: dict, catalog_name: str, name: str, comment: str = "") -> dict:
    body: dict[str, Any] = {"catalog_name": catalog_name, "name": name}
    if comment:
        body["comment"] = comment
    return await _request(ctx, conn, "POST", "/api/2.1/unity-catalog/schemas", json_body=body)


async def delete_schema(ctx, conn: dict, full_name: str) -> dict:
    return await _request(ctx, conn, "DELETE", f"/api/2.1/unity-catalog/schemas/{full_name}", params={"force": True})


async def list_tables(ctx, conn: dict, catalog_name: str, schema_name: str) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.1/unity-catalog/tables", params={"catalog_name": catalog_name, "schema_name": schema_name})
    return data.get("tables", [])


async def get_table(ctx, conn: dict, full_name: str) -> dict:
    return await _request(ctx, conn, "GET", f"/api/2.1/unity-catalog/tables/{full_name}")


async def delete_table(ctx, conn: dict, full_name: str) -> dict:
    return await _request(ctx, conn, "DELETE", f"/api/2.1/unity-catalog/tables/{full_name}")


async def list_grants(ctx, conn: dict, securable_type: str, full_name: str) -> list[dict]:
    data = await _request(ctx, conn, "GET", f"/api/2.1/unity-catalog/permissions/{securable_type}/{full_name}")
    return data.get("privilege_assignments", [])


async def update_grants(ctx, conn: dict, securable_type: str, full_name: str, changes: list[dict]) -> dict:
    return await _request(ctx, conn, "PATCH", f"/api/2.1/unity-catalog/permissions/{securable_type}/{full_name}", json_body={"changes": changes})


# ── DBFS ────────────────────────────────────────────────────────────────

async def list_dbfs(ctx, conn: dict, path: str) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/dbfs/list", params={"path": path})
    return data.get("files", [])


async def delete_dbfs_path(ctx, conn: dict, path: str, recursive: bool = False) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/dbfs/delete", json_body={"path": path, "recursive": recursive})


async def mkdirs_dbfs(ctx, conn: dict, path: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/dbfs/mkdirs", json_body={"path": path})


# ── Repos ───────────────────────────────────────────────────────────────

async def list_repos(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/repos")
    return data.get("repos", [])


async def create_repo(ctx, conn: dict, url: str, provider: str, path: str = "") -> dict:
    body: dict[str, Any] = {"url": url, "provider": provider}
    if path:
        body["path"] = path
    return await _request(ctx, conn, "POST", "/api/2.0/repos", json_body=body)


async def update_repo(ctx, conn: dict, repo_id: str, branch: str = "", tag: str = "") -> dict:
    body: dict[str, Any] = {}
    if branch:
        body["branch"] = branch
    if tag:
        body["tag"] = tag
    return await _request(ctx, conn, "PATCH", f"/api/2.0/repos/{repo_id}", json_body=body)


async def delete_repo(ctx, conn: dict, repo_id: str) -> dict:
    return await _request(ctx, conn, "DELETE", f"/api/2.0/repos/{repo_id}")


# ── Secrets ─────────────────────────────────────────────────────────────

async def list_secret_scopes(ctx, conn: dict) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/secrets/scopes/list")
    return data.get("scopes", [])


async def create_secret_scope(ctx, conn: dict, scope: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/secrets/scopes/create", json_body={"scope": scope})


async def delete_secret_scope(ctx, conn: dict, scope: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/secrets/scopes/delete", json_body={"scope": scope})


async def list_secrets(ctx, conn: dict, scope: str) -> list[dict]:
    data = await _request(ctx, conn, "GET", "/api/2.0/secrets/list", params={"scope": scope})
    return data.get("secrets", [])


async def put_secret(ctx, conn: dict, scope: str, key: str, string_value: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/secrets/put", json_body={"scope": scope, "key": key, "string_value": string_value})


async def delete_secret(ctx, conn: dict, scope: str, key: str) -> dict:
    return await _request(ctx, conn, "POST", "/api/2.0/secrets/delete", json_body={"scope": scope, "key": key})


# ── Current user / workspace identity ───────────────────────────────────

async def get_current_user(ctx, conn: dict) -> dict:
    return await _request(ctx, conn, "GET", "/api/2.0/preview/scim/v2/Me")
