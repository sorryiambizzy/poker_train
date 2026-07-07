# Poker Teacher — тренажёр покерных комбинаций (Texas Hold'em)

Telegram Mini App для тренировки быстрой оценки покерных комбинаций.
Пользователь видит случайную раздачу (свои 2 карты + флоп/тёрн/ривер),
перетаскивает в списке комбинации, которые реально могут собраться к
вскрытию, ранжируя их по вероятности, и получает обратную связь: что
угадано, что пропущено, что выбрано ошибочно и верен ли порядок — с
точными вероятностями и объяснением по каждой комбинации.

Рабочий инстанс: https://poker-teacher.duckdns.org (бот
[@poker_teacher_private_bot](https://t.me/poker_teacher_private_bot)).

## Как это работает

1. `POST /api/deal` генерирует раздачу и возвращает её вместе с
   `deal_token` — HMAC-подписанным слепком карт. Сервер ничего не хранит
   между запросами (stateless, без БД).
2. Комбинация считается «возможной», если к риверу среди 7 карт (2 свои +
   5 стола) она составляется. Вероятность каждого типа считается **точным
   комбинаторным перебором** доборов из оставшейся колоды: на флопе
   C(45,2) = 990 вариантов доски, на тёрне 44, на ривере всё
   детерминировано. Порог попадания в эталон — вероятность ≥ 2%.
3. Пользователь перетаскивает комбинации выше разделителя «ниже не
   соберётся» в порядке убывания вероятности (drag-and-drop на Pointer
   Events, без зависимостей).
4. `POST /api/answer` пересчитывает эталон по токену и оценивает два
   навыка: **обнаружение** (верно/пропущено/лишнее) и **порядок** —
   попарное сравнение среди верно отмеченных, пары с разницей вероятностей
   < 2 п.п. считаются ничьими.

## Стек

- **Бэкенд**: Python 3.12, FastAPI + uvicorn. Ядро (карты, оценка руки,
  вероятности, сверка ответа) — чистые функции без I/O.
- **Фронтенд**: ванильные HTML/CSS/JS без сборки + официальный
  `telegram-web-app.js`. Карты — CSS-блоки с Unicode-мастями, тема
  подхватывается из Telegram.
- **Авторизация**: валидация Telegram `initData` (HMAC-SHA256) в каждом
  запросе, заголовок `X-Telegram-Init-Data`.
- **Деплой**: VDS, nginx (статика + прокси `/api`), systemd, Let's Encrypt,
  домен DuckDNS.

## Структура проекта

```
backend/
  app/
    main.py          # FastAPI: роуты, middleware, раздача статики
    auth.py          # проверка Telegram initData
    cards.py         # модель карт, генератор раздач
    evaluator.py     # 7 карт → множество присутствующих типов комбинаций
    probability.py   # точный перебор доборов, вероятности по типам
    grading.py       # сверка ответа: обнаружение + порядок, объяснения
    deal_token.py    # HMAC-подпись раздачи (stateless)
  tests/             # pytest
  requirements.txt
frontend/            # index.html, app.js, style.css
deploy/              # nginx-конфиг, systemd-юнит, DEPLOY.md
docs/                # дизайн-документы и журнал решений
```

## Запуск локально

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
DEV_MODE=1 DEAL_SECRET=dev-secret .venv/bin/uvicorn app.main:app --port 8001
```

Открыть http://localhost:8001 — `DEV_MODE=1` отключает проверку
Telegram-авторизации, приложение работает в обычном браузере.

Переменные окружения:

| Переменная | Назначение |
|---|---|
| `BOT_TOKEN` | токен бота — для валидации initData (не нужен при `DEV_MODE=1`) |
| `DEAL_SECRET` | ключ HMAC-подписи deal_token (обязателен) |
| `DEV_MODE` | `1` — пропуск авторизации для локальной разработки |
| `LOG_LEVEL` | уровень логирования, по умолчанию `INFO` |

## Тесты

```bash
cd backend && .venv/bin/python -m pytest
```

Покрывают evaluator (все 9 типов + граничные случаи вроде стрита-«колеса»),
probability (сверка с известными величинами: флеш-дро ≈ 35% и т.д.),
grading (обнаружение, порядок, ничьи, fallback на `selected`) и API.

## API

Все эндпоинты требуют валидный `initData` в заголовке
`X-Telegram-Init-Data` (401 при невалидном).

- `GET /api/health` → `{"status": "ok"}`
- `POST /api/deal` `{stage?: "flop"|"turn"|"river"|"random"}` → раздача,
  чек-лист из 9 типов комбинаций и `deal_token`
- `POST /api/answer` `{deal_token, ranked: ["pair", "flush", ...]}` →
  `correct/missed/wrong`, `order_errors`, `true_order`, `order_pairs`,
  `explanations` с вероятностями. Поле `selected` (чекбоксы) принимается
  как fallback — тогда оценивается только обнаружение.

Формат карты: `<ранг><масть>` — `Ah`, `Td`, `2c` (h/d/c/s).

## Деплой

Пошаговая инструкция — в [deploy/DEPLOY.md](deploy/DEPLOY.md): DuckDNS,
rsync на VDS, systemd-юнит, nginx + certbot, подключение Mini App к боту
через `setChatMenuButton`.

## Документация

- [docs/superpowers/specs/2026-07-02-poker-trainer-design.md](docs/superpowers/specs/2026-07-02-poker-trainer-design.md) — дизайн MVP
- [docs/superpowers/specs/2026-07-04-ranking-dnd-design.md](docs/superpowers/specs/2026-07-04-ranking-dnd-design.md) — ранжирование drag-and-drop
- [docs/DECISIONS.md](docs/DECISIONS.md) — журнал принятых решений

## Вне рамок MVP (заложено архитектурой)

- Статистика и история ответов (SQLite поверх ядра).
- Режим оппонентов (оценка возможных рук противников).
- Балльная система (задел — счётчик `order_pairs` в ответе API).
