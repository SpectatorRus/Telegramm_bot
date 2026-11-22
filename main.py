import os
import random
from html import escape

from dotenv import load_dotenv
from telegram import (
    Update,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)
from telegram.error import BadRequest
from data import get_top, get_by_id

import logging


BTN_TOP10 = "Топ 10 мест"
BTN_RANDOM = "Случайное место из топа"
BTN_HELP = "Помощь"


# ---------- Клавиатуры ----------

def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(BTN_TOP10), KeyboardButton(BTN_RANDOM)],
            [KeyboardButton(BTN_HELP)],
        ],
        resize_keyboard=True,
        one_time_keyboard=False,
        input_field_placeholder="Выберите действие...",
    )


def info_keyboard() -> InlineKeyboardMarkup:
    places = get_top(10)
    buttons = [
        [InlineKeyboardButton(f"{i}. {p['name']}", callback_data=f"place:{p['id']}")]
        for i, p in enumerate(places, 1)
    ]
    return InlineKeyboardMarkup(buttons)



def render_top_text() -> str:
    places = get_top(10)
    lines = [
        f"{i}. <b>{escape(p['name'])}</b> — {p['rating']}\n   {escape(p['short'])}"
        for i, p in enumerate(places, 1)
    ]
    return "🏆 <b>Топ-10 мест</b>\n\n" + "\n\n".join(lines)


def render_place(place: dict) -> tuple[str, InlineKeyboardMarkup]:
    text = (
        f"<b>{escape(place['name'])}</b>\n"
        f"Рейтинг: {place['rating']}\n\n"
        f"{escape(place['description'])}\n\n"
        f"{escape(place['address'])}\n"
        f"{escape(place['hours'])}\n"
        f"{escape(place['price'])}\n"
        f"{escape(place['url'])}"
    )
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ Назад к выбору", callback_data="back_to_info")]]
    )
    return text, keyboard


async def show_top10(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(render_top_text(), parse_mode="HTML", reply_markup=info_keyboard())


async def show_random(update: Update, context: ContextTypes.DEFAULT_TYPE):
    place = random.choice(get_top(10))
    text, keyboard = render_place(place)
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode="HTML")


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Кнопки меню:\n"
        f"• {BTN_TOP10} — список лучших мест\n"
        f"• {BTN_RANDOM} — случайное место с описанием\n\n"
        "Чтобы скрыть меню — отправьте /hide",
    )


async def hide_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Меню скрыто.",
        reply_markup=ReplyKeyboardRemove(),
    )
    await update.message.reply_text(
        "Вернуть:",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("🔙 Показать меню", callback_data="show_menu")]]
        ),
    )


async def safe_edit(query, text: str, reply_markup=None, parse_mode=None):
    """edit_message_text, который не падает на 'Message is not modified'."""
    try:
        await query.edit_message_text(
            text, reply_markup=reply_markup, parse_mode=parse_mode
        )
    except BadRequest as e:
        if "not modified" not in str(e).lower():
            raise


async def on_place_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    try:
        place_id = int(query.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await safe_edit(query, "Некорректные данные кнопки.")
        return

    place = get_by_id(place_id)
    if not place:
        await safe_edit(query, "Место не найдено.", reply_markup=InlineKeyboardMarkup([]))
        return

    text, keyboard = render_place(place)
    await safe_edit(query, text, reply_markup=keyboard, parse_mode="HTML")


async def on_back_to_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await safe_edit(
        query,
        "Выберите место, чтобы узнать подробнее:",
        reply_markup=info_keyboard(),
    )


MENU_HANDLERS = {
    BTN_TOP10: show_top10,
    BTN_RANDOM: show_random,
    BTN_HELP: show_help,
}


async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text if update.message else None
    if not text:
        return
    handler = MENU_HANDLERS.get(text)
    if handler:
        await handler(update, context)
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите кнопку из меню.",
            reply_markup=main_menu_keyboard(),
        )

async def on_show_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "Главное меню:",
        reply_markup=main_menu_keyboard(),
    )
    await query.delete_message()

logger = logging.getLogger(__name__)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Ошибка при обработке апдейта", exc_info=context.error)

    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Что-то пошло не так, попробуйте ещё раз."
            )
        except Exception:
            pass  # нечего показать пользователю — уже не помочь

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Главное меню:",
        reply_markup=main_menu_keyboard(),
    )


load_dotenv()


def main():
    logging.basicConfig(
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
    level=logging.INFO,
    )   
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        raise SystemExit("Не задан BOT_TOKEN")

    try:
        get_top(1)  # форсируем чтение и парсинг places.json
    except Exception as e:
        raise SystemExit(f"places.json не читается: {e}") from e
    app = Application.builder().token(bot_token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("hide", hide_menu))

    app.add_handler(CallbackQueryHandler(on_place_click, pattern=r"^place:\d+$"))
    app.add_handler(CallbackQueryHandler(on_back_to_info, pattern=r"^back_to_info$"))
    app.add_handler(CallbackQueryHandler(on_show_menu, pattern=r"^show_menu$"))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
    app.add_error_handler(error_handler)
    app.run_polling()


if __name__ == "__main__":
    main()