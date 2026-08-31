"""Repos (Git integration) + Secrets scopes handlers. Same shape as
handlers_clusters.py.
"""
from __future__ import annotations

from imperal_sdk import ActionResult

import databricks_client as dbc
from app import ext, chat
from handlers_connection import _resolve_connection
from schemas import (
    ListReposParams, RepoList, DatabricksRepo, CreateRepoParams,
    UpdateRepoParams, DeleteRepoParams, DeleteResult,
    ListSecretScopesParams, SecretScopeList, DatabricksSecretScope,
    CreateSecretScopeParams, DeleteSecretScopeParams,
    ListSecretsParams, SecretList, DatabricksSecret,
    PutSecretParams, DeleteSecretParams,
)


def _to_repo(r: dict) -> DatabricksRepo:
    return DatabricksRepo(
        id=str(r.get("id", "")), path=r.get("path", ""), url=r.get("url", ""),
        provider=r.get("provider", ""), branch=r.get("branch", ""),
    )


@chat.function(
    "list_repos",
    "List Git repos checked out into the connected Databricks workspace.",
    action_type="read",
    chain_callable=True,
    data_model=RepoList,
    event="databricks-connector.list_repos",
)
async def list_repos(ctx, params: ListReposParams) -> ActionResult:
    """List repos."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_repos(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=RepoList(items=[_to_repo(r) for r in rows]), summary="Repos listed.")


@chat.function(
    "create_repo",
    "Check out a new Git repo into the connected Databricks workspace.",
    action_type="write",
    chain_callable=True,
    data_model=DatabricksRepo,
    effects=["create:resource"],
    event="databricks-connector.create_repo",
)
async def create_repo(ctx, params: CreateRepoParams) -> ActionResult:
    """Create a repo checkout."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    spec = {"url": params.url, "provider": params.provider, "path": params.path or None}
    spec = {k: v for k, v in spec.items() if v}
    try:
        row = await dbc.create_repo(ctx, conn, spec)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=_to_repo(row), summary="Repo created.")


@chat.function(
    "update_repo",
    "Update an existing repo checkout's branch or tag.",
    action_type="write",
    chain_callable=True,
    data_model=DatabricksRepo,
    effects=["update:resource"],
    event="databricks-connector.update_repo",
)
async def update_repo(ctx, params: UpdateRepoParams) -> ActionResult:
    """Update a repo (pull a different branch/tag)."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    spec = {"branch": params.branch or None, "tag": params.tag or None}
    spec = {k: v for k, v in spec.items() if v}
    try:
        row = await dbc.update_repo(ctx, conn, params.repo_id, spec)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=_to_repo(row), summary="Repo updated.")


@chat.function(
    "delete_repo",
    "Permanently remove a repo checkout from the workspace. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["delete:resource"],
    event="databricks-connector.delete_repo",
)
async def delete_repo(ctx, params: DeleteRepoParams) -> ActionResult:
    """Delete a repo checkout."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_repo(ctx, conn, params.repo_id)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Repo removed."), summary="Repo deleted.")


@chat.function(
    "list_secret_scopes",
    "List secret scopes configured in the connected Databricks workspace.",
    action_type="read",
    chain_callable=True,
    data_model=SecretScopeList,
    event="databricks-connector.list_secret_scopes",
)
async def list_secret_scopes(ctx, params: ListSecretScopesParams) -> ActionResult:
    """List secret scopes."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_secret_scopes(ctx, conn)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [DatabricksSecretScope(name=s.get("name", ""), backend_type=s.get("backend_type", "")) for s in rows]
    return ActionResult.success(data=SecretScopeList(items=items), summary="Secret scopes listed.")


@chat.function(
    "create_secret_scope",
    "Create a new secret scope in the connected Databricks workspace.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["create:resource"],
    event="databricks-connector.create_secret_scope",
)
async def create_secret_scope(ctx, params: CreateSecretScopeParams) -> ActionResult:
    """Create a secret scope."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.create_secret_scope(ctx, conn, params.scope_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Secret scope created."), summary="Secret scope created.")


@chat.function(
    "delete_secret_scope",
    "Permanently delete a secret scope and every secret inside it. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["delete:resource"],
    event="databricks-connector.delete_secret_scope",
)
async def delete_secret_scope(ctx, params: DeleteSecretScopeParams) -> ActionResult:
    """Delete a secret scope."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_secret_scope(ctx, conn, params.scope_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Secret scope deleted."), summary="Secret scope deleted.")


@chat.function(
    "list_secrets",
    "List secret keys (never values) stored in a secret scope.",
    action_type="read",
    chain_callable=True,
    data_model=SecretList,
    event="databricks-connector.list_secrets",
)
async def list_secrets(ctx, params: ListSecretsParams) -> ActionResult:
    """List secret keys in a scope."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        rows = await dbc.list_secrets(ctx, conn, params.scope_name)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    items = [DatabricksSecret(key=s.get("key", ""), last_updated_timestamp=s.get("last_updated_timestamp", 0)) for s in rows]
    return ActionResult.success(data=SecretList(items=items), summary="Secrets listed.")


@chat.function(
    "put_secret",
    "Create or update a secret's value in a scope. The value is write-only -- Databricks never returns it back.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["create:resource"],
    event="databricks-connector.put_secret",
)
async def put_secret(ctx, params: PutSecretParams) -> ActionResult:
    """Put a secret value."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.put_secret(ctx, conn, params.scope_name, params.key, params.string_value)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Secret saved."), summary="Put secret done.")


@chat.function(
    "delete_secret",
    "Permanently delete one secret key from a scope. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    effects=["delete:resource"],
    event="databricks-connector.delete_secret",
)
async def delete_secret(ctx, params: DeleteSecretParams) -> ActionResult:
    """Delete a secret."""
    conn = await _resolve_connection(ctx, params.connection_id)
    if isinstance(conn, ActionResult):
        return conn
    try:
        await dbc.delete_secret(ctx, conn, params.scope_name, params.key)
    except dbc.ClientFail as exc:
        return ActionResult.error(str(exc))
    return ActionResult.success(data=DeleteResult(ok=True, detail="Secret deleted."), summary="Secret deleted.")
