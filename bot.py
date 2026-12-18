# Task Income Bot - Boss er jonno
# Chalate: pip install python-telegram-bot ; BOT_TOKEN=tomar_token python bot.py
import os, sqlite3, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ.get("BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN", "EKHANE_TOKEN_DAO")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))  # tomar Telegram numeric ID
TASK_PRICE = 5.0      # proti task e koto taka
MIN_WITHDRAW = 50.0   # sorbonimno withdraw

db = sqlite3.connect("bot.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, balance REAL DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY, user INTEGER, text TEXT, status TEXT DEFAULT 'pending')")
db.commit()

def bal(uid):
    r = db.execute("SELECT balance FROM users WHERE id=?", (uid,)).fetchone()
    return r[0] if r else 0.0

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    uid = u.effective_user.id
    db.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (uid,)); db.commit()
    kb = [[InlineKeyboardButton("📋 Task", callback_data="task")],
          [InlineKeyboardButton("💰 Balance", callback_data="bal")],
          [InlineKeyboardButton("🏧 Withdraw", callback_data="wd")]]
    await u.message.reply_text("স্বাগতম Boss-এর Task Bot-এ! 🎉", reply_markup=InlineKeyboardMarkup(kb))

async def myid(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text(f"তোমার Telegram ID: {u.effective_user.id}")

async def buttons(u: Update, c: ContextTypes.DEFAULT_TYPE):
    q = u.callback_query; await q.answer(); uid = q.from_user.id
    if q.data == "task":
        await q.message.reply_text(f"Task: নির্দেশনা অনুযায়ী কাজ করে প্রমাণ (লেখা/লিংক) পাঠাও।\nপ্রতি অনুমোদিত task = {TASK_PRICE} টাকা")
        c.user_data["waiting"] = True
    elif q.data == "bal":
        await q.message.reply_text(f"তোমার balance: {bal(uid):.2f} টাকা")
    elif q.data == "wd":
        if bal(uid) >= MIN_WITHDRAW:
            await q.message.reply_text("Withdraw request পাঠানো হয়েছে, admin দেখবেন।")
            if ADMIN_ID: await c.bot.send_message(ADMIN_ID, f"Withdraw: user {uid}, {bal(uid):.2f} টাকা")
        else:
            await q.message.reply_text(f"Withdraw করতে কমপক্ষে {MIN_WITHDRAW} টাকা লাগবে। এখন আছে {bal(uid):.2f} টাকা")

async def proof(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not c.user_data.get("waiting"): return
    c.user_data["waiting"] = False; uid = u.effective_user.id
    cur = db.execute("INSERT INTO submissions(user,text) VALUES(?,?)", (uid, u.message.text)); db.commit()
    await u.message.reply_text("✅ জমা হয়েছে! Admin approve করলে balance যোগ হবে।")
    if ADMIN_ID:
        kb = [[InlineKeyboardButton("✅ Approve", callback_data=f"ok_{cur.lastrowid}_{uid}"),
               InlineKeyboardButton("❌ Reject", callback_data=f"no_{cur.lastrowid}_{uid}")]]
        await c.bot.send_message(ADMIN_ID, f"নতুন submission #{cur.lastrowid}\nUser: {uid}\n{u.message.text}", reply_markup=InlineKeyboardMarkup(kb))

async def admin_btn(u: Update, c: ContextTypes.DEFAULT_TYPE):
    q = u.callback_query
    if q.from_user.id != ADMIN_ID: return
    await q.answer()
    act, sid, uid = q.data.split("_"); sid, uid = int(sid), int(uid)
    row = db.execute("SELECT status FROM submissions WHERE id=?", (sid,)).fetchone()
    if not row or row[0] != "pending":
        await q.message.reply_text("এই submission আগেই দেখা হয়ে গেছে।")
        return
    if act == "ok":
        db.execute("UPDATE submissions SET status='approved' WHERE id=?", (sid,))
        db.execute("INSERT OR IGNORE INTO users(id) VALUES(?)", (uid,))
        db.execute("UPDATE users SET balance=balance+? WHERE id=?", (TASK_PRICE, uid)); db.commit()
        await q.message.reply_text(f"✅ Approved, {TASK_PRICE} টাকা যোগ হলো user {uid}-কে")
        await c.bot.send_message(uid, f"🎉 তোমার task approve হয়েছে! {TASK_PRICE} টাকা যোগ হলো।")
    else:
        db.execute("UPDATE submissions SET status='rejected' WHERE id=?", (sid,)); db.commit()
        await q.message.reply_text("❌ Rejected")
        await c.bot.send_message(uid, "দুঃখিত, তোমার task reject হয়েছে।")

class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot cholche")
    def log_message(self, *args):
        pass

def run_health_server():
    # Render free Web Service needs an open $PORT, otherwise deploy fails.
    port = int(os.environ.get("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), Health).serve_forever()

def main():
    threading.Thread(target=run_health_server, daemon=True).start()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CallbackQueryHandler(admin_btn, pattern=r"^(ok|no)_"))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, proof))
    print("Bot cholche...")
    app.run_polling()

if __name__ == "__main__":
    main()
