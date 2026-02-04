# -*- coding: utf-8 -*-
# Рабочий бот на aiogram 3.x
# Функции:
# 1. 12 мест (2 колонки кнопок)
# 2. Резерв + автоперенос
# 3. Отписка сразу отовсюду
# 4. Очистка списка (админ)

import asyncio
import json
import os

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from aiogram.filters import Command
from aiogram.exceptions import TelegramBadRequest

# ---------- ENV ----------

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))

if not TOKEN:
    raise RuntimeError("BOT_TOKEN не задан в переменных окружения")

# ---------- НАСТРОЙКИ ----------

DATA_FILE = "participants.json"
SEATS = 12

bot = Bot(TOKEN)
dp = Dispatcher()

# ---------- ДАННЫЕ ----------

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"main": {}, "reserve": []}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


data = load_data()

# ---------- ВСПОМОГАТЕЛЬНОЕ ----------

def user_name(user):
    full = f"{user.first_name or ''} {user.last_name or ''}".strip()
    nick = f"@{user.username}" if user.username else ""
    return f"{full} {nick}".strip()


def build_text():
    text = "🏆 Основной список:\n"
    for i in range(1, SEATS + 1):
        if str(i) in data["main"]:
            text += f"{i}. {data['main'][str(i)]}\n"
        else:
            text += f"{i}. — свободно\n"

    text += "\n🕒 Резерв:\n"
    if data["reserve"]:
        for i, u in enumerate(data["reserve"], 1):
            text += f"{i}. {u}\n"
    else:
        text += "— пусто"

    return text


def get_keyboard():
    kb = []
    row = []

    for i in range(1, SEATS + 1):
        seat = str(i)
        if seat in data["main"]:
            text = f"❌ {data['main'][seat]}"
        else:
            text = "✅"

        row.append(
            InlineKeyboardButton(text=text, callback_data=f"seat_{i}")
        )

        if len(row) == 2:   # 2 колонки
            kb.append(row)
            row = []

    if row:
        kb.append(row)

    kb.append([
        InlineKeyboardButton(text="🕒 Записаться в резерв", callback_data="reserve"),
        InlineKeyboardButton(text="🚪 Отписаться", callback_data="leave")
    ])

    kb.append([
        InlineKeyboardButton(text="🧹 Очистить список", callback_data="clear")
    ])

    return InlineKeyboardMarkup(inline_keyboard=kb)


async def safe_edit(message):
    try:
        await message.edit_text(build_text(), reply_markup=get_keyboard())
    except TelegramBadRequest:
        pass

# ---------- КОМАНДЫ ----------

@dp.message(Command("start_list"))
async def start_list(message: Message):
    await message.answer(build_text(), reply_markup=get_keyboard())

# ---------- CALLBACK ----------

@dp.callback_query(F.data.startswith("seat_"))
async def seat_handler(cb: CallbackQuery):
    seat = cb.data.split("_")[1]
    uname = user_name(cb.from_user)

    # убрать пользователя отовсюду
    data["main"] = {k: v for k, v in data["main"].items() if v != uname}
    if uname in data["reserve"]:
        data["reserve"].remove(uname)

    # занять место
    if seat in data["main"]:
        await cb.answer("Место занято")
        return

    data["main"][seat] = uname
    save_data()
    await safe_edit(cb.message)
    await cb.answer("Место занято")

@dp.callback_query(F.data == "reserve")
async def reserve_handler(cb: CallbackQuery):
    uname = user_name(cb.from_user)

    if uname in data["reserve"] or uname in data["main"].values():
        await cb.answer("Ты уже записан")
        return

    data["reserve"].append(uname)
    save_data()
    await safe_edit(cb.message)
    await cb.answer("Ты в резерве")

@dp.callback_query(F.data == "leave")
async def leave_handler(cb: CallbackQuery):
    uname = user_name(cb.from_user)
    removed = False

    for seat in list(data["main"].keys()):
        if data["main"][seat] == uname:
            del data["main"][seat]
            removed = True

            if data["reserve"]:
                new_user = data["reserve"].pop(0)
                data["main"][seat] = new_user
                await cb.message.answer(
                    f"🔔 {new_user}, для тебя освободилось место!"
                )

    if uname in data["reserve"]:
        data["reserve"].remove(uname)
        removed = True

    if removed:
        save_data()
        await safe_edit(cb.message)
        await cb.answer("Ты удалён")
    else:
        await cb.answer("Тебя нет в списках")

@dp.callback_query(F.data == "clear")
async def clear_handler(cb: CallbackQuery):
    if cb.from_user.id != ADMIN_ID:
        await cb.answer("Нет прав")
        return

    data["main"].clear()
    data["reserve"].clear()
    save_data()
    await safe_edit(cb.message)
    await cb.answer("Список очищен")

# ---------- ЗАПУСК ----------

async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
