"""Extension declaration, secrets, lifecycle hooks.

WHY BYOK, SAME REASONING AS SNOWFLAKE CONNECTOR / MULESOFT CONNECTOR.

Databricks is the user's OWN workspace -- Imperal cannot and should not
broker access to someone else's compute/data centrally. The user provides
their own workspace_url plus a Personal Access Token or OAuth M2M service
principal, Vault-encrypted via `ctx.secrets`, and every call runs against
their own Databricks workspace.

WHY WORKSPACE_URL IS MANDATORY AND SSRF-VALIDATED.

Databricks has no single multi-tenant hosted endpoint -- every workspace
lives at its own `<instance>.cloud.databricks.com` (or Azure/GCP
equivalent) host. `connect_databricks` normalizes and validates the
resulting host through the platform's SSRF guard before ever calling it,
per `APP_SAFETY_CHECKLIST.md` -- same precedent as Snowflake Connector's
account_identifier / Splunk Connector's base_url.

WHY TWO AUTH MODES (pat OR oauth_m2m) INSTEAD OF ONE.

Personal Access Token is the simplest BYOK path (self-service in User
Settings) and works for individual/admin usage. OAuth M2M (service
principal client_id/client_secret) is the enterprise-recommended path for
long-lived automation without a human's token expiring -- same
"api_key vs OAuth service account" precedent as GCP Connector's Service
Account JSON vs a simple API key elsewhere in the portfolio.

CONNECTIONS ARE STORED AS ONE JSON ARRAY, SAME AS SNOWFLAKE/SPLUNK.

`databricks_connections` holds a JSON array of
`{id, label, workspace_url, auth_mode, access_token, client_id,
client_secret}` objects, and every tool's `connection_id` parameter
addresses one entry -- see handlers_connection.py's
`_load_connections`/`_save_connections`.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "databricks-connector",
    version="0.1.0",
    display_name="Databricks",
    description=(
        "Connect your own Databricks workspace to manage clusters, jobs, "
        "SQL warehouses, Unity Catalog, repos, and secrets scopes, and "
        "audit workspace cost and health -- from Imperal. Uses your own "
        "Personal Access Token or OAuth service principal -- nothing is "
        "hosted or proxied by Imperal beyond the request itself."
    ),
    icon="icon.svg",
    capabilities=[
        "databricks:read",
        "databricks:write",
    ],
    actions_explicit=True,
    system=False,
)

chat = ChatExtension(
    ext,
    tool_name="databricks",
    description=(
        "Databricks Connector -- connect your own Databricks workspace via "
        "Personal Access Token or OAuth service principal, then manage "
        "clusters/jobs/SQL warehouses/Unity Catalog/repos/secrets, and "
        "audit workspace health and cost."
    ),
)

ext.secret(
    "databricks_connections",
    (
        "Your connected Databricks workspaces -- stored as a JSON array, "
        "one entry per workspace, each with its own workspace_url and "
        "Personal Access Token / OAuth service principal credentials. "
        "Managed through connect_databricks / disconnect_databricks -- you "
        "should not need to edit this directly."
    ),
    required=True,
    write_mode="both",
    max_bytes=65536,
    rotation_hint_days=180,
)(lambda: None)


@ext.health_check
async def health_check(ctx) -> dict:
    """Fast configuration health; no third-party call -- just confirms at
    least one workspace connection is stored, same shape as Snowflake
    Connector's health_check."""
    import json as _json
    raw = await ctx.secrets.get("databricks_connections")
    try:
        count = len(_json.loads(raw)) if raw else 0
    except Exception:
        count = 0
    return {
        "healthy": True,
        "detail": (
            f"{count} Databricks workspace(s) connected." if count
            else "Not connected yet -- run connect_databricks."
        ),
    }
