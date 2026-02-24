import asyncio
import re
from dataclasses import dataclass

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage


# =======================
# CONFIG
# =======================
TOKEN = "8568739980:AAEsypomOxL-lZI1GTyURkI-8KK4Kcp_akU"   # <-- BU YERGA YANGI TOKEN QO'Y!
ADMIN_CHAT_ID = 7958070473       # <-- Savollar boradigan chat id


# =======================
# HELPERS
# =======================
def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧩 Tugmali Habar yaratish", callback_data="make_btn_msg")],
        [InlineKeyboardButton(text="❓ Savol berish", callback_data="ask_q")],
    ])

def rasm_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚫 Rasm yo‘q", callback_data="no_photo")]
    ])

def sender_label(m: Message) -> str:
    u = m.from_user
    if not u:
        return "Unknown"
    if u.username:
        return f"@{u.username}"
    name = (u.full_name or "NoName").strip()
    return f"{name} (id: {u.id})"

def is_valid_url(url: str) -> bool:
    url = url.strip()
    return bool(re.match(r"^https?://", url, flags=re.I))


async def replace_prompt(state: FSMContext, target, text: str, reply_markup=None):
    """
    Oldingi bot prompt xabarini o'chirib, yangisini yuboradi.
    target: Message yoki CallbackQuery
    """
    data = await state.get_data()
    last_id = data.get("last_bot_msg_id")

    # qaysi chatga yuborayapmiz
    chat_id = None
    if isinstance(target, Message):
        chat_id = target.chat.id
        bot = target.bot
    else:  # CallbackQuery
        chat_id = target.message.chat.id
        bot = target.bot

    # oldingi promptni o'chirishga urinish
    if last_id:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=last_id)
        except Exception:
            pass

    sent = await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
    await state.update_data(last_bot_msg_id=sent.message_id)


# =======================
# FSM
# =======================
@dataclass
class Draft:
    text: str | None = None
    photo_file_id: str | None = None
    btn_text: str | None = None
    btn_url: str | None = None

class AskFlow(StatesGroup):
    waiting_question = State()

class BtnMsgFlow(StatesGroup):
    waiting_photo_or_skip = State()
    waiting_text = State()
    waiting_btn_text = State()
    waiting_btn_url = State()


# =======================
# BOT
# =======================
dp = Dispatcher(storage=MemoryStorage())

@dp.message(CommandStart())
async def start_cmd(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Assalomu alaykum! Menyudan tanlang:", reply_markup=main_menu())

@dp.callback_query(F.data == "ask_q")
async def ask_q(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.set_state(AskFlow.waiting_question)
    await replace_prompt(state, cb, "Savolingizni yozing. (Bekor qilish: /start)")

@dp.message(AskFlow.waiting_question)
async def got_question(message: Message, state: FSMContext, bot: Bot):
    q = (message.text or "").strip()
    if not q:
        await message.answer("Iltimos, savolni matn qilib yozing.")
        return

    who = sender_label(message)
    await bot.send_message(
        chat_id=ADMIN_CHAT_ID,
        text=f"🆕 Yangi habar\n👤 {who}\n\n❓ Savol:\n{q}"
    )

    await state.clear()
    await message.answer("✅ Savolingiz yuborildi. Menyuga qaytdim:", reply_markup=main_menu())

@dp.callback_query(F.data == "make_btn_msg")
async def make_btn_msg(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.set_state(BtnMsgFlow.waiting_photo_or_skip)
    await state.update_data(draft=Draft().__dict__)
    await replace_prompt(
        state, cb,
        "Habar uchun rasm yuboring.\nAgar rasm bo‘lmasa pastdagi tugmani bosing:",
        reply_markup=rasm_menu()
    )

@dp.callback_query(F.data == "no_photo")
async def no_photo(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    data = await state.get_data()
    draft = Draft(**data.get("draft", {}))
    draft.photo_file_id = None
    await state.update_data(draft=draft.__dict__)
    await state.set_state(BtnMsgFlow.waiting_text)
    await replace_prompt(state, cb, "Matn kiriting:")

@dp.message(BtnMsgFlow.waiting_photo_or_skip, F.photo)
async def got_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    draft = Draft(**data.get("draft", {}))
    draft.photo_file_id = message.photo[-1].file_id  # eng kattasi
    await state.update_data(draft=draft.__dict__)

    await state.set_state(BtnMsgFlow.waiting_text)
    # oldingi promptni o'chirib, yangi prompt chiqaramiz
    await replace_prompt(state, message, "Matn kiriting:")

@dp.message(BtnMsgFlow.waiting_photo_or_skip)
async def waiting_photo_else(message: Message, state: FSMContext):
    # user bu bosqichda rasm yuborishi yoki "Rasm yo'q" bosishi kerak
    await message.answer("Iltimos rasm yuboring yoki 'Rasm yo‘q' tugmasini bosing.")

@dp.message(BtnMsgFlow.waiting_text)
async def got_text(message: Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text:
        await message.answer("Iltimos matn kiriting.")
        return

    data = await state.get_data()
    draft = Draft(**data.get("draft", {}))
    draft.text = text
    await state.update_data(draft=draft.__dict__)

    await state.set_state(BtnMsgFlow.waiting_btn_text)
    await replace_prompt(state, message, "Button uchun nom kiriting:")

@dp.message(BtnMsgFlow.waiting_btn_text)
async def got_btn_text(message: Message, state: FSMContext):
    btn_text = (message.text or "").strip()
    if not btn_text:
        await message.answer("Button nomi bo‘sh bo‘lmasin. Qaytadan yozing.")
        return

    data = await state.get_data()
    draft = Draft(**data.get("draft", {}))
    draft.btn_text = btn_text
    await state.update_data(draft=draft.__dict__)

    await state.set_state(BtnMsgFlow.waiting_btn_url)
    await replace_prompt(state, message, "Link kiriting (https://... bilan):")

@dp.message(BtnMsgFlow.waiting_btn_url)
async def got_btn_url(message: Message, state: FSMContext, bot: Bot):
    url = (message.text or "").strip()
    if not is_valid_url(url):
        await message.answer("Link noto‘g‘ri. Masalan: https://example.com")
        return

    data = await state.get_data()
    draft = Draft(**data.get("draft", {}))
    draft.btn_url = url

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=draft.btn_text or "Open", url=draft.btn_url)]
    ])

    # Tayyor xabarni yuborish (rasm bo'lsa photo + caption)
    if draft.photo_file_id:
        await bot.send_photo(
            chat_id=message.chat.id,
            photo=draft.photo_file_id,
            caption=draft.text or "",
            reply_markup=kb
        )
    else:
        await bot.send_message(
            chat_id=message.chat.id,
            text=draft.text or "",
            reply_markup=kb
        )

    await state.clear()
    await message.answer("✅ Tayyor! Yana kerak bo‘lsa menyu:", reply_markup=main_menu())


async def main():
    bot = Bot(TOKEN)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())