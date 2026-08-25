# Databricks Connector — идеальный первый запуск

Источник: `ONBOARDING_FIRST_LAUNCH_STANDARD.md`. Целевой пользователь: data/ML
engineer или platform admin, администрирующий собственный Databricks workspace.

## 1. Credential type
Workspace URL (обязателен, вида `https://<instance>.cloud.databricks.com`) +
Personal Access Token (PAT, основной путь) ИЛИ OAuth M2M service principal
(client_id + client_secret, для более enterprise-сценариев) — переключатель режима.

## 2. Идеальный флоу
1. **Первое открытие** — `Empty` со ссылкой "User Settings > Developer > Access tokens"
   и объяснением, что workspace URL — это адрес из адресной строки браузера при открытии
   Databricks (например `https://dbc-a1b2c3d4-e5f6.cloud.databricks.com`), частая ошибка —
   вставляют account console URL (`accounts.cloud.databricks.com`) вместо workspace URL.
2. **Форма** — workspace_url (Input, placeholder "https://dbc-a1b2c3d4-e5f6.cloud.databricks.com"),
   переключатель способа входа (Select: "Personal Access Token" / "OAuth (service principal)"),
   при PAT — access_token (Password), при OAuth — client_id (Input) + client_secret (Password).
3. **После успеха** — сразу `audit_workspace` — сколько кластеров работают без auto-termination
   (утечка costs), сколько SQL warehouses простаивают, самые дорогие job runs за 24ч —
   actionable для инженера с первой секунды.
4. **Clusters-first UX** — центр экрана сразу показывает список кластеров с их текущим
   состоянием (RUNNING/TERMINATED/PENDING) и размером, т.к. это самый частый вопрос
   ("почему растут costs?", "кластер завис?").
5. **Ошибка "wrong URL format"** — если workspace_url указывает на account console
   (`accounts.cloud.databricks.com`) — конкретное сообщение "Это адрес консоли аккаунта,
   а не workspace — нужен URL конкретного workspace (вида https://dbc-XXXX.cloud.databricks.com)",
   а не общее "не удалось подключиться".
6. **Ошибка "invalid token"** — если PAT истёк или отозван — конкретное сообщение об этом
   (Databricks возвращает `INVALID_PARAMETER_VALUE` или 403 с явным текстом), не общая 401.

## 3. Разница с реализацией сейчас
См. `UI_COMPONENT_PLAN.md` §0.
