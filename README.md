# HH.ru Автоотклик — расширение Chrome + платная подписка

**Репозиторий рекомендуется хранить приватным (Private).**

Расширение для Chrome/Яндекс.Браузера: автоматические отклики на вакансии HH.ru с шаблоном сопроводительного письма. **Пробный период 1 день**, далее подписка **250 ₽/месяц**. Поддержка и оплата через Telegram-бота.

---

## Архитектура

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│ Chrome Extension│────▶│ Backend (FastAPI)│◀────│ YooKassa Webhook│
│ hh.ru + popup   │     │ license + payment│     │ (оплата 250₽)   │
└─────────────────┘     └────────┬─────────┘     └─────────────────┘
                                 │
                                 ▼
                         ┌──────────────────┐
                         │ Telegram Bot     │
                         │ FAQ, /pay, GPT   │
                         └──────────────────┘
```

---

## 1. Расширение Chrome

**Папка:** `extension/`

- **Content script** на hh.ru: ищет кнопки «Откликнуться», кликает, подставляет текст из шаблона.
- **Popup:** статус лицензии, настройки (шаблон письма, задержка), код для привязки в боте.
- **Background:** проверка лицензии при старте браузера.

### Иконки

Откройте `extension/create_icons.html` в браузере, нажмите все три кнопки, сохраните скачанные файлы в `extension/icons/`.

### Конфиг

Перед публикацией отредактируйте `extension/config.js`:

```js
const HH_AUTOCLICKER_CONFIG = {
  BACKEND_URL: 'https://ваш-домен.com',
  TELEGRAM_BOT: 'https://t.me/ВашБот'
};
```

### Загрузка в Chrome

1. `chrome://extensions/` → «Режим разработчика» → «Загрузить распакованное»
2. Выберите папку `extension/`

---

## 2. Backend (Python FastAPI)

**Папка:** `backend/`

- `POST /api/license/check` — проверка доступа по `extension_id` (trial 1 день, paid 30 дней)
- `POST /api/license/link` — привязка Telegram к лицензии
- `POST /api/payment/create` — создание платежа ЮKassa 250₽, возврат ссылки
- `POST /api/payment/webhook` — webhook от ЮKassa (payment.succeeded → продление доступа)

### Запуск

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Заполнить .env: YOOKASSA_SHOP_ID, YOOKASSA_SECRET_KEY, SECRET_KEY
uvicorn main:app --host 0.0.0.0 --port 8000
```

### ЮKassa

1. Регистрация: [yookassa.ru](https://yookassa.ru)
2. В личном кабинете: Webhook → URL: `https://ваш-домен.com/api/payment/webhook`, событие `payment.succeeded`
3. В `.env` указать `YOOKASSA_SHOP_ID` и `YOOKASSA_SECRET_KEY`

---

## 3. Telegram-бот

**Папка:** `telegram-bot/`

- **Команды:** `/start`, `/pay`
- **Кнопки:** FAQ (пробный период, оплата, привязка кода, поддержка)
- **Привязка:** пользователь отправляет код из расширения (например `ext_xxxx`) → бот привязывает Telegram к лицензии
- **Оплата:** `/pay` или кнопка «Оплата» → ссылка на ЮKassa 250₽
- **Опционально:** GPT-ответы (если задан `OPENAI_API_KEY`) — как в [gpt-chatbot](https://github.com/Baybikoff/gpt-chatbot)

### Запуск

```bash
cd telegram-bot
pip install -r requirements.txt
cp .env.example .env
# Заполнить: TELEGRAM_BOT_TOKEN, BACKEND_URL
python bot.py
```

---

## Публикация в Chrome Web Store

1. Регистрация разработчика: [developer.chrome.com](https://developer.chrome.com/docs/webstore/register/) — разовый сбор $5
2. Соберите расширение: иконки, `config.js` с вашими URL
3. Загрузите ZIP-архив папки `extension/`
4. Заполните описание, скриншоты, политику конфиденциальности
5. В описании укажите: «Пробный период 1 день. Подписка 250₽/мес. Поддержка в Telegram: @ВашБот»

---

## Поток пользователя

1. Пользователь находит расширение в магазине и устанавливает
2. При первом запуске — 1 день бесплатный trial
3. В popup отображается код и ссылка на Telegram-бота
4. Пользователь в боте отправляет код → привязка
5. Пользователь нажимает «Оплатить» или `/pay` → получает ссылку ЮKassa
6. После оплаты — webhook продлевает доступ на 30 дней
7. Расширение при каждом старте проверяет `/api/license/check` и показывает статус

---

## Лицензия

MIT (для кода). Продукт — платный.
