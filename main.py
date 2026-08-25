"""Entrypoint for the web-kernel and CLI tools (imperal validate/build).

Sets up sys.path, purges stale module cache, then imports ext/chat and all
handler modules so their decorators register on the same Extension instance
-- same pattern as Snowflake Connector's main.py.
"""

import os
import sys

_EXT_DIR = os.path.dirname(os.path.abspath(__file__))
if _EXT_DIR not in sys.path:
    sys.path.insert(0, _EXT_DIR)

_LOCAL = (
    "app", "schemas", "databricks_client",
    "handlers_connection", "handlers_clusters", "handlers_jobs",
    "handlers_sql", "handlers_catalog", "handlers_repos_secrets",
    "handlers_analytics",
    "panels", "panels_settings",
)
for _mod in _LOCAL:
    sys.modules.pop(_mod, None)

from app import ext, chat  # noqa: E402,F401
import handlers_connection  # noqa: E402,F401
import handlers_clusters  # noqa: E402,F401
import handlers_jobs  # noqa: E402,F401
import handlers_sql  # noqa: E402,F401
import handlers_catalog  # noqa: E402,F401
import handlers_repos_secrets  # noqa: E402,F401
import handlers_analytics  # noqa: E402,F401
import panels  # noqa: E402,F401
import panels_settings  # noqa: E402,F401
