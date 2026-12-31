# ivc_track_main — план работ

Перевод страницы **ivc_track** (отслеживание уведомлений) на программный стек
как в **ivc_pay** (FastAPI + Jinja2 + HTMX + Tailwind + Redis).
Документ — источник правды для рабочих сессий (как PLAN.md в ivc_pay): каждую
сессию делать маленьким куском, сверяясь с эталоном.

Эталон: `/var/www/html/ivc_pay` (структура routes/, modules/, templates/,
static/; паттерны: lifespan в app.py, .env-конфиг, SOAP-клиент с ретраями,
HTMX partial-ответы, Tailwind + Flowbite).

Источник: `/var/www/html/ivc_track` (Streamlit, ветка main).

> **Решение оператора от 31.12.2026 (объём проекта сокращён):**
> ИСКЛЮЧЕНО из переноса —
> 1. **AI-чат Mistral** (бывшая сессия 3) — не переносить;
> 2. **Таймаут сессии 90 с (Redis) + журнал update_payments.log +
>    репроцессинг незавершённых платежей** (бывшая сессия 2) — не переносить;
> 3. **Фоновый поллинг update_payments** (бывшая сессия 4) — не переносить.
> Осталось: страница отслеживания уведомлений (SOAP trackReport).
> Разделы ниже сохранены с пометкой исключения для истории решений.

---

## 1. Назначение и стек

| Слои | Стек |
|---|---|
| Backend | **FastAPI** (async), uvicorn |
| Шаблоны | **Jinja2** |
| Фронтенд | **Tailwind 3.4 + HTMX + Flowbite (free)** |
| SOAP | zeep (шлюз `http://192.168.10.238/ivc_track/ws/ivc_track?wsdl`) |

Переносимый функционал из ivc_track:

1. **Страница отслеживания** `pages/ivc_track.py` — форма «Номер отправления
   (15 знаков)» → SOAP `trackReport(trackID)` → отчёт «История передвижения»:
   шапка (л/с, адрес, ФИО, тип уведомления, отделение, внутр. номер) +
   таблица «Период / Статус» (дата из `%m/%d/%Y %I:%M:%S %p` в `%d.%m.%Y %H:%M:%S`).

~~2. **AI-чат** (Mistral) на той же странице~~ — ❌ **исключено решением
оператора от 31.12.2026** (бывшая сессия 3).

~~3. **Журнал update_payments** + обработка незавершённых платежей~~ — ❌
**исключено решением оператора от 31.12.2026** (бывшая сессия 2).

~~4. **Фоновый поллинг** `update_payments.py`~~ — ❌ **исключено решением
оператора от 31.12.2026** (бывшая сессия 4).

НЕ переносим: `pages/yookassa.py` и возврат ЮKassa с IdTran — это контур
оплаты, уже реализованный в **ivc_pay** (§7 PLAN.md ivc_pay); дублировать
нельзя. Страница ivc_track_main остаётся «трекинг уведомлений».

## 2. Репозиторий и окружение

- Remote: `https://github.com/bjdanko5/ivc_track_main`, ветка `main`.
- Порт по умолчанию **8520** (config.py).
- Коммитить только свои файлы (`git add <файл>`, не `-A`). Push в origin/main
  разрешён без дополнительных вопросов.
- Прод-деплой/рестарт — только по явной команде.

## 3. Структура проекта (цель)

```
ivc_track_main/
├── app.py                    # FastAPI + lifespan (Redis, SOAP)
├── config.py                 # .env-конфиг (порт 8520, SOAP)
├── PLAN.md                   # этот файл
├── requirements.txt / pyrightconfig.json / tsconfig.json / package.json
├── modules/
│   ├── logger_config/        # логгер + фильтр access-лога uvicorn (как ivc_pay)
│   ├── soap_client/          # клиент шлюза ivc_track: UTF8BasicAuth,
│   │                         #   get_soap_service, call_soap_method (перенос из ivc_pay)
│   ├── tracking/             # trackReport → данные отчёта (dataclass),
│   │                         #   конвертация дат, валидация номера (15 цифр)
│   └── polling/              # ❌ ИСКЛЮЧЕНО решением оператора от 31.12.2026
│                            #   (бывший фоновый поллинг update_payments)
├── routes/
│   ├── __init__.py           # register_routes(app)
│   ├── health.py             # GET /healthz, /health/detailed (Redis/SOAP)
│   ├── deps.py               # get_templates/get_soap/get_redis (app.state)
│   ├── pages/
│   │   └── track.py          # GET /            — страница отслеживания
│   └── api/
│       ├── track.py          # POST /api/track  — SOAP trackReport → partial
│       └── payments.py       # ❌ ИСКЛЮЧЕНО решением оператора от 31.12.2026
│                            #   (журнал + репроцессинг, бывшая сессия 2)
├── templates/
│   ├── base.html             # каркас (Tailwind, htmx, flowbite, тосты)
│   ├── track.html            # страница отслеживания
│   └── partials/
│       ├── _report.html      # отчёт (шапка + таблица статусов)
│       ├── _error.html       # сообщение об ошибке
│       └── _spinner.html     # HTMX-индикатор
├── static/
│   ├── css/ (input.css → app.css, сборка tailwindcss)
│   └── js/ (app.js + вендорные htmx.min.js, flowbite.min.js)
├── tests/                    # pytest + httpx2 TestClient + fakeredis
└── docs/
```

❌ AI-чат (бывший модуль `modules/ai_chat/`) — **исключено решением оператора
от 31.12.2026**; в структуру не входит.

## 4. Соглашения по коду (по эталону ivc_pay)

- pyright **strict**, 0 ошибок, без `# type: ignore`; границы zeep/requests —
  Any (паттерн modules/soap_client в ivc_pay);
- ошибки SOAP — кортеж `(результат, ошибка)` на границе примитивов, выше —
  исключения (`TrackingError`);
- HTMX: статус всегда 200, ошибки формы — инлайн partial'ом;
- `.env` — источник правды; дефолты только для PORT (8520) и HOST;
- Tailwind-классы только из `templates/**/*.html` и `static/js/**/*.js`
  (после новых классов — `npm run build:css`).

## 5. Факты из источника (ivc_track)

- SOAP-сервис: `http://192.168.10.238/ivc_track/ws/ivc_track?wsdl`,
  учётка `Администратор` / `71243339`, Basic Auth UTF-8 (кириллица в теле).
- Метод `trackReport(trackID=<int>)` → JSON-строка:
  `{"Отправление": {...}, "Статусы": [{"Период": "...", "Статус": "..."}, ...]}`.
  Поля Отправления: ЛицевойСчет, НомерОтправления, Адрес, ФИО, Автор,
  НомерПачки, Заказчик, Телефон, ОтделениеДляОтправки,
  ВнутреннийНомерУведомления, ТипУведомления.
  `Отправление.НомерОтправления` пуст → «не зарегистрирован».
- Номер отправления — ровно **15 цифр** (иначе ошибка «Введите 15-значный
  Номер отправления…»).
- Дата в Статусах: `%m/%d/%Y %I:%M:%S %p` → вывод `%d.%m.%Y %H:%M:%S`.
- ~~Таймаут сессии: 90 с (`session_timeout`)~~ — ❌ исключено решением
  оператора от 31.12.2026.
- ~~AI-чат: Mistral, модель `ministral-3b-latest`…~~ — ❌ исключено решением
  оператора от 31.12.2026.
- ~~update_payments: SOAP zkh_lk1…~~ — ❌ исключено решением оператора
  от 31.12.2026.

## 6. План сессий

### Сессия 1 — каркас + страница отслеживания ✅ (выполнена)
- PLAN.md, базовые модули: `logger_config`, `soap_client` (перенос из ivc_pay),
  `tracking` (валидация номера, trackReport, форматирование даты).
- config.py: SOAP_URL/SOAP_USERNAME/SOAP_PASSWORD/таймауты, Redis,
  PORT=8520.
- app.py: lifespan (Redis + SOAP), register_routes, Cache-Control no-cache,
  шаблоны/Jinja2, статика.
- routes: health (+ detailed), pages/track, api/track.
- templates: base.html, track.html, partials (_report/_error/_spinner);
  статика: htmx.min.js + flowbite.min.js, app.css сборка.
- Тесты: healthz, /, POST /api/track (валидация 15 знаков, mock SOAP,
  формат даты).

### ~~Сессия 2 — таймаут сессии + журнал платежей~~ ❌ ИСКЛЮЧЕНО
Решение оператора от 31.12.2026: таймаут сессии 90 с, журнал
update_payments.log и репроцессинг незавершённых платежей **не переносятся**.

### ~~Сессия 3 — AI-чат Mistral~~ ❌ ИСКЛЮЧЕНО
Решение оператора от 31.12.2026: AI-чат **не переносится**.

### ~~Сессия 4 — фоновый поллинг update_payments~~ ❌ ИСКЛЮЧЕНО
Решение оператора от 31.12.2026: фоновый поллинг **не переносится**.

### Сессия 2 (новая нумерация) — деплой и документация
- README.md проекта, run_dev.sh (опционально), docs/.
- Прод-рестарт — по явной команде оператора.

## 7. Открытые вопросы

1. ~~yookassa для поллинга: пакет `yookassa` или REST ЮKassa через requests?~~
   — ❌ закрыт решением оператора от 31.12.2026 (поллинг исключён).
2. ~~Файл журнала `update_payments.log`~~ — ❌ закрыт решением оператора
   от 31.12.2026 (журнал исключён).
3. ~~AI-чат: `MISTRAL_API_KEY`~~ — ❌ закрыт решением оператора от
   31.12.2026 (AI-чат исключён).

Открытых вопросов нет.

## 8. Журнал изменений

- 31.12.2026 — PLAN.md создан; статика htmx.min.js/flowbite.min.js скопирована
  из ivc_pay. Сессия 1: модули soap_client/tracking, config, routes, шаблоны,
  тесты — см. коммиты.
- 31.12.2026 — решение оператора: исключены AI-чат, таймаут сессии/журнал
  update_payments, фоновый поллинг. Удалены SESSION_TIMEOUT/MISTRAL_* из
  config.py и .env.example; Redis оставлен в стеке (healthcheck, сессии —
  по мере необходимости). Пересчёт сессий: осталась сессия 2 (деплой).