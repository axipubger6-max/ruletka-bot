import os
import random
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
BASE_URL = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("WEBAPP_URL", "")
PORT = int(os.environ.get("PORT", 8000))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Oddiy vaqtinchalik xotira (keyinchalik bazaga o'tkazamiz)
users_data = {}


def get_user(user_id: int, full_name: str = "Foydalanuvchi"):
    if user_id not in users_data:
        users_data[user_id] = {
            "name": full_name,
            "balance": 0,
            "spins": 3,
            "referrals": 0,
        }
    return users_data[user_id]


def main_keyboard(user_id: int):
    webapp_url = f"{BASE_URL}/webapp?user_id={user_id}" if BASE_URL else "https://example.com"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎡 Ruletkani ochish", web_app=WebAppInfo(url=webapp_url))],
            [
                InlineKeyboardButton(text="💰 Balans", callback_data="balance"),
                InlineKeyboardButton(text="👥 Referal", callback_data="ref"),
            ],
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: Message):
    u_id = message.from_user.id
    name = message.from_user.full_name or "Do'st"
    user = get_user(u_id, name)

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2 and parts[1].startswith("ref_"):
        try:
            inviter_id = int(parts[1].replace("ref_", ""))
            if inviter_id != u_id and inviter_id in users_data:
                users_data[inviter_id]["referrals"] += 1
                users_data[inviter_id]["spins"] += 1
        except ValueError:
            pass

    text = (
        f"Salom, <b>{name}</b>! 👋\n\n"
        f"🎡 Ruletka botiga xush kelibsiz!\n"
        f"💰 Balans: <b>{user['balance']} so'm</b>\n"
        f"🔄 Aylanishlar: <b>{user['spins']} ta</b>"
    )
    await message.answer(text, reply_markup=main_keyboard(u_id), parse_mode="HTML")


@dp.callback_query(F.data == "balance")
async def cb_balance(call: CallbackQuery):
    user = get_user(call.from_user.id, call.from_user.full_name or "Do'st")
    await call.answer()
    await call.message.answer(
        f"💰 Sizning balansingiz: <b>{user['balance']} so'm</b>\n"
        f"🔄 Qolgan aylanishlar: <b>{user['spins']} ta</b>",
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "ref")
async def cb_ref(call: CallbackQuery):
    u_id = call.from_user.id
    user = get_user(u_id, call.from_user.full_name or "Do'st")
    bot_info = await bot.get_me()
    ref_link = f"https://t.me/{bot_info.username}?start=ref_{u_id}"
    await call.answer()
    await call.message.answer(
        f"👥 Taklif qilingan do'stlar: <b>{user['referrals']} ta</b>\n"
        f"🔗 Sizning havolangiz:\n<code>{ref_link}</code>",
        parse_mode="HTML",
    )


async def webapp_page(request: web.Request):
    user_id = int(request.query.get("user_id", "0"))
    user = get_user(user_id)
    html = f"""
    <!DOCTYPE html>
    <html lang="uz">
    <head>
      <meta charset="UTF-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0" />
      <title>Ruletka</title>
      <script src="https://telegram.org/js/telegram-web-app.js"></script>
      <style>
        body {{ font-family: Arial, sans-serif; background: #111827; color: #fff; text-align: center; padding: 24px; }}
        .card {{ background: #1f2937; border-radius: 16px; padding: 20px; max-width: 380px; margin: 0 auto; }}
        button {{ background: #10b981; color: #fff; border: none; padding: 14px 24px; border-radius: 12px; font-size: 16px; cursor: pointer; width: 100%; margin-top: 16px; }}
        .prize {{ font-size: 22px; margin-top: 16px; color: #34d399; min-height: 30px; }}
      </style>
    </head>
    <body>
      <div class="card">
        <h2>🎡 Omad Ruletkasi</h2>
        <p>Balans: <strong id="bal">{user['balance']}</strong> so'm</p>
        <p>Aylanishlar: <strong id="spins">{user['spins']}</strong> ta</p>
        <div class="prize" id="prize"></div>
        <button onclick="spin()">Aylantirish</button>
      </div>
      <script>
        const tg = window.Telegram?.WebApp;
        if (tg) tg.expand();
        async function spin() {{
          const res = await fetch('/api/spin?user_id={user_id}', {{ method: 'POST' }});
          const data = await res.json();
          if (data.error) {{
            document.getElementById('prize').innerText = data.error;
            return;
          }}
          document.getElementById('bal').innerText = data.balance;
          document.getElementById('spins').innerText = data.spins;
          document.getElementById('prize').innerText = "Yutuq: +" + data.reward + " so'm!";
        }}
      </script>
    </body>
    </html>
    """
    return web.Response(text=html, content_type="text/html")


async def api_spin(request: web.Request):
    user_id = int(request.query.get("user_id", "0"))
    user = get_user(user_id)
    if user["spins"] <= 0:
        return web.json_response({"error": "Aylanishlar tugadi!"})
    reward = random.choice([500, 1000, 1500, 2000, 5000])
    user["spins"] -= 1
    user["balance"] += reward
    return web.json_response({
        "reward": reward,
        "balance": user["balance"],
        "spins": user["spins"],
    })


async def on_startup(app: web.Application):
    if BASE_URL and BOT_TOKEN:
        webhook_url = f"{BASE_URL.rstrip('/')}/webhook"
        await bot.set_webhook(webhook_url)


def create_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/webapp", webapp_page)
    app.router.add_post("/api/spin", api_spin)
    app.router.add_get("/", lambda req: web.Response(text="Bot is running!"))

    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path="/webhook")
    setup_application(app, dp, bot=bot)
    app.on_startup.append(on_startup)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0", port=PORT)
