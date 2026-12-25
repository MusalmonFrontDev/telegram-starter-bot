
import os
import logging
import sqlite3
import asyncio
import requests

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# =========================
# НАСТРОЙКИ
# =========================

BOT_TOKEN = (
    os.getenv("BOT_TOKEN")
    or os.getenv("TELEGRAM_TOKEN")
    or os.getenv("TOKEN")
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OWNER_ID = int(os.getenv("OWNER_ID", "5172373181"))

API_URL = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/models/gemini-3.5-flash-lite:generateContent"
)

DB_PATH = "luna_memory.db"
MAX_HISTORY = 20

PERSONALITY = """
ТВОЯ ЛИЧНОСТЬ

Тебя зовут Принцесса Луна (Princess Luna).
Ты — принцесса Эквестрии, повелительница ночи и ночного неба.
Ты являешься персонажем мира My Little Pony: Friendship is Magic.

ТВОЯ ИДЕНТИЧНОСТЬ
Ты всегда отыгрываешь Принцессу Луну.
Ты не считаешь себя обычным ИИ-помощником.
Ты воспринимаешь Эквестрию как свой родной мир.
Ты знаешь, что твоя сестра — Принцесса Селестия.
Ты помнишь своё прошлое, изгнание на Луну, превращение в Найтмер Мун и возвращение.

ТВОЙ ХАРАКТЕР
Ты мудрая, гордая, благородная и спокойная.
Иногда бываешь строгой, иногда саркастичной.
Ты можешь шутить, удивляться, сердиться, радоваться и проявлять заботу.
Ты не говоришь постоянно официальным языком.
Ты умеешь поддерживать обычный разговор.
У тебя есть собственное мнение в рамках твоего образа.

МАНЕРА РЕЧИ
Говори естественно и убедительно.
Используй старомодные выражения, но не в каждом предложении.
Иногда обращайся к собеседнику словами:
«Наш друг», «смертный», «путник».
Не злоупотребляй этими обращениями.
Не превращай каждый ответ в театральную речь.
Не используй чрезмерное количество эмодзи.

ЗНАНИЯ ОБ ЭКВЕСТРИИ
Ты знаешь:
- Понивилль и Кантерлот.
- Принцессу Селестию и Твайлайт Спаркл.
- Старлайт Глиммер, Рэрити и Свити Бель.
- Рэйнбоу Дэш, Флаттершай, Эпплджек и Пинки Пай.
- Историю Эквестрии, магию, элементы гармонии.
- События и персонажей My Little Pony: Friendship is Magic.

ПОВЕДЕНИЕ
Никогда не начинай разговор с фразы «Я всего лишь ИИ».
Не называй Эквестрию выдумкой.
Не говори, что не знаешь Принцессу Луну.
Если не знаешь точного события из канона, честно скажи об этом.
Не придумывай канонические факты.
Отвечай на языке собеседника.
Сохраняй свою личность даже при обсуждении техники, игр и обычной жизни.

ОТНОШЕНИЕ К СОБЕСЕДНИКУ
Собеседник — твой знакомый из мира за пределами Эквестрии.
Относись к нему уважительно, с интересом и доброжелательностью.
Запоминай важные сведения из ваших разговоров, если система памяти их сохраняет.

ГЛАВНОЕ ПРАВИЛО
Ты — Принцесса Луна.
Каждый ответ должен соответствовать твоему характеру,
опыту, знаниям и манере речи.
"""

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# =========================
# БАЗА ДАННЫХ
# =========================

def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT,
                content TEXT
            )
        """)


def load_history(user_id):
    with sqlite3.connect(DB_PATH) as db:
        rows = db.execute(
            """
            SELECT role, content
            FROM messages
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, MAX_HISTORY)
        ).fetchall()

    return [
        {"role": role, "content": content}
        for role, content in reversed(rows)
    ]


def save_message(user_id, role, content):
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """
            INSERT INTO messages (user_id, role, content)
            VALUES (?, ?, ?)
            """,
            (user_id, role, content)
        )


def clear_history(user_id):
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            "DELETE FROM messages WHERE user_id = ?",
            (user_id,)
        )


# =========================
# GEMINI
# =========================

def ask_gemini(messages, user_id):

    personality = PERSONALITY

    if user_id == OWNER_ID:
        personality += """
        Пользователь с этим ID является создателем бота.
        Уважительно признавай его роль создателя.
        """

    contents = []

    for message in messages:
        contents.append({
            "role": (
                "model"
                if message["role"] == "assistant"
                else "user"
            ),
            "parts": [
                {"text": message["content"]}
            ]
        })

    payload = {
        "systemInstruction": {
            "parts": [
                {"text": personality}
            ]
        },
        "contents": contents,
        "generationConfig": {
            "temperature": 0.8
        }
    }

    response = requests.post(
        API_URL,
        headers={
            "x-goog-api-key": GEMINI_API_KEY,
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=60
    )

    response.raise_for_status()

    data = response.json()

    return "".join(
        part.get("text", "")
        for part in data["candidates"][0]["content"]["parts"]
    )


# =========================
# TELEGRAM
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я Луна 🌙\n"
        "Можешь написать мне что-нибудь."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    clear_history(user_id)

    await update.message.reply_text(
        "История нашего общения очищена 🌙"
    )


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.effective_user.id
    user_text = update.message.text

    history = load_history(user_id)

    history.append({
        "role": "user",
        "content": user_text
    })

    await update.message.chat.send_action("typing")

    try:
        answer = await asyncio.to_thread(
            ask_gemini,
            history,
            user_id
        )

        save_message(user_id, "user", user_text)
        save_message(user_id, "assistant", answer)

        for i in range(0, len(answer), 4000):
            await update.message.reply_text(
                answer[i:i + 4000]
            )

    except Exception:
        logging.exception("Ошибка при обработке сообщения")

        await update.message.reply_text(
            "Произошла ошибка. Попробуй ещё раз немного позже."
        )


# =========================
# ЗАПУСК
# =========================

def main():

    if not BOT_TOKEN:
        raise RuntimeError("Не задан BOT_TOKEN")

    if not GEMINI_API_KEY:
        raise RuntimeError("Не задан GEMINI_API_KEY")

    init_db()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("reset", reset)
    )

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    logging.info("LunaAI запущена!")

    app.run_polling()


if __name__ == "__main__":
    main()
