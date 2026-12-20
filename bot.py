import logging
import os

from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

logging.basicConfig(
    format="%(asctime)s %(name)s %(levelname)s: %(message)s",
    level=logging.INFO,
)

REPLY_TEXT = "Отказано"


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if message is None:
        return

    text = message.text or message.caption or ""
    if not text:
        return

    username = (context.bot.username or "").lower()
    first_word = text.split()[0].lower()
    triggered = False

    # Команда: /cmd или /cmd@this_bot. Команды, адресованные другим ботам, игнорируем.
    if first_word.startswith("/"):
        if "@" in first_word:
            target = first_word.split("@", 1)[1]
            triggered = target == username
        else:
            triggered = True

    # Упоминание юзернейма бота в любом месте сообщения
    if not triggered and f"@{username}" in text.lower():
        triggered = True

    if triggered:
        await message.reply_text(REPLY_TEXT)


def main() -> None:
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit("Задай переменную окружения BOT_TOKEN")

    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(filters.TEXT | filters.CAPTION, handle))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
