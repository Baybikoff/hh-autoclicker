"""
Telegram-бот для расширения HH Автоотклик: привязка кода, FAQ, ссылка на оплату 250₽/мес.
Опционально: ответы через GPT (если задан OPENAI_API_KEY).
"""
import os
import logging
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from dotenv import load_dotenv
import httpx

load_dotenv()
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
BACKEND_URL = os.environ.get("BACKEND_URL", "").rstrip("/")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# ——— FAQ ———
FAQ = {
    "trial": (
        "🕐 **Пробный период**\n\n"
        "После установки расширения вам доступен 1 день бесплатного использования. "
        "Затем нужно оформить подписку — 250 ₽/месяц."
    ),
    "pay": (
        "💳 **Оплата**\n\n"
        "Подписка стоит 250 ₽ в месяц. Оплата через ЮKassa (банковская карта, СБП и др.). "
        "После оплаты доступ продлевается автоматически на 30 дней. "
        "Нажмите кнопку «Оплатить» в меню или отправьте команду /pay после привязки кода."
    ),
    "code": (
        "🔑 **Код из расширения**\n\n"
        "Откройте расширение в браузере (иконка на панели). Ваш код показан в popup — скопируйте его и отправьте сюда боту. "
        "Код привязывает этот Telegram-аккаунт к вашей лицензии, чтобы вы могли оплачивать и получать уведомления."
    ),
    "support": (
        "📩 **Поддержка**\n\n"
        "По вопросам работы расширения и оплаты пишите сюда. "
        "Если включён режим GPT — можете задать любой вопрос по использованию."
    ),
}


async def get_license_from_backend(extension_id: str):
    if not BACKEND_URL:
        return None
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post(
                f"{BACKEND_URL}/api/license/check",
                json={"extension_id": extension_id},
                timeout=10.0,
            )
            if r.status_code == 200:
                return r.json()
        except Exception as e:
            logger.warning("Backend license check failed: %s", e)
    return None


async def link_code_to_telegram(extension_id: str, telegram_id: int):
    if not BACKEND_URL:
        return False
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post(
                f"{BACKEND_URL}/api/license/link",
                json={"extension_id": extension_id, "telegram_id": telegram_id},
                timeout=10.0,
            )
            return r.status_code == 200
        except Exception as e:
            logger.warning("Backend link failed: %s", e)
    return False


RETURN_URL = os.environ.get("PAYMENT_RETURN_URL", "https://t.me/YourHHAutoclickerBot")


async def create_payment_link(extension_id: str) -> str | None:
    if not BACKEND_URL:
        return None
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post(
                f"{BACKEND_URL}/api/payment/create",
                json={"extension_id": extension_id, "return_url": RETURN_URL},
                timeout=10.0,
            )
            if r.status_code == 200:
                data = r.json()
                return data.get("confirmation_url")
        except Exception as e:
            logger.warning("Backend create payment failed: %s", e)
    return None


# Храним привязку telegram_id -> extension_id в памяти (можно заменить на БД в бэкенде)
user_codes = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("❓ Пробный период", callback_data="faq_trial")],
        [InlineKeyboardButton("💳 Оплата", callback_data="faq_pay")],
        [InlineKeyboardButton("🔑 Как привязать код", callback_data="faq_code")],
        [InlineKeyboardButton("📩 Поддержка", callback_data="faq_support")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Привет! Я бот для расширения **HH.ru Автоотклик**.\n\n"
        "Выберите пункт меню или отправьте **код из расширения** (чтобы привязать аккаунт и оплатить подписку).",
        reply_markup=reply_markup,
        parse_mode="Markdown",
    )


async def faq_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data.replace("faq_", "")
    if key in FAQ:
        await query.edit_message_text(FAQ[key], parse_mode="Markdown")
    if key == "pay":
        uid = update.effective_user.id
        ext_id = user_codes.get(uid)
        if ext_id:
            url = await create_payment_link(ext_id)
            if url:
                pay_keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Перейти к оплате", url=url)]])
                await query.message.reply_text("Ссылка на оплату 250 ₽/мес:", reply_markup=pay_keyboard)
            else:
                await query.message.reply_text("Сервис оплаты временно недоступен. Попробуйте позже.")
        else:
            await query.message.reply_text("Сначала отправьте код из расширения (см. «Как привязать код»).")


async def pay_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ext_id = user_codes.get(uid)
    if not ext_id:
        await update.message.reply_text("Сначала отправьте код из расширения. Откройте расширение в браузере и скопируйте код.")
        return
    url = await create_payment_link(ext_id)
    if url:
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Оплатить 250 ₽", url=url)]])
        await update.message.reply_text("Подписка на 1 месяц — 250 ₽. После оплаты доступ продлится автоматически.", reply_markup=keyboard)
    else:
        await update.message.reply_text("Сервис оплаты временно недоступен.")


async def handle_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text or len(text) > 128:
        return
    # Код из расширения обычно вида ext_xxxx
    if not text.startswith("ext_"):
        return
    extension_id = text
    uid = update.effective_user.id
    lic = await get_license_from_backend(extension_id)
    if not lic:
        await update.message.reply_text("Не удалось проверить код. Проверьте правильность или попробуйте позже.")
        return
    ok = await link_code_to_telegram(extension_id, uid)
    if ok:
        user_codes[uid] = extension_id
    else:
        user_codes[uid] = extension_id  # сохраняем локально для /pay
    status = "активна" if lic.get("allowed") else "неактивна"
    paid = lic.get("paid_until")
    trial = lic.get("trial_until")
    msg = f"Код привязан. Лицензия: {status}."
    if trial:
        msg += f"\nПробный период до: {trial[:10]}"
    if paid:
        msg += f"\nОплачено до: {paid[:10]}"
    msg += "\n\nКоманда /pay — получить ссылку на оплату."
    await update.message.reply_text(msg)


async def gpt_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not OPENAI_API_KEY:
        await update.message.reply_text("Задайте вопрос через кнопки меню или напишите в поддержку.")
        return
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=OPENAI_API_KEY)
        user_text = (update.message.text or "").strip()
        if not user_text:
            return
        resp = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Ты помощник по расширению HH.ru Автоотклик для браузера. Отвечай кратко и по делу."},
                {"role": "user", "content": user_text},
            ],
            max_tokens=500,
        )
        reply = resp.choices[0].message.content
        if reply:
            await update.message.reply_text(reply)
    except Exception as e:
        logger.exception("GPT error")
        await update.message.reply_text("Не удалось сформировать ответ. Попробуйте позже или выберите пункт из меню.")


async def fallback_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if text.startswith("ext_"):
        await handle_code(update, context)
        return
    if OPENAI_API_KEY:
        await gpt_reply(update, context)
    else:
        await update.message.reply_text("Отправьте код из расширения (начинается с ext_) или выберите пункт меню.")


# Добавить в бэкенд endpoint для привязки telegram_id
def add_link_endpoint_to_backend():
    # В main.py бэкенда нужно добавить POST /api/license/link
    pass


if __name__ == "__main__":
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("pay", pay_cmd))
    application.add_handler(CallbackQueryHandler(faq_callback, pattern="^faq_"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, fallback_message))
    application.run_polling(allowed_updates=Update.ALL_TYPES)
