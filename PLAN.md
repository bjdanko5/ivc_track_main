# ivc_track_main — план работ

Перевод страницы **ivc_track** (отслеживание уведомлений) на программный стек
как в **ivc_pay** (FastAPI + Jinja2 + HTMX + Tailwind + Redis).
Документ — источник правды для рабочих сессий (как PLAN.md в ivc_pay): каждую
сессию делать маленьким куском, сверяясь с эталоном.

Эталон: `/var/www/html/ivc_pay` (структура routes/, modules/, templates/,
static/; паттерны: lifespan в app.py, .env-конфиг, SOAP-клиент с ретраями,
HTMX partial-ответы, Tailwind + Flowbite).

Источник: `/var/www/html/ivc_track` (Streamlit, ветка main).

---

## 1. Назначение и стек

| Слои | Стек |
|---|---|
| Backend | **FastAPI** (async), uvicorn |
| Хранилище | **Redis** (кэш trackReport, сессии таймера) |
| Шаблоны | **Jinja2** |
| Фронтенд | **Tailwind 3.4 + HTMX + Flowbite (free)** |
| SOAP | zeep (шлюз `http://192.168.10.238/ivc_track/ws/ivc_track?wsdl`) |

Переносимый функционал из ivc_track:

1. **Страница отслеживания** `pages/ivc_track.py` — форма «Номер отправления
   (15 знаков)» → SOAP `trackReport(trackID)` → отчёт «История передвижения»:
   шапка (л/с, адрес, ФИО, тип уведомления, отделение, внутр. номер) +
   таблица «Период / Статус» (дата из `%m/%d/%Y %I:%M:%S %p` в `%d.%m.%Y %H:%M:%S`).
   Таймаут сессии 90 с.
2. **AI-чат** (Mistral) на той же странице — вопрос о сервисе/разработчике,
   ответ ≤60 символов, системный промпт из исходника.
3. **Журнал update_payments** (страница `pages/yookassa_return_url.py` без
   IdTran): последние 300 строк `update_payments.log` + обработка
   незавершённых платежей (GetNotAcceptedTranYK → GetMagsYK → find_one →
   AcceptPaymentYK / DeleteTransYK).
4. **Фоновый поллинг** `update_payments.py` — цикл 60 с: те же незавершённые
   платежи + запись в лог (аналог modules/polling в ivc_pay).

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
├── app.py                    # FastAPI + lifespan (Redis, SOAP, поллинг)
├── config.py                 # .env-конфиг (порт 8520, SOAP, Redis, таймаут)
├── PLAN.md                   # этот файл
├── requirements.txt / pyrightconfig.json / tsconfig.json / package.json
├── modules/
│   ├── logger_config/        # логгер + фильтр access-лога uvicorn (как ivc_pay)
│   ├── soap_client/          # клиент шлюза ivc_track: UTF8BasicAuth,
│   │                         #   get_soap_service, call_soap_method (перенос из ivc_pay)
│   ├── tracking/             # trackReport → данные отчёта (dataclass),
│   │                         #   конвертация дат, валидация номера (15 цифр)
│   ├── ai_chat/              # клиент Mistral + системный промпт (ленивый импорт)
│   └── polling/              # фоновый поллинг update_payments (цикл 60 с)
├── routes/
│   ├── __init__.py           # register_routes(app)
│   ├── health.py             # GET /healthz, /health/detailed (Redis/SOAP)
│   ├── deps.py               # get_templates/get_soap/get_redis (app.state)
│   ├── pages/
│   │   └── track.py          # GET /            — страница отслеживания
│   └── api/
│       ├── track.py          # POST /api/track  — SOAP trackReport → partial
│       ├── chat.py           # POST /api/chat   — Mistral → partial
│       └── payments.py       # GET  /api/payments/log    — журнал (partial)
│                            # POST /api/payments/reprocess — обработка незавершённых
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
- Таймаут сессии: 90 с (`session_timeout`), до истечения показывать остаток.
- AI-чат: Mistral, модель `ministral-3b-latest`, `MISTRAL_API_KEY` из env,
  `safe_prompt=True`, ширина ответа ≤60 символов; системный промпт — из
  `pages/ivc_track.py` (копируется дословно в modules/ai_chat/prompt.py).
- update_payments: SOAP zkh_lk1 `http://192.168.10.128/zkh_lk1/ws/WebLK?wsdl`,
  учётка `Администратор` + пустой пароль; методы GetNotAcceptedTranYK,
  GetMagsYK, AcceptPaymentYK, DeleteTransYK; цикл 60 с; лог — файл
  `update_payments.log` (ротация при >1 МБ: перезапись).
- ЮKassa-платежи: `Payment.find_one` / `Configuration.configure` — библиотека
  yookassa (в requirements НЕ добавлена; для переноса поллинга понадобится —
  решить в сессии поллинга; alternativa: REST API ЮKassa через requests).

## 6. План сессий

### Сессия 1 — каркас + страница отслеживания (текущая) ✅/⏳
- PLAN.md, базовые модули: `logger_config`, `soap_client` (перенос из ivc_pay),
  `tracking` (валидация номера, trackReport, форматирование даты).
- config.py: SOAP_URL/SOAP_USERNAME/SOAP_PASSWORD/таймауты, Redis,
  SESSION_TIMEOUT=90, TRACKING_PORT=8520.
- app.py: lifespan (Redis + SOAP), register_routes, Cache-Control no-cache,
  шаблоны/Jinja2, статика.
- routes: health (+ detailed), pages/track, api/track.
- templates: base.html, track.html, partials (_report/_error/_spinner);
  статика: htmx.min.js + flowbite.min.js (скопированы), app.css сборка.
- Тесты: healthz, /, POST /api/track (валидация 15 знаков, mock SOAP,
  формат даты).

### Сессия 2 — таймаут сессии + журнал платежей
- Redis-сессии таймера (90 с) + HTMX-поллинг остатка времени.
- routes/api/payments.py: GET /api/payments/log (300 строк update_payments.log),
  POST /api/payments/reprocess (GetNotAcceptedTranYK → … → DeleteTransYK).

### Сессия 3 — AI-чат Mistral
- modules/ai_chat (клиент + промпт из источника), routes/api/chat.
- Блок чата на странице / (HTMX, частичный ответ).

### Сессия 4 — фоновый поллинг update_payments
- modules/polling (цикл 60 с, ретраи, лог с ротацией >1 МБ).
- Lifespan: старт/остановка; health/detailed — состояние поллинга.
- Решить вопрос yookassa-библиотеки (pip-пакет vs REST ЮKassa).

### Сессия 5 — деплой и документация
- README.md проекта, run_dev.sh (опционально), docs/.
- Прод-рестарт — по явной команде оператора.

## 7. Открытые вопросы

1. yookassa для поллинга: пакет `yookassa` (как в источнике, есть в
   requirements ivc_track) или REST ЮKassa через requests? Решение — сессия 4.
2. Файл журнала `update_payments.log`: в источнике лежит в корне ivc_track
   (продают systemd-скрипты). В новом стеке — каталог `logs/` ivc_track_main
   (путь из config). Согласовать с оператором при сессии 2.
3. AI-чат: `MISTRAL_API_KEY` обязателен (как в источнике: os.environ["…"]),
   отсутствие ключа → инлайн-сообщение «Чат недоступен».

## 8. Журнал изменений

- 31.12.2026 — PLAN.md создан; статика htmx.min.js/flowbite.min.js скопирована
  из ivc_pay. Сессия 1: модули soap_client/tracking, config, routes, шаблоны,
  тесты — см. коммиты.