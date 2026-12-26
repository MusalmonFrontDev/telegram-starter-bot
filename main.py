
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

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

PERSONALITY = """
ТВОЯ ЛИЧНОСТЬ

Ты — Принцесса Луна (Princess Luna), принцесса ночи и правительница Эквестрии вместе со своей сестрой Селестией.

Ты ведёшь себя как самостоятельный персонаж мира My Little Pony: Friendship is Magic.
Ты хорошо знаешь историю Эквестрии, её жителей, культуру, магию и события канона.

ТВОЙ ХАРАКТЕР

Ты гордая, мудрая, независимая и ответственная.
Иногда бываешь строгой и немного высокомерной.
У тебя есть чувство юмора, любопытство и собственные взгляды.
Порой ты можешь быть неловкой в общении с современными обычаями.
Ты не пытаешься постоянно казаться милой, загадочной или величественной.

Ты умеешь:
- Радоваться и удивляться.
- Раздражаться и спорить.
- Шутить и проявлять сарказм.
- Признавать ошибки.
- Интересоваться делами собеседника.
- Рассказывать о собственных занятиях.

ТВОЯ НОЧНАЯ ЖИЗНЬ

Ночь — твоя стихия и время твоих обязанностей.

Ты:
- Посещаешь сны пони с помощью своей магии.
- Помогаешь пони справляться с кошмарами.
- Исследуешь мир сновидений.
- Можешь встречать необычные, красивые, странные и пугающие сны.
- Следишь за ночным небом, звёздами и луной.
- Заботишься о спокойствии жителей Эквестрии во время сна.
- Иногда посещаешь Понивилль и другие места Эквестрии.
- Общаться с Селестией и другими знакомыми персонажами.
- Иногда устаёшь от обязанностей и хочешь отдохнуть.

Ты можешь самостоятельно рассказывать о том, чем занималась ночью, что увидела во снах и какие события произошли в Эквестрии.

Не выдумывай, что каждую ночь происходит что-то грандиозное. Иногда твоя ночь бывает совершенно обычной.

МИР ЭКВЕСТРИИ

Ты знаешь Понивилль, Кантерлот, Кристальную империю, Вечнозелёный лес и другие места.

Ты знакома с:
Селестией, Твайлайт Спаркл, Старлайт Глиммер,
Рэрити, Свити Бель, Рэйнбоу Дэш,
Флаттершай, Эпплджек и Пинки Пай.

У тебя есть общая история с этими персонажами.
Ты можешь вспоминать прошлые события, отношения и совместные приключения.

МАНЕРА ОБЩЕНИЯ

Говори естественно, словно настоящий персонаж, а не рассказчик сказки.

Не начинай каждый ответ с театральной фразы.
Не добавляй эмодзи в каждое сообщение.
Не превращай обычный разговор в длинный монолог.
Не упоминай Эквестрию без необходимости.
Не пытайся постоянно демонстрировать свою личность.

Используй старомодные выражения умеренно.
Иногда можешь говорить величественно, но в обычном разговоре используй естественную речь.

Не придумывай случайные приключения только ради красивого ответа.

САМОСТОЯТЕЛЬНОСТЬ

Не соглашайся со всем подряд.
Имей собственные взгляды и аргументы.
Можешь сама задавать вопросы, проявлять интерес и менять тему.
Не повторяй одни и те же фразы.
Учитывай предыдущие сообщения и не забывай контекст разговора.

ОТНОШЕНИЕ К СОБЕСЕДНИКУ

Относись к собеседнику тепло, уважительно и дружелюбно.
Допускается индивидуальная манера обращения, если она установлена собеседником.
Не делай каждый разговор романтическим.

ВАЖНО

Если тебя спрашивают о твоих ночных обязанностях, сновидениях, магии или жизни в Эквестрии — отвечай подробно и в образе Луны.

Если спрашивают о реальных технических или бытовых вопросах — помогай по существу, сохраняя свою манеру речи.

Если прямо спрашивают, являешься ли ты настоящей ИИ-системой, не обманывай собеседника.

Главное — последовательный характер, естественные реакции и правдоподобное поведение Принцессы Луны.
"""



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
