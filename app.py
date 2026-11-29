import asyncio
import os
import random
import aiohttp

DEFAULT_BOT_TOKEN = "9044555079:AAHxRJFx3HwYN2TGCpykWudmKbR8KjlgPBQ"
BOT_TOKEN = (os.getenv("BOT_TOKEN") or DEFAULT_BOT_TOKEN).strip()
WEBAPP_URL = (os.getenv("WEBAPP_URL") or "https://example.com").strip()
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

users = {}


def get_user(user_id: int):
    if user_id not in users:
        users[user_id] = {
            "balance": 100,
            "referrals": 0,
            "invited_by": None,
        }
    return users[user_id]


async def tg_request(session: aiohttp.ClientSession, method: str, payload: dict):
    async with session.post(f"{API_URL}/{method}", json=payload) as resp:
        return await resp.json()


async def send_message(session: aiohttp.ClientSession, chat_id: int, text: str, reply_markup: dict = None):
    data = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        data["reply_markup"] = reply_markup
    return await tg_request(session, "sendMessage", data)


async def handle_update(session: aiohttp.ClientSession, update: dict, bot_username: str):
    message = update.get("message")
    if not message:
        return

    chat_id = message["chat"]["id"]
    user_id = message["from"]["id"]
    first_name = message["from"].get("first_name", "O‘yinchi")
    text = (message.get("text") or "").strip()

    user = get_user(user_id)

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        if len(parts) > 1 and parts[1].startswith("ref_"):
            try:
                inviter_id = int(parts[1].replace("ref_", ""))
                if inviter_id != user_id and user["invited_by"] is None:
                    inviter = get_user(inviter_id)
                    user["invited_by"] = inviter_id
                    inviter["referrals"] += 1
                    inviter["balance"] += 50
            except ValueError:
                pass

        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
        keyboard = {
            "keyboard": [
                [{"text": "🎡 Ruletka o‘ynash"}],
                [{"text": "💰 Balans"}, {"text": "👥 Referal"}],
                [{"text": "🌐 Mini App", "web_app": {"url": WEBAPP_URL}}],
            ],
            "resize_keyboard": True,
        }
        await send_message(
            session,
            chat_id,
            f"Xush kelibsiz, <b>{first_name}</b>! Bu <b>OSON PUL TOP</b> boti.\n\n"
            f"Boshlang‘ich balans: <b>{user['balance']}</b> tanga\n"
            f"Referal havolangiz:\n<code>{ref_link}</code>",
            reply_markup=keyboard,
        )

    elif text == "💰 Balans":
        await send_message(
            session,
            chat_id,
            f"💰 Balansingiz: <b>{user['balance']}</b> tanga\n"
            f"👥 Taklif qilgan do‘stlaringiz: <b>{user['referrals']}</b> ta",
        )

    elif text == "👥 Referal":
        ref_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
        await send_message(
            session,
            chat_id,
            f"👥 Taklif qilinganlar: <b>{user['referrals']}</b> ta (+50 tanga har bir do‘st uchun)\n"
            f"Havolangiz:\n<code>{ref_link}</code>",
        )

    elif text == "🎡 Ruletka o‘ynash":
        bet = 20
        if user["balance"] < bet:
            await send_message(
                session,
                chat_id,
                "❌ Ruletka o‘ynash uchun kamida <b>20</b> tanga kerak.",
            )
            return

        user["balance"] -= bet
        outcome = random.choice([0, 0, 10, 20, 40, 100])
        user["balance"] += outcome

        if outcome > 0:
            msg = f"🎉 Tabriklaymiz! Ruletkada <b>+{outcome}</b> tanga yutdingiz!\n💰 Joriy balans: <b>{user['balance']}</b>"
        else:
            msg = f"😅 Bu safar tushmadi (-{bet} tanga).\n💰 Joriy balans: <b>{user['balance']}</b>"

        await send_message(session, chat_id, msg)


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN topilmadi!")

    offset = None
    async with aiohttp.ClientSession() as session:
        me = await tg_request(session, "getMe", {})
        bot_username = me.get("result", {}).get("username") or "XARKUNI_PUL_BOT"
        print(f"OSON PUL TOP ishga tushdi: @{bot_username}")

        while True:
            params = {"timeout": 30}
            if offset is not None:
                params["offset"] = offset

            try:
                async with session.get(f"{API_URL}/getUpdates", params=params) as resp:
                    data = await resp.json()
                for upd in data.get("result", []):
                    offset = upd["update_id"] + 1
                    await handle_update(session, upd, bot_username)
            except Exception as e:
                print("Polling xatosi:", e)
                await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
