import logging
import os

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import Application, ContextTypes, MessageHandler, filters

logging.basicConfig(
    format="%(asctime)s %(name)s %(levelname)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("tgbot1")

REPLY_TEXT = "Отказано"


def get_token() -> str:
    # Bothost кладёт токен в BOT_TOKEN (также API_TOKEN и TELEGRAM_BOT_TOKEN)
    for name in ("BOT_TOKEN", "TELEGRAM_BOT_TOKEN", "API_TOKEN"):
        value = os.environ.get(name, "").strip().strip('"').strip("'")
        if value:
            return value
    raise SystemExit("Не найден токен: задай переменную окружения BOT_TOKEN")


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat
    if message is None or chat is None:
        return

    # Личка: отвечаем на каждое сообщение (текст, фото, стикеры и т.д.)
    if chat.type == ChatType.PRIVATE:
        await message.reply_text(REPLY_TEXT)
        return

    # Группы и каналы: только команды и упоминание юзернейма бота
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
        logger.info("Отказ в чате %s", chat.id)
        await message.reply_text(REPLY_TEXT)


def main() -> None:
    app = Application.builder().token(get_token()).build()
    app.add_handler(MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, handle))
    logger.info("Бот запускается (polling)")
    # run_polling сам снимает вебхук перед стартом
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
