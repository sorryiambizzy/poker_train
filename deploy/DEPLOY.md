# Деплой на VDS

> **Факт деплоя (2026-07-04):** приложение развёрнуто на
> `https://poker-teacher.duckdns.org` (VDS 144.31.56.163, Ubuntu 24.04,
> Python 3.12.3, nginx 1.24). Бот: @poker_teacher_private_bot; кнопка меню
> установлена не через BotFather, а вызовом Bot API `setChatMenuButton`
> (см. шаг 6а). SSH — по ключу `~/.ssh/id_ed25519_poker_vds`.

Плейсхолдер `POKER_DOMAIN` во всех командах и конфигах замените на реальный
домен (например `mypoker.duckdns.org`).

## 1. Домен (DuckDNS)
1. Зайти на https://www.duckdns.org (вход через Google/GitHub).
2. Создать поддомен, вписать IP VDS в поле ip → save.
3. Проверить: `dig +short POKER_DOMAIN` возвращает IP сервера.

## 2. Копирование кода
На VDS (Ubuntu/Debian, root или sudo):

    apt update && apt install -y nginx certbot python3-venv rsync
    useradd -r -m -d /opt/poker-teacher poker || true

С локальной машины:

    rsync -a --exclude .venv --exclude __pycache__ --exclude .git \
        ./ root@POKER_DOMAIN:/opt/poker-teacher/

На VDS:

    cd /opt/poker-teacher/backend
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    chown -R poker:poker /opt/poker-teacher

## 3. Секреты

    cat > /etc/poker-teacher.env <<EOF
    BOT_TOKEN=<токен от BotFather>
    DEAL_SECRET=$(openssl rand -hex 32)
    LOG_LEVEL=INFO
    EOF
    chmod 600 /etc/poker-teacher.env

## 4. systemd

    cp /opt/poker-teacher/deploy/poker-teacher.service /etc/systemd/system/
    systemctl daemon-reload
    systemctl enable --now poker-teacher
    curl -s localhost:8001/api/health   # {"status":"ok"}

Логи: `journalctl -u poker-teacher -f`

## 5. nginx + HTTPS

    # сквозная корреляция логов: время запроса + request id
    cat > /etc/nginx/conf.d/poker-logformat.conf <<'EOF'
    log_format poker '$remote_addr [$time_local] "$request" $status '
                     'rt=$request_time rid=$request_id';
    EOF
    mkdir -p /var/www/certbot
    sed s/POKER_DOMAIN/<домен>/g /opt/poker-teacher/deploy/nginx-poker.conf \
        > /etc/nginx/sites-available/poker
    # временно закомментировать ssl-блок (server 443), т.к. сертификата ещё нет
    ln -sf /etc/nginx/sites-available/poker /etc/nginx/sites-enabled/
    nginx -t && systemctl reload nginx
    certbot certonly --webroot -w /var/www/certbot -d POKER_DOMAIN \
        --agree-tos -m <email> --no-eff-email
    # вернуть ssl-блок, перезагрузить nginx
    nginx -t && systemctl reload nginx
    curl -s https://POKER_DOMAIN/api/health

Автопродление: `systemctl list-timers | grep certbot` (ставится пакетом).

## 6. Подключение Mini App к боту
В @BotFather: `/mybots` → выбрать бота → Bot Settings → Menu Button →
Configure Menu Button → URL: `https://POKER_DOMAIN/` → название кнопки:
«Тренажёр». Открыть чат с ботом → кнопка меню → приложение открывается.

## 6а. Альтернатива BotFather: кнопка меню через Bot API

    curl -X POST "https://api.telegram.org/bot<токен>/setChatMenuButton" \
      -H 'Content-Type: application/json' \
      -d '{"menu_button":{"type":"web_app","text":"Тренажёр","web_app":{"url":"https://POKER_DOMAIN/"}}}'

## 7. Обновление версии

    rsync -a --exclude .venv --exclude __pycache__ --exclude .git \
        ./ root@POKER_DOMAIN:/opt/poker-teacher/
    ssh root@POKER_DOMAIN systemctl restart poker-teacher

При изменении фронтенда поднять `?v=N` у style.css/app.js в index.html.
