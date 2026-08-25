# Databricks Connector — UI component plan

Источники: `Docs/session-notes/UI_COMPONENT_VOCABULARY.md`, `UI_INTERFACE_STANDARD.md`.
Основано на `IDEAL_ONBOARDING.md` этого приложения.

## 0. Разница с идеалом
Идеал предлагает live-обновление статуса кластера и inline-валидацию workspace URL
по мере ввода — сегодняшние примитивы не поддерживают ни live-push, ни валидацию на
инпуте. Компромисс: `ui.Button`("Обновить") рядом со списком кластеров вместо
live-статуса; текст-подсказка формата вынесена в placeholder + Empty-состояние
вместо inline-валидации.

## 1. Компоненты

| Экран | Примитивы | Почему именно эти |
|---|---|---|
| Sidebar (left) | `ui.Stack`(align="start") + account label + `ui.Divider` + navigation `ui.ListItem`(Clusters/Jobs/SQL Warehouses/Unity Catalog/Repos/Secrets) + `ui.Button`("App settings") | Без карточек по стандарту, один "App settings" в самом низу. |
| Connect form (sidebar, до подключения) | `ui.Form`(full_width, action="connect_databricks") с `_field()`-обёрнутыми `ui.Input`(label="Workspace URL", placeholder="https://dbc-a1b2c3d4-e5f6.cloud.databricks.com") + `ui.Select`(label="Способ входа", options=[PAT, OAuth]) + `ui.Password`(label="Access token" или "Client secret") + `ui.Input`(label="Client ID", условно) | Контейнер растянут на всю ширину сайдбара (`align="stretch"`), каждое поле с лейблом через `_field()`, плейсхолдер контекстный. Нет дублирующих инструкций — полный walkthrough только в App settings. |
| Clusters (center, `center_overlay=True`) | `ui.DataTable`(name, state Badge, node_type, workers, autotermination_minutes) + row actions (`ui.Button`("Start"/"Terminate"/"Restart")) + `ui.Button`("Обновить") | `DataTable` — табличный список ресурсов, Badge — визуальный статус RUNNING/TERMINATED. |
| Jobs (center) | `ui.DataTable`(job_id, name, schedule, last_run_status Badge, last_run_duration) + row action `ui.Button`("Run now") | Тот же паттерн, что Snowflake's warehouses_panel (проверенный). |
| SQL Warehouses (center) | `ui.DataTable`(name, size, state Badge, auto_stop_mins) + row actions (Start/Stop) | Databricks SQL warehouses — отдельная сущность от clusters, аналогичный UI. |
| Unity Catalog (center) | `ui.Tree`(catalog → schema → table иерархия) + выбор узла показывает `ui.KeyValue`(owner, table_type, created_at) | `Tree` — единственный примитив словаря для 3-уровневой иерархии, тот же паттерн что Snowflake's databases_panel. |
| Repos (center) | `ui.DataTable`(path, url, branch) + `ui.Button`("Pull latest") | Git integration — список синхронизированных репозиториев рабочей области. |
| Secrets scopes (center) | `ui.DataTable`(scope, backend_type) + вложенный список ключей через `ui.ListItem`(expandable) | Secrets — только имена ключей никогда не значения, тот же принцип что CyberArk/Snowflake grants. |
| audit_workspace (value-add) | `ui.Stats`(4 метрики: кластеры без autotermination, простаивающие SQL warehouses, failed jobs за 24ч, топ дорогой job run) + `ui.Alert`(type="warn") для критичных находок | `Stats` — компактная сводка, `Alert` — акцент на находках. |
| Ошибки подключения | `ui.Alert`(type="error", message=конкретная причина: wrong URL format / invalid token / 403) | Конкретные сообщения по `IDEAL_ONBOARDING.md` §2. |
| App settings (модалка/settings-панель) | `ui.Stack` с полным walkthrough (как выпустить PAT, как настроить service principal) + `_field()`-обёрнутые поля + `ui.Button`("Отключить", variant="danger") | Единственное место для инструкций — не дублируется в сайдбаре. |
