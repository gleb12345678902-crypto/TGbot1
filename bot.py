import asyncio
import logging
import os
import time

from telegram import Update
from telegram.constants import ChatType
from telegram.error import Conflict, InvalidToken
from telegram.ext import Application, ContextTypes, MessageHandler, filters

logging.basicConfig(
    format="%(asctime)s %(name)s %(levelname)s: %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("tgbot1")

REPLY_TEXT = "Отказано"
HEALTH_CHECK_INTERVAL = 60  # секунд между проверками связи с Telegram
HEALTH_CHECK_MAX_FAILS = 5  # столько неудач подряд -> перезапуск polling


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


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    if isinstance(error, Conflict):
        logger.error(
            "CONFLICT: этот токен запущен ещё где-то (другой хостинг, "
            "компьютер или второй бот на Bothost). Останови лишние копии."
        )
        return
    logger.error("Ошибка при обработке обновления", exc_info=error)


def build_app(token: str) -> Application:
    app = (
        Application.builder()
        .token(token)
        .connect_timeout(15)
        .read_timeout(15)
        .write_timeout(15)
        .pool_timeout(15)
        .get_updates_connect_timeout(15)
        .get_updates_read_timeout(30)
        .get_updates_pool_timeout(15)
        .build()
    )
    app.add_handler(MessageHandler(filters.ALL & ~filters.StatusUpdate.ALL, handle))
    app.add_error_handler(on_error)
    return app


async def run_once(token: str) -> None:
    """Один цикл работы: запуск polling и слежение за связью.
    Возвращается (для перезапуска), если связь пропала или polling остановился."""
    app = build_app(token)
    async with app:
        me = await app.bot.get_me()
        logger.info("Бот @%s запущен (polling)", me.username)
        await app.start()
        await app.updater.start_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
        )
        fails = 0
        try:
            while app.updater.running:
                await asyncio.sleep(HEALTH_CHECK_INTERVAL)
                try:
                    await app.bot.get_me()
                    fails = 0
                except InvalidToken:
                    raise
                except Exception as exc:
                    fails += 1
                    logger.warning(
                        "Проверка связи не прошла (%s/%s): %s",
                        fails,
                        HEALTH_CHECK_MAX_FAILS,
                        exc,
                    )
                    if fails >= HEALTH_CHECK_MAX_FAILS:
                        logger.error("Связи нет, перезапускаю polling")
                        break
        finally:
            if app.updater.running:
                await app.updater.stop()
            await app.stop()


def main() -> None:
    token = get_token()
    delay = 5
    while True:
        started = time.monotonic()
        try:
            asyncio.run(run_once(token))
            logger.warning("Polling остановился, перезапуск")
        except InvalidToken:
            raise SystemExit("Неверный токен (Unauthorized). Проверь BOT_TOKEN.")
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            logger.exception("Бот упал, перезапуск через %s с", delay)

        # Если проработал долго — сбрасываем задержку, иначе увеличиваем (до 60 с)
        if time.monotonic() - started > 300:
            delay = 5
        else:
            delay = min(delay * 2, 60)
        time.sleep(delay)


if __name__ == "__main__":
    main()
