import asyncio
from datetime import datetime, timezone
import json
import os
import random
from aiohttp import web
import aiohttp

DEFAULT_BOT_TOKEN = "9044555079:AAHxRJFx3HwYN2TGCpykWudmKbR8KjlgPBQ"
BOT_TOKEN = (os.getenv("BOT_TOKEN") or DEFAULT_BOT_TOKEN).strip()
PORT = int(os.getenv("PORT", "10000"))
WEBAPP_URL = (os.getenv("WEBAPP_URL") or "https://ruletka-bot.onrender.com").strip()
REQUIRED_CHANNEL = (os.getenv("REQUIRED_CHANNEL") or "@XARKUNI_PUL_KANAL").strip()
MIN_WITHDRAW = 500_000
MIN_REFERRALS_WITHDRAW = 10

API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"
DATA_FILE = "users_data.json"

PRIZE_POOL = [
    10_000,
    20_000,
    30_000,
    50_000,
    100_000,
    150_000,
    200_000,
    300_000,
    500_000,
    1_000_000,
    0,
]


def today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def load_users() -> dict:
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                raw = json.load(f)
                return {int(k): v for k, v in raw.items()}
        except Exception:
            pass
    return {}


def save_users():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in users.items()}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Saqlashda xato:", e)


users = load_users()


def sync_daily_spin(user: dict):
    today = today_str()
    if user.get("last_daily_date") != today:
        user["last_daily_date"] = today
        if not user.get("daily_claimed_today", False):
            user["spins_left"] = user.get("spins_left", 0) + 1
            user["daily_claimed_today"] = True


def get_user(user_id: int, first_name: str = "Foydalanuvchi", username: str = "") -> dict:
    changed = False
    if user_id not in users:
        users[user_id] = {
            "name": first_name,
            "username": username,
            "balance": 0,
            "referrals": 0,
            "spins_left": 1,
            "last_daily_date": today_str(),
            "daily_claimed_today": True,
            "invited_by": None,
            "ref_list": [],
            "claimed_10": False,
            "claimed_20": False,
            "withdrawals": [],
        }
        changed = True
    else:
        u = users[user_id]
        if first_name and u.get("name") != first_name:
            u["name"] = first_name
            changed = True
        if username and u.get("username") != username:
            u["username"] = username
            changed = True
        u.setdefault("balance", 0)
        u.setdefault("referrals", 0)
        u.setdefault("spins_left", 0)
        u.setdefault("invited_by", None)
        u.setdefault("ref_list", [])
        u.setdefault("claimed_10", False)
        u.setdefault("claimed_20", False)
        u.setdefault("withdrawals", [])
        prev_spins = u["spins_left"]
        sync_daily_spin(u)
        if u["spins_left"] != prev_spins:
            changed = True

    if changed:
        save_users()
    return users[user_id]


async def tg_request(session: aiohttp.ClientSession, method: str, payload: dict):
    async with session.post(f"{API_URL}/{method}", json=payload) as resp:
        return await resp.json()


async def is_user_in_channel(user_id: int) -> bool:
    ch = REQUIRED_CHANNEL.strip()
    if not ch:
        return True
    chat_id = ch if ch.startswith("@") or ch.startswith("-") else f"@{ch}"
    try:
        async with aiohttp.ClientSession() as session:
            data = await tg_request(session, "getChatMember", {"chat_id": chat_id, "user_id": user_id})
            if not data.get("ok"):
                return False
            status = data.get("result", {}).get("status", "")
            return status in ("creator", "administrator", "member", "restricted")
    except Exception:
        return False


def public_user_payload(user: dict) -> dict:
    return {
        "name": user.get("name", "Foydalanuvchi"),
        "balance": user.get("balance", 0),
        "referrals": user.get("referrals", 0),
        "spins_left": user.get("spins_left", 0),
        "daily_spin_available": 1 if user.get("spins_left", 0) > 0 else 0,
        "ref_list": user.get("ref_list", []),
        "min_withdraw": MIN_WITHDRAW,
        "min_referrals": MIN_REFERRALS_WITHDRAW,
        "required_channel": REQUIRED_CHANNEL,
        "withdrawals": user.get("withdrawals", []),
    }


MINI_APP_HTML = """<!DOCTYPE html>
<html lang="uz">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>OSON PUL TOP</title>
  <script src="https://telegram.org/js/telegram-web-app.js"></script>
  <style>
    * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; }
    body {
      margin: 0;
      padding: 14px 14px 94px;
      background: radial-gradient(circle at top, #2c1352 0%, #140929 55%, #0b0517 100%);
      color: #ffffff;
      min-height: 100vh;
    }
    .topbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand-icon {
      width: 36px; height: 36px; border-radius: 50%;
      background: linear-gradient(135deg, #facc15, #ea580c);
      display: flex; align-items: center; justify-content: center;
      font-weight: 800; color: #1e1b4b;
    }
    .brand-title { font-weight: 800; font-size: 17px; }
    .brand-title span { color: #facc15; }
    .brand-sub { font-size: 11px; color: #c4b5fd; }

    .card {
      background: rgba(38, 19, 69, 0.88);
      border: 1px solid rgba(167, 139, 250, 0.25);
      border-radius: 20px; padding: 16px; margin-bottom: 14px;
    }
    .profile-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
    .user-info { display: flex; align-items: center; gap: 10px; }
    .avatar {
      width: 46px; height: 46px; border-radius: 50%;
      background: linear-gradient(135deg, #f59e0b, #ec4899);
      display: flex; align-items: center; justify-content: center;
      font-weight: 800; font-size: 18px; color: #fff;
    }
    .welcome { font-size: 12px; color: #c4b5fd; }
    .uname { font-size: 17px; font-weight: 800; }

    .withdraw-pill {
      background: rgba(250, 204, 21, 0.14);
      border: 1px solid rgba(250, 204, 21, 0.45);
      color: #facc15; padding: 9px 13px; border-radius: 14px;
      font-weight: 700; font-size: 13px; cursor: pointer;
    }
    .bal-label { font-size: 13px; color: #c4b5fd; margin-bottom: 4px; }
    .bal-amount { font-size: 32px; font-weight: 900; color: #facc15; }
    .bal-amount span { font-size: 18px; color: #e9d5ff; font-weight: 700; }

    .mini-stats {
      display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px;
      margin-top: 14px; padding-top: 12px;
      border-top: 1px solid rgba(255,255,255,0.08); text-align: center;
    }
    .m-num { font-size: 18px; font-weight: 800; color: #fff; }
    .m-lbl { font-size: 11px; color: #c4b5fd; margin-top: 2px; }

    .sec-title { font-size: 22px; font-weight: 900; margin: 4px 0 4px; }
    .sec-sub { font-size: 13px; color: #c4b5fd; margin-bottom: 12px; }

    .slot-box {
      background: #120724;
      border: 2px solid rgba(250, 204, 21, 0.35);
      border-radius: 18px; padding: 12px 8px;
    }
    .arrow-top { text-align: center; color: #ef4444; font-size: 14px; line-height: 1; margin-bottom: 4px; }
    .arrow-bot { text-align: center; color: #ef4444; font-size: 14px; line-height: 1; margin-top: 4px; }
    .slots { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .slot {
      background: linear-gradient(180deg, #271347, #160a29);
      border: 1.5px solid rgba(167, 139, 250, 0.3);
      border-radius: 14px; padding: 12px 6px; text-align: center;
      transition: transform 0.15s ease, border-color 0.15s ease;
    }
    .slot.active {
      border-color: #facc15;
      box-shadow: 0 0 16px rgba(250, 204, 21, 0.45);
      transform: scale(1.03);
    }
    .slot-prize { font-size: 15px; font-weight: 900; color: #facc15; }
    .slot-unit { font-size: 11px; color: #e9d5ff; margin-top: 2px; }

    .prizes-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; margin-top: 10px; }
    .p-badge {
      background: #120724; border: 1px solid rgba(250, 204, 21, 0.22);
      border-radius: 10px; padding: 6px 4px; text-align: center;
      font-size: 10px; font-weight: 700; color: #fde68a;
    }

    .spin-info { text-align: center; font-size: 14px; color: #e9d5ff; margin: 12px 0 10px; }
    .spin-info b { color: #facc15; }

    .btn-gold {
      width: 100%; padding: 14px; border: none; border-radius: 15px;
      background: linear-gradient(90deg, #f59e0b, #facc15);
      color: #1a102b; font-size: 16px; font-weight: 900; cursor: pointer;
    }
    .btn-gold:disabled { opacity: 0.55; cursor: not-allowed; }

    .btn-dark {
      width: 100%; padding: 13px;
      border: 1px solid rgba(167, 139, 250, 0.35);
      border-radius: 14px; background: rgba(20, 9, 41, 0.9);
      color: #fff; font-size: 14px; font-weight: 700; cursor: pointer; margin-top: 8px;
      display: block; text-align: center; text-decoration: none;
    }

    .winners-title { font-size: 15px; font-weight: 800; margin-bottom: 10px; }
    .winners-row { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; }
    .w-chip {
      background: #140826; border: 1px solid rgba(250, 204, 21, 0.25);
      border-radius: 12px; padding: 8px 12px; white-space: nowrap; font-size: 12px;
    }
    .w-chip b { color: #facc15; display: block; margin-top: 2px; }

    .list-item {
      display: flex; align-items: center; justify-content: space-between;
      padding: 12px 0; border-bottom: 1px solid rgba(255,255,255,0.08); cursor: pointer;
    }
    .list-item:last-child { border-bottom: none; }
    .li-title { font-weight: 700; font-size: 15px; }
    .li-sub { font-size: 12px; color: #c4b5fd; margin-top: 2px; }

    .progress-bar {
      width: 100%; height: 8px; background: #130824;
      border-radius: 99px; overflow: hidden; margin: 10px 0 6px;
    }
    .progress-fill { height: 100%; background: linear-gradient(90deg, #eab308, #facc15); width: 0%; }
    .ref-big { font-size: 36px; font-weight: 900; color: #facc15; }
    .ref-link {
      background: #120724; padding: 10px; border-radius: 12px;
      font-size: 12px; word-break: break-all; color: #ddd6fe; margin: 10px 0;
    }
    .req-box {
      background: #120724; border: 1px solid rgba(250, 204, 21, 0.25);
      border-radius: 14px; padding: 12px; margin-bottom: 12px; font-size: 13px;
    }
    .req-row { margin: 6px 0; color: #e9d5ff; }
    input {
      width: 100%; padding: 12px; border-radius: 12px;
      border: 1px solid rgba(167, 139, 250, 0.35);
      background: #120724; color: #fff; font-size: 14px; margin-bottom: 10px;
    }
    .toast { text-align: center; font-size: 13px; color: #fde047; margin-top: 8px; min-height: 18px; }
    .page { display: none; }
    .page.active { display: block; }

    .bottom-nav {
      position: fixed; left: 0; right: 0; bottom: 0;
      background: #170a2e; border-top: 1px solid rgba(167, 139, 250, 0.25);
      display: grid; grid-template-columns: repeat(5, 1fr); align-items: center;
      padding: 6px 4px 10px; z-index: 20;
    }
    .nav-btn {
      background: none; border: none; color: #c4b5fd;
      display: flex; flex-direction: column; align-items: center; gap: 3px;
      font-size: 11px; font-weight: 600; cursor: pointer; padding: 4px 2px;
    }
    .nav-btn.active { color: #facc15; }
    .nav-center {
      width: 50px; height: 50px; border-radius: 50%;
      background: linear-gradient(135deg, #f59e0b, #facc15);
      color: #1a102b; display: flex; align-items: center; justify-content: center;
      font-size: 20px; font-weight: 900; margin-top: -18px;
      box-shadow: 0 4px 16px rgba(250, 204, 21, 0.45);
    }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="brand">
      <div class="brand-icon">OP</div>
      <div>
        <div class="brand-title">OSON <span>PUL TOP</span></div>
        <div class="brand-sub">Har kuni 1 ta bepul aylanish</div>
      </div>
    </div>
  </div>

  <div id="page-home" class="page active">
    <div class="card">
      <div class="profile-row">
        <div class="user-info">
          <div class="avatar" id="avatarLetter">F</div>
          <div>
            <div class="welcome">Xush kelibsiz</div>
            <div class="uname" id="userName">Foydalanuvchi</div>
          </div>
        </div>
        <button class="withdraw-pill" onclick="switchPage('withdraw')">💳 Yechib olish</button>
      </div>

      <div class="bal-label">Balansingiz</div>
      <div class="bal-amount" id="balanceText">0 <span>pul</span></div>

      <div class="mini-stats">
        <div>
          <div class="m-num" id="dailyToday">1</div>
          <div class="m-lbl">Kunlik bepul</div>
        </div>
        <div>
          <div class="m-num" id="refCount">0</div>
          <div class="m-lbl">Do‘stlar (0/10)</div>
        </div>
        <div>
          <div class="m-num" id="spinsLeftNum">1</div>
          <div class="m-lbl">Aylantirish</div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="sec-title">Omad ruletkasi</div>
      <div class="sec-sub">10 mingdan 1 mlngacha sovrinlar! Har kuni 1 ta bepul + har do‘st uchun +1 aylanish.</div>

      <div class="slot-box">
        <div class="arrow-top">▼</div>
        <div class="slots">
          <div class="slot" id="slot-0">
            <div class="slot-prize" id="slot-0-val">10 000</div>
            <div class="slot-unit">pul</div>
          </div>
          <div class="slot active" id="slot-1">
            <div class="slot-prize" id="slot-1-val">100 000</div>
            <div class="slot-unit">pul</div>
          </div>
          <div class="slot" id="slot-2">
            <div class="slot-prize" id="slot-2-val">1 000 000</div>
            <div class="slot-unit">pul</div>
          </div>
        </div>
        <div class="arrow-bot">▲</div>
      </div>

      <div class="prizes-grid">
        <div class="p-badge">10 ming</div>
        <div class="p-badge">20 ming</div>
        <div class="p-badge">30 ming</div>
        <div class="p-badge">50 ming</div>
        <div class="p-badge">100 ming</div>
        <div class="p-badge">150 ming</div>
        <div class="p-badge">200 ming</div>
        <div class="p-badge">300 ming</div>
        <div class="p-badge">500 ming</div>
        <div class="p-badge">1 mln</div>
      </div>

      <div class="spin-info">Qolgan bepul aylanish: <b id="spinsLeftLabel">1 ta</b></div>
      <button class="btn-gold" id="spinBtn" onclick="spinSlot()">🎡 Bepul aylantirish</button>
      <div class="toast" id="spinToast"></div>
    </div>

    <div class="card">
      <div class="winners-title">🔥 So‘nggi yutuqlar</div>
      <div class="winners-row">
        <div class="w-chip">Jas*** yutdi<b>1 000 000 pul</b></div>
        <div class="w-chip">Isl*** yutdi<b>500 000 pul</b></div>
        <div class="w-chip">Sad*** yutdi<b>300 000 pul</b></div>
        <div class="w-chip">Mad*** yutdi<b>150 000 pul</b></div>
      </div>
    </div>

    <div class="card">
      <div class="list-item" onclick="switchPage('tasks')">
        <div>
          <div class="li-title">📋 Vazifalar</div>
          <div class="li-sub">Do‘st taklif qiling va bonus pul oling</div>
        </div>
        <div>›</div>
      </div>
      <div class="list-item" onclick="switchPage('friends')">
        <div>
          <div class="li-title">👥 Do‘stlar</div>
          <div class="li-sub">Har do‘st uchun +1 bepul aylanish</div>
        </div>
        <div>›</div>
      </div>
    </div>
  </div>

  <div id="page-tasks" class="page">
    <div class="card">
      <div class="sec-title">Vazifalar</div>
      <div class="sec-sub">Do‘st taklif qilib qo‘shimcha aylanish va bonus oling.</div>

      <div class="list-item" style="cursor:default;">
        <div style="width:100%;">
          <div class="li-title">10 ta do‘st taklif qilish (yechish sharti)</div>
          <div class="progress-bar"><div class="progress-fill" id="prog10"></div></div>
          <div class="li-sub" id="prog10Text">Taklif qilingan do‘stlar: 0 / 10</div>
          <button class="btn-dark" id="btnClaim10" onclick="claimTask(10)">+50 000 pul bonusni olish</button>
        </div>
      </div>

      <div class="list-item" style="cursor:default;">
        <div style="width:100%;">
          <div class="li-title">20 ta do‘st taklif qilish</div>
          <div class="progress-bar"><div class="progress-fill" id="prog20"></div></div>
          <div class="li-sub" id="prog20Text">Taklif qilingan do‘stlar: 0 / 20</div>
          <button class="btn-dark" id="btnClaim20" onclick="claimTask(20)">+150 000 pul bonusni olish</button>
        </div>
      </div>
      <div class="toast" id="taskToast"></div>
    </div>
  </div>

  <div id="page-friends" class="page">
    <div class="card">
      <div class="sec-title">Do‘stlar</div>
      <div class="sec-sub">Har bir taklif qilingan do‘st uchun <b>+1 bepul aylanish</b> beriladi!</div>

      <div class="ref-big" id="friendsBigCount">0</div>
      <div class="li-sub" id="withdrawRefProgress">Pul yechish uchun: 0 / 10 do‘st</div>

      <div class="ref-link" id="refLinkBox">https://t.me/XARKUNI_PUL_BOT?start=ref_100001</div>
      <button class="btn-gold" onclick="shareRef()">📤 Do‘stlarga ulashish</button>
      <button class="btn-dark" onclick="copyRef()">📋 Havolani nusxalash</button>
      <div class="toast" id="refToast"></div>
    </div>

    <div class="card">
      <div class="winners-title">Taklif qilganlaringiz</div>
      <div id="refListContainer" class="li-sub">Hali do‘st taklif qilinmagan.</div>
    </div>
  </div>

  <div id="page-withdraw" class="page">
    <div class="card">
      <div class="sec-title">Pulni yechish</div>
      <div class="sec-sub">Joriy balans: <b id="withdrawBal">0 pul</b></div>

      <div class="req-box">
        <div class="req-row" id="reqMinSum">• Eng kam yechish summasi: <b>500 000 pul</b></div>
        <div class="req-row" id="reqRefs">• Kerakli do‘stlar: <b>0 / 10 ta</b></div>
        <div class="req-row" id="reqChannel">• Majburiy kanal: <b id="channelNameText">...</b></div>
      </div>

      <a class="btn-dark" id="channelJoinBtn" href="https://t.me/XARKUNI_PUL_KANAL" target="_blank">📢 Majburiy kanalga qo‘shilish</a>

      <input type="text" id="cardInput" placeholder="Karta yoki hamyon raqamini kiriting" />
      <input type="number" id="amountInput" placeholder="Summa (kamida 500 000 pul)" />
      <button class="btn-gold" onclick="requestWithdraw()">💳 Yechib olish so‘rovi</button>
      <div class="toast" id="withdrawToast"></div>
    </div>
  </div>

  <div class="bottom-nav">
    <button class="nav-btn active" id="nav-home" onclick="switchPage('home')">
      <span>🏠</span>
      <span>Bosh sahifa</span>
    </button>
    <button class="nav-btn" id="nav-tasks" onclick="switchPage('tasks')">
      <span>📋</span>
      <span>Vazifalar</span>
    </button>
    <button class="nav-btn" id="nav-spin" onclick="switchPage('home')">
      <span class="nav-center">🎡</span>
      <span>Ruletka</span>
    </button>
    <button class="nav-btn" id="nav-friends" onclick="switchPage('friends')">
      <span>👥</span>
      <span>Do‘stlar</span>
    </button>
    <button class="nav-btn" id="nav-withdraw" onclick="switchPage('withdraw')">
      <span>💳</span>
      <span>Yechish</span>
    </button>
  </div>

  <script>
    const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
    if (tg) tg.expand();

    const tgUser = tg && tg.initDataUnsafe ? tg.initDataUnsafe.user : null;
    const userId = tgUser && tgUser.id ? tgUser.id : 100001;
    const firstName = tgUser && t """
