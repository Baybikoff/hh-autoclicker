"""
Backend для расширения HH Автоотклик: проверка лицензии, приём webhook от ЮKassa.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from database import init_db, check_license, extend_paid_until, get_or_create_license, link_telegram, PAID_DAYS, PRICE_RUB

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    # shutdown if needed


app = FastAPI(title="HH Autoclicker License API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LicenseCheckRequest(BaseModel):
    extension_id: str


class LicenseCheckResponse(BaseModel):
    allowed: bool
    trial_until: str | None = None
    paid_until: str | None = None
    reason: str | None = None


@app.post("/api/license/check", response_model=LicenseCheckResponse)
async def api_license_check(body: LicenseCheckRequest):
    if not body.extension_id or len(body.extension_id) > 128:
        raise HTTPException(status_code=400, detail="Invalid extension_id")
    result = await check_license(body.extension_id)
    return LicenseCheckResponse(
        allowed=result["allowed"],
        trial_until=result.get("trial_until"),
        paid_until=result.get("paid_until"),
        reason=result.get("reason"),
    )


class LinkRequest(BaseModel):
    extension_id: str
    telegram_id: int


@app.post("/api/license/link")
async def api_license_link(body: LinkRequest):
    """Привязать Telegram-аккаунт к лицензии (для бота)."""
    if not body.extension_id or not body.telegram_id:
        raise HTTPException(status_code=400, detail="Invalid request")
    await link_telegram(body.extension_id, body.telegram_id)
    return {"ok": True}


# ——— ЮKassa webhook ———
# В личном кабинете ЮKassa указать URL: https://your-domain.com/api/payment/webhook
# И включить уведомления payment.succeeded

WEBHOOK_SECRET = os.environ.get("SECRET_KEY", "change-me")


@app.post("/api/payment/webhook")
async def yookassa_webhook(request: dict):
    # ЮKassa шлёт событие в поле event: payment.succeeded и т.д.
    event = request.get("event")
    if event != "payment.succeeded":
        return {"ok": True}

    obj = request.get("object", {})
    payment_id = obj.get("id")
    status = obj.get("status")
    amount = obj.get("amount", {})
    value = amount.get("value")
    currency = amount.get("currency", "")
    metadata = obj.get("metadata", {})
    extension_id = metadata.get("extension_id")

    if status != "succeeded" or currency != "RUB" or not extension_id:
        return {"ok": True}

    # Сумма 250 руб — продлеваем на месяц
    if value and float(value) >= PRICE_RUB:
        await extend_paid_until(extension_id, PAID_DAYS)

    return {"ok": True}


class CreatePaymentRequest(BaseModel):
    extension_id: str
    return_url: str = ""


# Ссылка на оплату: фронт или бот запрашивает create_payment, получает link
@app.post("/api/payment/create")
async def create_payment(body: CreatePaymentRequest):
    """Создать платёж ЮKassa на 250 руб, вернуть ссылку на оплату."""
    try:
        from yookassa import Payment, Configuration
        Configuration.account_id = os.environ.get("YOOKASSA_SHOP_ID")
        Configuration.secret_key = os.environ.get("YOOKASSA_SECRET_KEY")
    except Exception as e:
        raise HTTPException(status_code=500, detail="Payment not configured")

    payment = Payment.create({
        "amount": {"value": str(PRICE_RUB), "currency": "RUB"},
        "confirmation": {"type": "redirect", "return_url": body.return_url or "https://t.me/YourHHAutoclickerBot"},
        "capture": True,
        "description": "HH Автоотклик — подписка 1 месяц",
        "metadata": {"extension_id": body.extension_id},
    })
    return {
        "payment_id": payment.id,
        "confirmation_url": payment.confirmation.confirmation_url,
        "amount": PRICE_RUB,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
