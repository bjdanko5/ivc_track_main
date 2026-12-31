# AGENTS.md — ivc_track_main

Общие правила, операционные правила, флоу-триггер и palace-контракт — в глобальном
слое (репо bjdanko5/agent-rule → ~/.pi/agent/AGENTS.md). Здесь — только специфика
проекта. Не дублировать общее.

## Проект (ivc_track_main)
- Назначение: перевод страницы `ivc_track` на программный стек как в `ivc_pay`
  (FastAPI + Jinja2 + HTMX + Tailwind + Redis).
- Стек: Python 3.12, FastAPI 0.168, uvicorn, jinja2, redis, zeep/requests
  (SOAP-шлюз), python-dotenv, python-multipart; тесты pytest + httpx/httpx2 +
  fakeredis. Фронтенд: Tailwind 3.4 + Flowbite + htmx (сборка `npm run build:css`).
- Git: `https://github.com/bjdanko5/ivc_track_main`, ветка `main`.
  Коммитить только свои файлы (`git add <файл>`, не `-A`).
- Порт по умолчанию: 8520 (см. `config.py`); прод-деплой/рестарт — только по
  явной команде пользователя.

### Проверки (после каждой правки)
- `.venv/bin/python -m pytest -q` — все зелёные;
- `npx --no-install pyright` — strict, 0 ошибок, без `# type: ignore`;
- `npx --no-install tsc --noEmit` — 0 ошибок;
- `npm run build:css` — после правок шаблонов с НОВЫМИ Tailwind-классами
  (иначе классов нет в app.css);
- правки Python-модулей → перезапуск приложения; правки шаблонов/JS → hard
  refresh (Ctrl+F5).

### Память — параметры проекта
- wing: `ivc_track_main`; `agent_name: "pi"`; комнаты: structure, diary.
