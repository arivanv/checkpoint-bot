import os
import logging
from datetime import datetime

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)

# ─── Конфигурация ────────────────────────────────────────────────────────────
BOT_TOKEN        = os.getenv("BOT_TOKEN", "")
MANAGER_CHAT_ID  = int(os.getenv("MANAGER_CHAT_ID", "0"))
MANAGER2_CHAT_ID = int(os.getenv("MANAGER2_CHAT_ID", "0"))
SECURITY_CHAT_ID = int(os.getenv("SECURITY_CHAT_ID", "0"))
EXTRA_CHAT_ID    = int(os.getenv("EXTRA_CHAT_ID", "0"))

# ─── Логирование ─────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ─── Состояния диалога ───────────────────────────────────────────────────────
APARTMENT, PLATE, ENTRY_DATETIME, PURPOSE = range(4)


# ─── Вспомогательные функции ─────────────────────────────────────────────────

def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("📋 Подать заявку на пропуск")]],
        resize_keyboard=True,
    )


def format_request_security(data: dict) -> str:
    submitted_at = datetime.now().strftime("%d.%m %H:%M")
    return (
        "🚗 *Заявка на въезд*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🏠 Апартамент: *{data['apartment']}*\n"
        f"🔢 Номер авто: `{data['plate']}`\n"
        f"📅 Дата въезда: {data['entry_datetime']}\n"
        f"📌 Цель въезда: {data['purpose']}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🕐 Заявка подана: {submitted_at}"
    )


def format_request_manager(data: dict, user) -> str:
    submitted_at = datetime.now().strftime("%d.%m %H:%M")
    name = user.full_name
    username = f" @{user.username}" if user.username else "нет"
    return (
        "🚗 *Заявка на въезд*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🏠 Апартамент: *{data['apartment']}*\n"
        f"🔢 Номер авто: `{data['plate']}`\n"
        f"📅 Дата въезда: {data['entry_datetime']}\n"
        f"📌 Цель въезда: {data['purpose']}\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Отправитель: {name} ({username})\n"
        f"🕐 Заявка подана: {submitted_at}"
    )


# ─── Хендлеры ────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Добро пожаловать! 👋\n\n"
        "Здесь вы можете оставить заявку на въезд транспортного средства на территорию.",
        reply_markup=main_menu_keyboard(),
    )


async def begin_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "🏠 Шаг 1/4\n\nВведите *номер апартамента*:",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove(),
    )
    return APARTMENT


async def get_apartment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    apartment = update.message.text.strip()
    if not apartment:
        await update.message.reply_text("Пожалуйста, введите номер апартамента.")
        return APARTMENT

    context.user_data["apartment"] = apartment
    await update.message.reply_text(
        "🔢 Шаг 2/4\n\nВведите *номер автомобиля*:",
        parse_mode="Markdown",
    )
    return PLATE


async def get_plate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    plate = update.message.text.strip().upper()
    if not plate:
        await update.message.reply_text("Пожалуйста, введите номер автомобиля.")
        return PLATE

    context.user_data["plate"] = plate
    await update.message.reply_text(
        "📅 Шаг 3/4\n\nВведите *дату въезда*:\n"
        "Формат: `ДД.ММ` — например, `29.06`",
        parse_mode="Markdown",
    )
    return ENTRY_DATETIME


async def get_datetime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.strip()
    try:
        datetime.strptime(raw, "%d.%m")
    except ValueError:
        await update.message.reply_text(
            "❌ Неверный формат. Введите дату так:\n"
            "`ДД.ММ` — например, `29.06`",
            parse_mode="Markdown",
        )
        return ENTRY_DATETIME

    context.user_data["entry_datetime"] = raw
    await update.message.reply_text(
        "📌 Шаг 4/4\n\nУкажите *цель въезда*:\n"
        "Например: доставка, строительные работы, гости и т.д.",
        parse_mode="Markdown",
    )
    return PURPOSE


async def get_purpose(update: Update, context: ContextTypes.DEFAULT_TYPE):
    purpose = update.message.text.strip()
    if not purpose:
        await update.message.reply_text("Пожалуйста, укажите цель въезда.")
        return PURPOSE

    context.user_data["purpose"] = purpose

    data = context.user_data
    user = update.effective_user
    msg_security = format_request_security(data)
    msg_manager = format_request_manager(data, user)

    # Подтверждение жильцу
    await update.message.reply_text(
        "✅ Ваша заявка принята!\n\n" + msg_security,
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )

    # Управляющим — с именем и тегом отправителя
    for chat_id in (MANAGER_CHAT_ID, MANAGER2_CHAT_ID):
        if chat_id:
            print(f"[ОТПРАВКА] Управляющий {chat_id}...")
            try:
                await context.bot.send_message(chat_id=chat_id, text=msg_manager, parse_mode="Markdown")
                print(f"[OK] Отправлено управляющему {chat_id}")
            except Exception as e:
                print(f"[ОШИБКА] Управляющий {chat_id}: {e}")
                logger.error("Ошибка отправки управляющему %s: %s", chat_id, e)

    # Охране и доп. чату — без личных данных
    for chat_id in (SECURITY_CHAT_ID, EXTRA_CHAT_ID):
        if chat_id:
            print(f"[ОТПРАВКА] Охрана/доп {chat_id}...")
            try:
                await context.bot.send_message(chat_id=chat_id, text=msg_security, parse_mode="Markdown")
                print(f"[OK] Отправлено в {chat_id}")
            except Exception as e:
                print(f"[ОШИБКА] chat_id {chat_id}: {e}")
                logger.error("Ошибка отправки в chat_id=%s: %s", chat_id, e)

    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "❌ Заявка отменена.",
        reply_markup=main_menu_keyboard(),
    )
    return ConversationHandler.END


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    await update.message.reply_text(
        f"👤 Ваш User ID: `{user.id}`\n"
        f"💬 Chat ID этого чата: `{chat.id}`\n\n"
        "Скопируйте нужное значение и передайте администратору бота.",
        parse_mode="Markdown",
    )


async def fallback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Нажмите кнопку «📋 Подать заявку на пропуск» чтобы начать.",
        reply_markup=main_menu_keyboard(),
    )


# ─── Запуск ──────────────────────────────────────────────────────────────────

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не задан в переменных окружения!")
    if not MANAGER_CHAT_ID or not SECURITY_CHAT_ID:
        logger.warning("MANAGER_CHAT_ID или SECURITY_CHAT_ID не заданы — заявки будут только в лог. Используйте /myid чтобы узнать ID.")

    app = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("request", begin_request),
            MessageHandler(
                filters.Regex(r"^📋 Подать заявку на пропуск$"), begin_request
            ),
        ],
        states={
            APARTMENT:      [MessageHandler(filters.TEXT & ~filters.COMMAND, get_apartment)],
            PLATE:          [MessageHandler(filters.TEXT & ~filters.COMMAND, get_plate)],
            ENTRY_DATETIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_datetime)],
            PURPOSE:        [MessageHandler(filters.TEXT & ~filters.COMMAND, get_purpose)],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
            CommandHandler("start", cancel),
        ],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(conv_handler)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, fallback))

    logger.info("Бот запущен. Ожидаю сообщений...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
