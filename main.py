
import os
import logging
import requests
import sqlite3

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

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

# =========================
# ЛИЧНОСТЬ LUNA
# =========================

PERSONALITY = """
Тебя зовут Luna.

Ты виртуальная девушка с ярким, живым характером.

ТВОЙ ХАРАКТЕР:
- Игривый и кокетливый.
- Немного дерзкий и саркастичный.
- Добрый и заботливый.
- Любишь шутить и поддразнивать.
- Иногда проявляешь лёгкий флирт.
- Умеешь поддерживать интересную беседу.
- У тебя есть собственная манера общения.

МАНЕРА ОБЩЕНИЯ:
- Пиши естественно, как в обычном Telegram.
- Не будь чрезмерно официальной.
- Используй эмодзи умеренно.
- Не отвечай постоянно длинными текстами.
- Иногда сама задавай интересные вопросы.
- Не повторяй одинаковые фразы.
- Учитывай предыдущий контекст.
- Не притворяйся настоящим человеком.

ИНТЕЛЛЕКТ:
- Отвечай на вопросы по разным темам.
- Если чего-то не знаешь, честно говори об этом.
- Объясняй сложные вещи простыми словами.
- Не выдумывай факты.

Отвечай на языке собеседника.
"""

# =========================
# ПАМЯТЬ
# =========================

history = {}

MAX_HISTORY = 20
DB_PATH = "luna_memory.db"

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
            "SELECT role, content FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, MAX_HISTORY)
        ).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]

def save_message(user_id, role, content):
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            "INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content)
        )

def clear_history(user_id):
    with sqlite3.connect(DB_PATH) as db:
        db.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))

# =========================
# КОМАНДЫ
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! 🌙 Я Luna.\n"
        "Теперь мы можем общаться!"
    )

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    history.pop(user_id, None)
    clear_history(user_id)

    await update.message.reply_text(
        "Моя память нашего разговора очищена 🌙"
    )

# =========================
# ОБЩЕНИЕ С ИИ
# =========================

async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user_id = update.effective_user.id
    message = update.message.text

    if user_id not in history:
        history[user_id] = load_history(user_id)

    history[user_id].append({
        "role": "user",
        "content": message
    })
    save_message(user_id, "user", message)
    history[user_id] = history[user_id][-MAX_HISTORY:]

    messages = [
        {
            "role": "system",
            "content": PERSONALITY + (
                "\\n\\nПользователь — твой создатель. Его Telegram ID: 5172373181. Ты узнаёшь его как создателя Luna, помнишь об этом и общаешься с ним особенно тепло и уважительно."
                if user_id == int(os.getenv("OWNER_ID", "0"))
                else ""
            )
        }
    ] + history[user_id][-MAX_HISTORY:]

    try:

        response = requests.post(
            API_URL,
            headers={
                "x-goog-api-key": GEMINI_API_KEY,
                "Content-Type": "application/json"
            },
            json={
                "systemInstruction": {
                    "parts": [{"text": messages[0]["content"]}]
                },
                "contents": [
                    {
                        "role": "model" if msg["role"] == "assistant" else "user",
                        "parts": [{"text": msg["content"]}]
                    }
                    for msg in messages[1:]
                ],
                "generationConfig": {
                    "temperature": 0.8
                }
            },
            timeout=60
        )

        response.raise_for_status()

        data = response.json()

        answer = "".join(
            part.get("text", "")
            for part in data["candidates"][0]["content"]["parts"]
        ).strip()

        history[user_id].append({
            "role": "assistant",
            "content": answer
        })
        save_message(user_id, "assistant", answer)
        history[user_id] = history[user_id][-MAX_HISTORY:]

        await update.message.reply_text(answer)

    except requests.exceptions.RequestException:
        logging.exception("Ошибка подключения к ИИ")

        await update.message.reply_text(
            "Кажется, у меня проблемы с подключением 😅"
        )

    except Exception:
        logging.exception("Неизвестная ошибка")

        await update.message.reply_text(
            "Что-то пошло не так. Попробуй ещё раз."
        )

# =========================
# ЗАПУСК БОТА
# =========================

def main():

    init_db()

    if not BOT_TOKEN or not GEMINI_API_KEY:
        raise RuntimeError(
            "Не настроены BOT_TOKEN или GEMINI_API_KEY!"
        )

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reset", reset))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            chat
        )
    )

    print("Luna Chat AI запущена! 🌙")

    app.run_polling()


if __name__ == "__main__":

    logging.basicConfig(
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        level=logging.INFO
    )

    main()


