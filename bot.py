import os
import json
import asyncio
import logging
import aiohttp
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, CallbackQueryHandler
)

TELEGRAM_TOKEN = "8804593139:AAEnNghuj5-rZlDbUGh4LXreDLsNEr-0K6Q"
GEMINI_API_KEY = "AQ.Ab8RN6IoXI-HaPyQHOf52q7LYTBJukDd6pKpja9ynJjHgOEEDg"
YOUR_CHAT_ID = "7849785831"

logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)
conversation_memory = {}

async def ask_gemini(user_id, message):
    if user_id not in conversation_memory:
        conversation_memory[user_id] = []
    conversation_memory[user_id].append({"role": "user", "parts": [{"text": message}]})
    if len(conversation_memory[user_id]) > 20:
        conversation_memory[user_id] = conversation_memory[user_id][-20:]
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"system_instruction": {"parts": [{"text": "أنت مساعد ذكي على تلغرام تتحدث بالعربية"}]}, "contents": conversation_memory[user_id]}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                data = await resp.json()
                reply = data["candidates"][0]["content"]["parts"][0]["text"]
                conversation_memory[user_id].append({"role": "model", "parts": [{"text": reply}]})
                return reply
    except Exception as e:
        return "عذراً حدث خطأ، حاول مرة أخرى"

async def search_web(query):
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"role": "user", "parts": [{"text": f"أعطني معلومات شاملة عن: {query} باللغة العربية"}]}]}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                data = await resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
    except:
        return "حدث خطأ أثناء البحث"

def load_tasks():
    try:
        with open("tasks.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"reminders": [], "daily_tasks": []}

def save_tasks(data):
    with open("tasks.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

async def start(update, context):
    keyboard = [[InlineKeyboardButton("🔍 بحث", callback_data="menu_search"), InlineKeyboardButton("⏰ تذكير", callback_data="menu_remind")], [InlineKeyboardButton("📰 أخبار", callback_data="menu_news"), InlineKeyboardButton("📋 مهامي", callback_data="menu_tasks")]]
    await update.message.reply_text("👋 مرحباً! أنا مساعدك الذكي\n🧠 مدعوم بـ Gemini AI\n⏰ يعمل 24/7\n\nأرسل أي رسالة للتحدث معي!", reply_markup=InlineKeyboardMarkup(keyboard))

async def search_command(update, context):
    query = " ".join(context.args)
    if not query:
        await update.message.reply_text("اكتب: /search موضوع البحث")
        return
    msg = await update.message.reply_text(f"🔍 جاري البحث عن: {query}...")
    result = await search_web(query)
    await msg.edit_text(f"🔍 {query}\n\n{result}")

async def news_command(update, context):
    msg = await update.message.reply_text("📰 جاري تجميع الأخبار...")
    result = await search_web("أهم أخبار اليوم")
    await msg.edit_text(f"📰 أخبار اليوم\n\n{result}")

async def remind_command(update, context):
    if len(context.args) < 2:
        await update.message.reply_text("مثال: /remind 08:00 اشرب الماء")
        return
    time_str = context.args[0]
    message = " ".join(context.args[1:])
    try:
        hour, minute = map(int, time_str.split(":"))
        tasks = load_tasks()
        tasks["reminders"].append({"time": time_str, "message": message, "chat_id": update.effective_chat.id, "active": True})
        save_tasks(tasks)
        await update.message.reply_text(f"✅ تم إضافة التذكير\n⏰ {time_str}\n📝 {message}")
    except:
        await update.message.reply_text("تنسيق خاطئ. استخدم: HH:MM")

async def add_task(update, context):
    task = " ".join(context.args)
    if not task:
        await update.message.reply_text("اكتب: /addtask اسم المهمة")
        return
    tasks = load_tasks()
    tasks["daily_tasks"].append({"task": task, "done": False})
    save_tasks(tasks)
    await update.message.reply_text(f"✅ تمت إضافة المهمة: {task}")

async def list_tasks(update, context):
    tasks = load_tasks()
    pending = [t for t in tasks.get("daily_tasks", []) if not t["done"]]
    if not pending:
        await update.message.reply_text("لا توجد مهام. أضف: /addtask مهمة")
        return
    text = "📋 مهامك:\n\n"
    for i, t in enumerate(pending, 1):
        text += f"{i}. {t['task']}\n"
    await update.message.reply_text(text)

async def clear_command(update, context):
    conversation_memory[str(update.effective_user.id)] = []
    await update.message.reply_text("🧹 تم مسح ذاكرة المحادثة!")

async def handle_message(update, context):
    user_id = str(update.effective_user.id)
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    reply = await ask_gemini(user_id, update.message.text)
    await update.message.reply_text(reply)

async def handle_callback(update, context):
    query = update.callback_query
    await query.answer()
    if query.data == "menu_search":
        await query.message.reply_text("اكتب: /search موضوع البحث")
    elif query.data == "menu_remind":
        await query.message.reply_text("اكتب: /remind 08:00 رسالة التذكير")
    elif query.data == "menu_news":
        msg = await query.message.reply_text("📰 جاري تجميع الأخبار...")
        result = await search_web("أهم أخبار اليوم")
        await msg.edit_text(f"📰 أخبار اليوم\n\n{result}")
    elif query.data == "menu_tasks":
        tasks = load_tasks()
        pending = [t for t in tasks.get("daily_tasks", []) if not t["done"]]
        if not pending:
            await query.message.reply_text("لا توجد مهام")
        else:
            text = "📋 مهامك:\n\n"
            for i, t in enumerate(pending, 1):
                text += f"{i}. {t['task']}\n"
            await query.message.reply_text(text)

async def send_morning_briefing(app):
    try:
        news = await search_web("أهم أخبار اليوم")
        await app.bot.send_message(chat_id=YOUR_CHAT_ID, text=f"🌅 صباح الخير!\n📅 {datetime.now().strftime('%d/%m/%Y')}\n\n📰 أخبار اليوم:\n{news[:600]}")
    except Exception as e:
        logger.error(f"Error: {e}")

async def check_reminders(app):
    try:
        now = datetime.now().strftime("%H:%M")
        tasks = load_tasks()
        for r in tasks.get("reminders", []):
            if r.get("active") and r.get("time") == now:
                await app.bot.send_message(chat_id=r.get("chat_id", YOUR_CHAT_ID), text=f"⏰ تذكير!\n📌 {r['message']}")
    except Exception as e:
        logger.error(f"Error: {e}")

def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("search", search_command))
    app.add_handler(CommandHandler("news", news_command))
    app.add_handler(CommandHandler("remind", remind_command))
    app.add_handler(CommandHandler("addtask", add_task))
    app.add_handler(CommandHandler("tasks", list_tasks))
    app.add_handler(CommandHandler("clear", clear_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    scheduler = AsyncIOScheduler(timezone="Asia/Riyadh")
    scheduler.add_job(lambda: asyncio.create_task(send_morning_briefing(app)), "cron", hour=8, minute=0)
    scheduler.add_job(lambda: asyncio.create_task(check_reminders(app)), "interval", minutes=1)
    scheduler.start()
    logger.info("البوت يعمل!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
