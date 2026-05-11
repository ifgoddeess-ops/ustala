import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    PreCheckoutQueryHandler,
    filters
)

from supabase import create_client

# ─────────────────────────────
# 🔐 CONFIG
# ─────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
PAYMENT_TOKEN = os.getenv("PAYMENT_PROVIDER_TOKEN")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN missing")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ─────────────────────────────
# 💾 DATABASE
# ─────────────────────────────
def ensure_user(user_id):
    existing = supabase.table("users").select("*").eq("user_id", user_id).execute().data
    if not existing:
        supabase.table("users").insert({
            "user_id": user_id,
            "is_pro": False
        }).execute()

def add_note(user_id, text):
    supabase.table("notes").insert({
        "user_id": user_id,
        "text": text,
        "is_fav": False
    }).execute()

def get_notes(user_id):
    return supabase.table("notes") \
        .select("*") \
        .eq("user_id", user_id) \
        .execute().data

def is_pro(user_id):
    res = supabase.table("users").select("is_pro").eq("user_id", user_id).limit(1).execute()
    if res.data:
        return res.data[0]["is_pro"]
    return False

def set_pro(user_id):
    supabase.table("users").update({"is_pro": True}).eq("user_id", user_id).execute()

# ─────────────────────────────
# 🎨 PINTEREST STYLE UI
# ─────────────────────────────
def header(title):
    return f"🌸 {title}\n\n────────────────\n\n"

def card(text):
    return f"🫧 {text}\n\n"

# ─────────────────────────────
# 🌸 START
# ─────────────────────────────
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.message.from_user.id)
    ensure_user(user_id)

    await update.message.reply_text(
        "🌸 journal app\n"
        "soft space for your thoughts\n"
        "like pinterest for your mind 🫧\n\n"
        "use /menu"
    )

# ─────────────────────────────
# 🏠 MENU (APP UI)
# ─────────────────────────────
async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = [
        [InlineKeyboardButton("➕ new note", callback_data="new")],
        [InlineKeyboardButton("📂 my notes", callback_data="notes")],
        [InlineKeyboardButton("⭐ favorites", callback_data="fav")],
        [InlineKeyboardButton("✨ pro space", callback_data="pro")]
    ]

    await update.message.reply_text(
        "🌸 dashboard\n\nsoft minimal space 🫧",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ─────────────────────────────
# 📝 SAVE NOTE
# ─────────────────────────────
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.message.from_user.id)
    text = update.message.text

    ensure_user(user_id)
    add_note(user_id, text)

    await update.message.reply_text("saved 🫧")

# ─────────────────────────────
# 📂 NOTES (PINTEREST FEED)
# ─────────────────────────────
async def notes(update: Update, context: ContextTypes.DEFAULT_TYPE):

    q = update.callback_query
    await q.answer()

    data = get_notes(str(q.from_user.id))

    if not data:
        await q.edit_message_text("nothing here yet 🫧")
        return

    text = header("my notes")

    for n in data[-12:]:
        text += card(n["text"])

    await q.edit_message_text(text)

# ─────────────────────────────
# ⭐ FAVORITES
# ─────────────────────────────
async def fav(update: Update, context: ContextTypes.DEFAULT_TYPE):

    q = update.callback_query
    await q.answer()

    data = get_notes(str(q.from_user.id))
    favs = [n for n in data if n.get("is_fav")]

    text = header("favorites")

    if not favs:
        text += "empty yet 🫧"
    else:
        for n in favs:
            text += card(n["text"])

    await q.edit_message_text(text)

# ─────────────────────────────
# 🔥 PRO SCREEN
# ─────────────────────────────
async def pro(update: Update, context: ContextTypes.DEFAULT_TYPE):

    q = update.callback_query
    await q.answer()

    user_id = str(q.from_user.id)

    if is_pro(user_id):
        await q.edit_message_text("✨ you are pro already")
        return

    keyboard = [
        [InlineKeyboardButton("💳 unlock pro", callback_data="buy")]
    ]

    await q.edit_message_text(
        "✨ pro space\n\n"
        "unlock:\n"
        "• unlimited notes\n"
        "• premium experience\n"
        "• future ai features\n\n"
        "2.99$ / month",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ─────────────────────────────
# 💳 BUY PRO
# ─────────────────────────────
async def buy(update: Update, context: ContextTypes.DEFAULT_TYPE):

    q = update.callback_query
    await q.answer()

    prices = [LabeledPrice("pro", 299)]

    await context.bot.send_invoice(
        chat_id=q.from_user.id,
        title="journal pro",
        description="unlock full experience",
        payload="pro",
        provider_token=PAYMENT_TOKEN,
        currency="USD",
        prices=prices,
        start_parameter="pro"
    )

# ─────────────────────────────
# 💰 PAYMENT SUCCESS
# ─────────────────────────────
async def success(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = str(update.message.from_user.id)

    set_pro(user_id)

    await update.message.reply_text("✨ welcome to pro space")

# ─────────────────────────────
# 🔘 ROUTER
# ─────────────────────────────
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):

    q = update.callback_query

    if q.data == "notes":
        await notes(update, context)

    elif q.data == "fav":
        await fav(update, context)

    elif q.data == "pro":
        await pro(update, context)

    elif q.data == "buy":
        await buy(update, context)

    elif q.data == "new":
        await q.answer()
        await q.edit_message_text("write your thought 🫧")

# ─────────────────────────────
# 🚀 START APP
# ─────────────────────────────
def main():

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))

    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    app.add_handler(PreCheckoutQueryHandler(lambda u, c: u.pre_checkout_query.answer(ok=True)))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, success))

    print("🌸 journal startup live")

    app.run_polling()

if __name__ == "__main__":
    main()
