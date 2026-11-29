import asyncio
import json
import os
import random
from aiohttp import web
import aiohttp

DEFAULT_BOT_TOKEN = "9044555079:AAHxRJFx3HwYN2TGCpykWudmKbR8KjlgPBQ"
BOT_TOKEN = (os.getenv("BOT_TOKEN") or DEFAULT_BOT_TOKEN).strip()
PORT = int(os.getenv("PORT", "10000"))
WEBAPP_URL = (os.getenv("WEBAPP_URL") or "https://ruletka-bot.onrender.com").strip()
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


MINI_APP_HTML = """<!DOCTYPE html>
<html lang="uz">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OSON PUL TOP</title>
  <script src="https://telegram.org/js/telegram-web-app.js"></script>
  <style>
    * { box-sizing: border-box; font-family: Arial, sans-serif; }
    body {
      margin: 0;
      padding: 16px;
      background: #0f172a;
      color: #f8fafc;
    }
    .card {
      background: #1e293b;
      border-radius: 16px;
      padding: 16px;
      margin-bottom: 14px;
      box-shadow: 0 6px 20px rgba(0,0,0,0.25);
    }
    h1 { margin: 0 0 6px; font-size: 20px; text-align: center; }
    .sub { text-align: center; color: #94a3b8; font-size: 13px; margin-bottom: 14px; }
    .stats { display: flex; justify-content: space-between; gap: 10px; }
    .stat-box {
      flex: 1;
      background: #0f172a;
      padding: 12px;
      border-radius: 12px;
      text-align: center;
    }
    .stat-label { font-size: 12px; color: #94a3b8; }
    .stat-val { font-size: 18px; font-weight: bold; margin-top: 4px; color: #38bdf8; }
    .wheel-wrap {
      display: flex;
      flex-direction: column;
      align-items: center;
      margin: 10px 0 14px;
    }
    .pointer {
      width: 0; height: 0;
      border-left: 11px solid transparent;
      border-right: 11px solid transparent;
      border-top: 20px solid #facc15;
      margin-bottom: -6px;
      z-index: 2;
    }
    .wheel {
      width: 210px;
      height: 210px;
      border-radius: 50%;
      border: 5px solid #38bdf8;
      background: conic-gradient(
        #ef4444 0deg 60deg,
        #22c55e 60deg 120deg,
        #3b82f6 120deg 180deg,
        #a855f7 180deg 240deg,
        #f97316 240deg 300deg,
        #14b8a6 300deg 360deg
      );
      transition: transform 3s cubic-bezier(0.17, 0.67, 0.12, 0.99);
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .wheel-center {
      width: 54px;
      height: 54px;
      border-radius: 50%;
      background: #0f172a;
      border: 3px solid #f8fafc;
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: bold;
      font-size: 12px;
    }
    button {
      width: 100%;
      padding: 13px;
      border: none;
      border-radius: 12px;
      font-size: 15px;
      font-weight: bold;
      cursor: pointer;
      background: #22c55e;
      color: #052e16;
    }
    button:disabled { opacity: 0.6; cursor: not-allowed; }
    .msg {
      margin-top: 10px;
      text-align: center;
      font-size: 14px;
      min-height: 20px;
    }
    .ref-box {
      background: #0f172a;
      padding: 10px;
      border-radius: 10px;
      word-break: break-all;
      font-size: 13px;
      color: #cbd5e1;
      margin-top: 8px;
    }
    .copy-btn {
      margin-top: 10px;
      background: #38bdf8;
      color: #082f49;
    }
  </style>
</head>
<body>
  <h1>OSON PUL TOP</h1>
  <div class="sub">Ruletka, balans va referal markazi</div>

  <div class="card">
    <div class="stats">
      <div class="stat-box">
        <div class="stat-label">Balansingiz</div>
        <div class="stat-val" id="balance">100 pul</div>
      </div>
      <div class="stat-box">
        <div class="stat-label">Referallar</div>
        <div class="stat-val" id="referrals">0 ta</div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="wheel-wrap">
      <div class="pointer"></div>
      <div class="wheel" id="wheel">
        <div class="wheel-center">RULETKA</div>
      </div>
    </div>
    <button id="spinBtn" onclick="spinWheel()">🎡 Ruletkani aylantirish (20 pul)</button>
    <div class="msg" id="msg"></div>
  </div>

  <div class="card">
    <div><b>👥 Referal havolangiz</b> (+50 pul har bir do‘st uchun)</div>
    <div class="ref-box" id="refLink">Yuklanmoqda...</div>
    <button class="copy-btn" onclick="copyRef()">📋 Havolani nusxalash</button>
  </div>

  <script>
    const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
    if (tg) tg.expand();

    const tgUser = tg && tg.initDataUnsafe ? tg.initDataUnsafe.user : null;
    const userId = tgUser && tgUser.id ? tgUser.id : 100001;
    let currentAngle = 0;

    function getRefUrl() {
      return `https://t.me/XARKUNI_PUL_BOT?start=ref_${userId}`;
    }

    async function loadState() {
      document.getElementById("refLink").innerText = getRefUrl();
      try {
        const res = await fetch(`/api/state?user_id=${userId}`);
        const data = await res.json();
        document.getElementById("balance").innerText = `${data.balance} pul`;
        document.getElementById("referrals").innerText = `${data.referrals} ta`;
      } catch (e) {}
    }

    async function spinWheel() {
      const btn = document.getElementById("spinBtn");
      const msg = document.getElementById("msg");
      btn.disabled = true;
      msg.innerText = "Ruletka aylanyapti...";

      try {
        const res = await fetch("/api/spin", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_id: userId })
        });
        const data = await res.json();

        if (!data.ok) {
          msg.innerText = data.error || "Xatolik yuz berdi";
          btn.disabled = false;
          return;
        }

        const extraDeg = 360 * 4 + Math.floor(Math.random() * 360);
        currentAngle += extraDeg;
        document.getElementById("wheel").style.transform = `rotate(${currentAngle}deg)`;

        setTimeout(() => {
          document.getElementById("balance").innerText = `${data.balance} pul`;
          if (data.reward > 0) {
            msg.innerText = `🎉 Tabriklaymiz! +${data.reward} pul yutdingiz!`;
          } else {
            msg.innerText = `😅 Bu safar tushmadi (-20 pul).`;
          }
          btn.disabled = false;
        }, 3000);
      } catch (e) {
        msg.innerText = "Ulanishda xato";
        btn.disabled = false;
      }
    }

    function copyRef() {
      const link = getRefUrl();
      navigator.clipboard?.writeText(link);
      document.getElementById("msg").innerText = "✅ Referal havola nusxalandi!";
    }

    loadState();
  </script>
</body>
</html>
"""


async def web_index(request: web.Request):
    return web.Response(text=MINI_APP_HTML, content_type="text/html")


async def api_state(request: web.Request):
    try:
        user_id = int(request.query.get("user_id", "100001"))
    except ValueError:
        user_id = 100001
    user = get_user(user_id)
    return web.json_response({
        "balance": user["balance"],
        "referrals": user["referrals"],
    })


async def api_spin(request: web.Request):
    try:
        body = await request.json()
        user_id = int(body.get("user_id", 100001))
    except Exception:
        user_id = 100001

    user = get_user(user_id)
    bet = 20
    if user["balance"] < bet:
        return web.json_response({
            "ok": False,
            "error": "❌ Ruletka o‘ynash uchun kamida 20 pul kerak.",
        })

    user["balance"] -= bet
    reward = random.choice([0, 0, 10, 20, 40, 100])
    user["balance"] += reward

    return web.json_response({
        "ok": True,
        "reward": reward,
        "balance": user["balance"],
    })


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
                [{"text": "🚀 Mini App", "web_app": {"url": WEBAPP_URL}}],
            ],
            "resize_keyboard": True,
        }
        await send_message(
            session,
            chat_id,
            f"Xush kelibsiz, <b>{first_name}</b>! Bu <b>OSON PUL TOP</b> boti.\n\n"
            f"Boshlang‘ich balans: <b>{user['balance']} pul</b>\n"
            f"Barcha o‘yinlar, balans va referal <b>Mini App</b> ichida!\n"
            f"Referal havolangiz:\n<code>{ref_link}</code>",
            reply_markup=keyboard,
        )


async def poll_loop(bot_username: str):
    offset = None
    async with aiohttp.ClientSession() as session:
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


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN topilmadi!")

    async with aiohttp.ClientSession() as session:
        me = await tg_request(session, "getMe", {})
        bot_username = me.get("result", {}).get("username") or "XARKUNI_PUL_BOT"

    app = web.Application()
    app.router.add_get("/", web_index)
    app.router.add_get("/api/state", api_state)
    app.router.add_post("/api/spin", api_spin)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

    print(f"OSON PUL TOP ishga tushdi: @{bot_username} (port {PORT})")
    await poll_loop(bot_username)


if __name__ == "__main__":
    asyncio.run(main())
