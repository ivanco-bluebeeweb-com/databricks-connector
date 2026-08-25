"""Panel UI -- connections list/connect form + clusters / jobs / SQL
warehouses / Unity Catalog / repos / secrets in the left sidebar and main
center panel.

SIDEBAR CONTENT -- NO CARDS ANYWHERE, per ~/UI_INTERFACE_STANDARD.md's
"left sidebar, no decorated cards" rule (same convention as Snowflake
Connector's / Splunk Connector's panels.py).

Every section is a plain ui.Stack, content stacked vertically and
left-aligned, sections separated by ui.Divider() -- no Card
border/background/shadow anywhere in this slot. Disconnect lives only in
the "App settings" screen (panels_settings.py). The one secondary "App
settings" button is always the LAST element at the bottom of the sidebar.

Form container is stretched full-width (align="stretch") and every Input/
Password/Select field carries its own visible label via the _field()
wrapper below (Input/Select/Password themselves take no `label=` kwarg)
plus a contextually specific placeholder, per UI_INTERFACE_STANDARD.md's
Label+Field+gap-container rule -- no duplicated setup instructions here
(the full walkthrough lives only in the "App settings" screen / connect
help).
"""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
from handlers_connection import _load_connections


def _field(label: str, node: ui.UINode) -> ui.UINode:
    return ui.Stack(direction="v", gap=1, align="stretch", children=[
        ui.Text(label, variant="caption"),
        node,
    ])


def _settings_button() -> ui.UINode:
    return ui.Button(
        "App settings", variant="secondary", full_width=True,
        on_click=ui.Call("__panel__databricks_settings"),
    )


def _connect_form() -> ui.UINode:
    return ui.Stack(direction="v", gap=1, align="stretch", children=[
        ui.Empty(
            message="Connect your Databricks workspace to manage clusters, jobs, SQL warehouses, and Unity Catalog.",
            icon="databricks",
        ),
        ui.Form(
            action="connect_databricks",
            submit_label="Connect",
            children=[
                ui.Stack(direction="v", gap=3, align="stretch", children=[
                    _field("Workspace URL", ui.Input(
                        param_name="workspace_url",
                        placeholder="https://dbc-a1b2c3d4-e5f6.cloud.databricks.com",
                    )),
                    _field("Способ входа", ui.Select(
                        param_name="auth_mode",
                        options=[
                            {"label": "Personal Access Token", "value": "pat"},
                            {"label": "OAuth (service principal)", "value": "oauth_m2m"},
                        ],
                    )),
                    _field("Access token", ui.Password(
                        param_name="access_token",
                        placeholder="dapiXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
                    )),
                    _field("Client ID (OAuth)", ui.Input(
                        param_name="client_id",
                        placeholder="Только для OAuth (service principal)",
                    )),
                    _field("Client secret (OAuth)", ui.Password(
                        param_name="client_secret",
                        placeholder="Только для OAuth (service principal)",
                    )),
                    _field("Название (опционально)", ui.Input(
                        param_name="label",
                        placeholder="Production workspace",
                    )),
                ]),
            ],
        ),
    ])


def _connection_item(c) -> ui.UINode:
    return ui.ListItem(
        id=c.id,
        title=c.title,
        subtitle=c.detail,
        on_click=ui.Call("__panel__databricks_clusters"),
    )


@ext.panel("databricks_sidebar", slot="left")
async def databricks_sidebar(ctx) -> ui.UINode:
    connections = await _load_connections(ctx)
    if not connections:
        return ui.Stack(direction="v", gap=3, align="stretch", children=[
            _connect_form(),
        ])
    items = [{"id": c.get("id", ""), "title": c.get("label") or c.get("workspace_url", ""),
              "detail": c.get("workspace_url", "")} for c in connections]
    nav = [
        ("Clusters", "databricks_clusters"),
        ("Jobs", "databricks_jobs"),
        ("SQL Warehouses", "databricks_sql_warehouses"),
        ("Unity Catalog", "databricks_catalog"),
        ("Repos & Secrets", "databricks_repos_secrets"),
    ]
    return ui.Stack(direction="v", gap=1, align="start", children=[
        *[ui.Text(it["title"], variant="body") for it in items[:1]],
        ui.Divider(),
        *[ui.ListItem(id=target, title=label, on_click=ui.Call(f"__panel__{target}")) for label, target in nav],
        ui.Divider(),
        _settings_button(),
    ])


@ext.panel("databricks_clusters", slot="center", title="Databricks -- Clusters", center_overlay=True)
async def databricks_clusters_panel(ctx) -> ui.UINode:
    import databricks_client as dbc
    from handlers_connection import _resolve_connection
    from imperal_sdk import ActionResult

    connections = await _load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect your Databricks workspace first.", icon="databricks")
    conn = await _resolve_connection(ctx, "")
    if isinstance(conn, ActionResult):
        return ui.Empty(message=conn.error or "Select a connection.", icon="databricks")
    try:
        rows = await dbc.list_clusters(ctx, conn)
    except dbc.ClientFail as exc:
        return ui.Alert(message=str(exc), title="Could not load clusters", type="error")

    columns = [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="state", label="State"),
        ui.DataColumn(key="node_type", label="Node type"),
        ui.DataColumn(key="workers", label="Workers"),
        ui.DataColumn(key="autotermination", label="Auto-terminate (min)"),
    ]
    table_rows = [{
        "name": c.get("cluster_name", ""), "state": c.get("state", ""),
        "node_type": c.get("node_type_id", ""), "workers": c.get("num_workers", 0),
        "autotermination": c.get("autotermination_minutes", 0),
    } for c in rows]
    body = ui.DataTable(columns=columns, rows=table_rows) if table_rows else ui.Empty(
        message="No clusters found in this workspace.", icon="databricks",
    )
    return ui.Stack(direction="v", gap=3, children=[
        ui.Header("Clusters"),
        ui.Button("Обновить", variant="secondary", on_click=ui.Call("__panel__databricks_clusters")),
        body,
    ])


@ext.panel("databricks_jobs", slot="center", title="Databricks -- Jobs", center_overlay=True)
async def databricks_jobs_panel(ctx) -> ui.UINode:
    import databricks_client as dbc
    from handlers_connection import _resolve_connection
    from imperal_sdk import ActionResult

    connections = await _load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect your Databricks workspace first.", icon="databricks")
    conn = await _resolve_connection(ctx, "")
    if isinstance(conn, ActionResult):
        return ui.Empty(message=conn.error or "Select a connection.", icon="databricks")
    try:
        rows = await dbc.list_jobs(ctx, conn)
    except dbc.ClientFail as exc:
        return ui.Alert(message=str(exc), title="Could not load jobs", type="error")

    columns = [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="job_id", label="Job ID"),
        ui.DataColumn(key="schedule", label="Schedule"),
        ui.DataColumn(key="creator", label="Creator"),
    ]
    table_rows = [{
        "name": j.get("settings", {}).get("name", ""), "job_id": j.get("job_id", ""),
        "schedule": (j.get("settings", {}).get("schedule", {}) or {}).get("quartz_cron_expression", "") or "manual",
        "creator": j.get("creator_user_name", ""),
    } for j in rows]
    body = ui.DataTable(columns=columns, rows=table_rows) if table_rows else ui.Empty(
        message="No jobs configured in this workspace.", icon="databricks",
    )
    return ui.Stack(direction="v", gap=3, children=[
        ui.Header("Jobs"),
        ui.Button("Обновить", variant="secondary", on_click=ui.Call("__panel__databricks_jobs")),
        body,
    ])


@ext.panel("databricks_sql_warehouses", slot="center", title="Databricks -- SQL Warehouses", center_overlay=True)
async def databricks_sql_warehouses_panel(ctx) -> ui.UINode:
    import databricks_client as dbc
    from handlers_connection import _resolve_connection
    from imperal_sdk import ActionResult

    connections = await _load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect your Databricks workspace first.", icon="databricks")
    conn = await _resolve_connection(ctx, "")
    if isinstance(conn, ActionResult):
        return ui.Empty(message=conn.error or "Select a connection.", icon="databricks")
    try:
        rows = await dbc.list_sql_warehouses(ctx, conn)
    except dbc.ClientFail as exc:
        return ui.Alert(message=str(exc), title="Could not load SQL warehouses", type="error")

    columns = [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="state", label="State"),
        ui.DataColumn(key="size", label="Size"),
        ui.DataColumn(key="auto_stop", label="Auto-stop (min)"),
    ]
    table_rows = [{
        "name": w.get("name", ""), "state": w.get("state", ""),
        "size": w.get("cluster_size", ""), "auto_stop": w.get("auto_stop_mins", 0),
    } for w in rows]
    body = ui.DataTable(columns=columns, rows=table_rows) if table_rows else ui.Empty(
        message="No SQL warehouses found in this workspace.", icon="databricks",
    )
    return ui.Stack(direction="v", gap=3, children=[
        ui.Header("SQL Warehouses"),
        ui.Button("Обновить", variant="secondary", on_click=ui.Call("__panel__databricks_sql_warehouses")),
        body,
        ui.Divider(),
        ui.Form(
            action="execute_sql",
            submit_label="Выполнить",
            children=[
                _field("SQL-запрос", ui.TextArea(
                    param_name="statement",
                    placeholder="SELECT * FROM main.default.my_table LIMIT 100",
                )),
            ],
        ),
    ])


@ext.panel("databricks_catalog", slot="center", title="Databricks -- Unity Catalog", center_overlay=True)
async def databricks_catalog_panel(ctx) -> ui.UINode:
    import databricks_client as dbc
    from handlers_connection import _resolve_connection
    from imperal_sdk import ActionResult

    connections = await _load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect your Databricks workspace first.", icon="databricks")
    conn = await _resolve_connection(ctx, "")
    if isinstance(conn, ActionResult):
        return ui.Empty(message=conn.error or "Select a connection.", icon="databricks")
    try:
        rows = await dbc.list_catalogs(ctx, conn)
    except dbc.ClientFail as exc:
        return ui.Alert(message=str(exc), title="Could not load catalogs", type="error")

    columns = [
        ui.DataColumn(key="name", label="Catalog"),
        ui.DataColumn(key="owner", label="Owner"),
        ui.DataColumn(key="comment", label="Comment"),
    ]
    table_rows = [{"name": c.get("name", ""), "owner": c.get("owner", ""), "comment": c.get("comment", "")} for c in rows]
    body = ui.DataTable(columns=columns, rows=table_rows) if table_rows else ui.Empty(
        message="No catalogs found (Unity Catalog may not be enabled on this workspace).", icon="databricks",
    )
    return ui.Stack(direction="v", gap=3, children=[
        ui.Header("Unity Catalog"),
        ui.Button("Обновить", variant="secondary", on_click=ui.Call("__panel__databricks_catalog")),
        body,
    ])


@ext.panel("databricks_repos_secrets", slot="center", title="Databricks -- Repos & Secrets", center_overlay=True)
async def databricks_repos_secrets_panel(ctx) -> ui.UINode:
    import databricks_client as dbc
    from handlers_connection import _resolve_connection
    from imperal_sdk import ActionResult

    connections = await _load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect your Databricks workspace first.", icon="databricks")
    conn = await _resolve_connection(ctx, "")
    if isinstance(conn, ActionResult):
        return ui.Empty(message=conn.error or "Select a connection.", icon="databricks")
    try:
        repos = await dbc.list_repos(ctx, conn)
    except dbc.ClientFail as exc:
        repos = []
    try:
        scopes = await dbc.list_secret_scopes(ctx, conn)
    except dbc.ClientFail:
        scopes = []

    repo_rows = [{"path": r.get("path", ""), "url": r.get("url", ""), "branch": r.get("branch", "")} for r in repos]
    scope_rows = [{"name": s.get("name", ""), "backend": s.get("backend_type", "")} for s in scopes]
    return ui.Tabs(tabs=[
        {
            "label": "Repos",
            "content": ui.DataTable(
                columns=[
                    ui.DataColumn(key="path", label="Path"),
                    ui.DataColumn(key="url", label="URL"),
                    ui.DataColumn(key="branch", label="Branch"),
                ],
                rows=repo_rows,
            ) if repo_rows else ui.Empty(message="No repos checked out.", icon="databricks"),
        },
        {
            "label": "Secret scopes",
            "content": ui.DataTable(
                columns=[
                    ui.DataColumn(key="name", label="Scope"),
                    ui.DataColumn(key="backend", label="Backend"),
                ],
                rows=scope_rows,
            ) if scope_rows else ui.Empty(message="No secret scopes configured.", icon="databricks"),
        },
    ])
