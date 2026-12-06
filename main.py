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
from data import get_top, get_by_id, get_categories, get_by_category

import logging

logger = logging.getLogger(__name__)


BTN_TOP10 = "Топ 10 мест"
BTN_RANDOM = "Случайное место из топа"
BTN_CATEGORIES = "🔍 Поиск по категориям"
BTN_HELP = "Помощь"


# ---------- Клавиатуры ----------

def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton(BTN_TOP10), KeyboardButton(BTN_RANDOM)],
            [KeyboardButton(BTN_CATEGORIES), KeyboardButton(BTN_HELP)],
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


def categories_keyboard() -> InlineKeyboardMarkup:
    cats = get_categories()
    buttons = [
        [InlineKeyboardButton(f"📂 {c}", callback_data=f"cat:{i}")]
        for i, c in enumerate(cats)
    ]
    return InlineKeyboardMarkup(buttons)


def category_places_view(cat_idx: int) -> tuple[str, InlineKeyboardMarkup]:
    cats = get_categories()
    cat = cats[cat_idx]  # IndexError пробрасываем наверх
    places = get_by_category(cat)
    text = f"📂 <b>{escape(cat)}</b>\n\nВыберите место, чтобы узнать подробнее:"
    buttons = [
        [
            InlineKeyboardButton(
                f"{i}. {p['name']} — {p['rating']}",
                callback_data=f"place:{p['id']}:cat:{cat_idx}",
            )
        ]
        for i, p in enumerate(places, 1)
    ]
    buttons.append(
        [InlineKeyboardButton("⬅️ К категориям", callback_data="back_to_categories")]
    )
    return text, InlineKeyboardMarkup(buttons)


def render_top_text() -> str:
    places = get_top(10)
    lines = [
        f"{i}. <b>{escape(p['name'])}</b> — {p['rating']}\n   {escape(p['short'])}"
        for i, p in enumerate(places, 1)
    ]
    return "🏆 <b>Топ-10 мест</b>\n\n" + "\n\n".join(lines)


def render_place(place: dict, back_callback: str = "back_to_info") -> tuple[str, InlineKeyboardMarkup]:
    category = place.get("category")
    category_line = f"Категория: {escape(category)}\n" if category else ""
    text = (
        f"<b>{escape(place['name'])}</b>\n"
        f"{category_line}"
        f"Рейтинг: {place['rating']}\n\n"
        f"{escape(place['description'])}\n\n"
        f"{escape(place['address'])}\n"
        f"{escape(place['hours'])}\n"
        f"{escape(place['price'])}\n"
        f"{escape(place['url'])}"
    )
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ Назад", callback_data=back_callback)]]
    )
    return text, keyboard


# ---------- Утилиты ----------

async def cleanup_photo(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    msg_id = context.user_data.pop("last_photo_msg_id", None)
    if msg_id is None:
        return
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
    except Exception as e:
        logger.debug("Не удалось удалить фото %s: %s", msg_id, e)


async def cleanup_top10(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    msg_id = context.user_data.pop("top10_msg_id", None)
    if msg_id is None:
        return
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
    except Exception as e:
        logger.debug("Не удалось удалить топ-10 %s: %s", msg_id, e)


async def safe_edit(query, text: str, reply_markup=None, parse_mode=None):
    try:
        await query.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    except BadRequest as e:
        if "not modified" not in str(e).lower():
            raise


# ---------- Хендлеры меню ----------

async def show_top10(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await cleanup_photo(context, chat_id)
    await cleanup_top10(context, chat_id)

    msg = await update.message.reply_text(
        render_top_text(),
        parse_mode="HTML",
        reply_markup=info_keyboard(),
    )
    context.user_data["top10_msg_id"] = msg.message_id


async def show_random(update: Update, context: ContextTypes.DEFAULT_TYPE):
    place = random.choice(get_top(10))
    text, keyboard = render_place(place)
    await update.message.reply_text(text, reply_markup=keyboard, parse_mode="HTML")


async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await cleanup_photo(context, chat_id)
    cats = get_categories()
    if not cats:
        await update.message.reply_text("Пока нет ни одной категории.")
        return
    await update.message.reply_text(
        "Выберите категорию:",
        reply_markup=categories_keyboard(),
    )


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Кнопки меню:\n"
        f"• {BTN_TOP10} — список лучших мест\n"
        f"• {BTN_RANDOM} — случайное место с описанием\n"
        f"• {BTN_CATEGORIES} — поиск по категориям (музей, парк и т.п.)\n\n"
        "Чтобы скрыть меню — отправьте /hide",
    )


async def hide_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Меню скрыто.", reply_markup=ReplyKeyboardRemove())
    await update.message.reply_text(
        "Вернуть:",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("🔙 Показать меню", callback_data="show_menu")]]
        ),
    )


# ---------- Нажатия по местам ----------

async def on_place_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    try:
        place_id = int(parts[1])
    except (IndexError, ValueError):
        await safe_edit(query, "Некорректные данные кнопки.")
        return

    from_cat = None
    if len(parts) >= 4 and parts[2] == "cat":
        try:
            from_cat = int(parts[3])
        except ValueError:
            from_cat = None

    place = get_by_id(place_id)
    if not place:
        await safe_edit(query, "Место не найдено.", reply_markup=InlineKeyboardMarkup([]))
        return

    back_cb = f"back_to_cat:{from_cat}" if from_cat is not None else "back_to_info"
    text, keyboard = render_place(place, back_cb)
    photo = place.get("photo")

    await cleanup_photo(context, query.message.chat_id)

    if photo:
        try:
            msg = await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=photo,
                caption=text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
            context.user_data["last_photo_msg_id"] = msg.message_id
            return
        except Exception as e:
            logger.warning("Не удалось отправить фото для места %s: %s", place_id, e)

    await safe_edit(query, text, reply_markup=keyboard, parse_mode="HTML")


async def on_back_to_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    msg = query.message
    if msg is None:
        return

    if getattr(msg, "photo", None):
        try:
            await msg.delete()
        except Exception as e:
            logger.warning("Не удалось удалить фото при возврате: %s", e)
        context.user_data.pop("last_photo_msg_id", None)
        return

    await safe_edit(
        query,
        render_top_text(),
        reply_markup=info_keyboard(),
        parse_mode="HTML",
    )


async def on_category_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    try:
        cat_idx = int(query.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await safe_edit(query, "Некорректные данные кнопки.")
        return

    try:
        text, kb = category_places_view(cat_idx)
    except IndexError:
        await safe_edit(query, "Категория не найдена.", reply_markup=categories_keyboard())
        return

    await safe_edit(query, text, reply_markup=kb, parse_mode="HTML")


async def on_back_to_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    msg = query.message
    if msg is None:
        return

    if getattr(msg, "photo", None):
        try:
            await msg.delete()
        except Exception as e:
            logger.warning("Не удалось удалить фото при возврате: %s", e)
        context.user_data.pop("last_photo_msg_id", None)
        return

    await safe_edit(query, "Выберите категорию:", reply_markup=categories_keyboard())


async def on_back_to_cat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    msg = query.message
    if msg is None:
        return

    if getattr(msg, "photo", None):
        try:
            await msg.delete()
        except Exception as e:
            logger.warning("Не удалось удалить фото при возврате: %s", e)
        context.user_data.pop("last_photo_msg_id", None)
        return

    try:
        cat_idx = int(query.data.split(":", 1)[1])
    except (IndexError, ValueError):
        await safe_edit(query, "Некорректные данные кнопки.")
        return

    try:
        text, kb = category_places_view(cat_idx)
    except IndexError:
        await safe_edit(query, "Категория не найдена.", reply_markup=categories_keyboard())
        return

    await safe_edit(query, text, reply_markup=kb, parse_mode="HTML")


# ---------- Текстовое меню ----------

MENU_HANDLERS = {
    BTN_TOP10: show_top10,
    BTN_RANDOM: show_random,
    BTN_CATEGORIES: show_categories,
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

    chat_id = query.message.chat_id
    await cleanup_photo(context, chat_id)
    try:
        await query.delete_message()
    except Exception as e:
        logger.debug("Не удалось удалить сообщение: %s", e)

    await context.bot.send_message(
        chat_id=chat_id,
        text="Главное меню:",
        reply_markup=main_menu_keyboard(),
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Ошибка при обработке апдейта", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Что-то пошло не так, попробуйте ещё раз."
            )
        except Exception:
            pass


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())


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
        get_top(1)
    except Exception as e:
        raise SystemExit(f"places.json не читается: {e}") from e

    app = Application.builder().token(bot_token).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("hide", hide_menu))

    app.add_handler(CallbackQueryHandler(on_place_click, pattern=r"^place:\d+(:cat:\d+)?$"))
    app.add_handler(CallbackQueryHandler(on_back_to_info, pattern=r"^back_to_info$"))
    app.add_handler(CallbackQueryHandler(on_category_click, pattern=r"^cat:\d+$"))
    app.add_handler(CallbackQueryHandler(on_back_to_categories, pattern=r"^back_to_categories$"))
    app.add_handler(CallbackQueryHandler(on_back_to_cat, pattern=r"^back_to_cat:\d+$"))
    app.add_handler(CallbackQueryHandler(on_show_menu, pattern=r"^show_menu$"))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))
    app.add_error_handler(error_handler)
    app.run_polling()


if __name__ == "__main__":
    main()