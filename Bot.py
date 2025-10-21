import asyncio
import os
from datetime import datetime, timedelta
from collections import defaultdict
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup


BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


SPAM_LIMIT = 3
SPAM_WINDOW = 60
BAN_DURATION = 300


user_activity = defaultdict(list)
banned_users = {}


class SupportState(StatesGroup):
    anon = State()
    not_anon = State()


def is_spam(user_id: int) -> bool:
    now = datetime.now()

    if user_id in banned_users:
        if now < banned_users[user_id]:
            return True
        else:
            del banned_users[user_id]

    user_activity[user_id] = [
        timestamp for timestamp in user_activity[user_id]
        if now - timestamp < timedelta(seconds=SPAM_WINDOW)
    ]


    if len(user_activity[user_id]) >= SPAM_LIMIT:
        banned_users[user_id] = now + timedelta(seconds=BAN_DURATION)
        return True


    user_activity[user_id].append(now)
    return False


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✍️ Анонімно", callback_data="anon")],
        [InlineKeyboardButton(text="👤 Від імені", callback_data="not_anon")]
    ])


@dp.message(CommandStart())
async def start(message: Message):
    if is_spam(message.from_user.id):
        await message.answer(
            "⚠️ Ви надсилаєте повідомлення занадто часто.\n"
            "Будь ласка, зачекайте кілька хвилин перед наступним зверненням."
        )
        return

    await message.answer(
        f"Вітаю, {message.from_user.full_name}!\n\n"
        "Це бот підтримки студентів зроблений студ.радою\n\n"
        "Виберіть, як хочете надіслати повідомлення:",
        reply_markup=start_keyboard()
    )


@dp.callback_query(F.data == "anon")
async def anon(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "✉️ Опишіть вашу ситуацію одним повідомленням.\n\n"
        "Можна прикріпити фото або документ, якщо це допоможе нам краще зрозуміти проблему.\n\n"
        "🧠 Якщо вам потрібна <b>психологічна підтримка</b>, будь ласка, напишіть коротко, що саме вас турбує "
        "(наприклад: “Відчуваю тривогу”, “Проблеми на роботі”, “Потрібна розмова з психологом”).\n\n"
        "📌 <b>Приклад повідомлення:</b>\n"
        "Добрий день. Мене останнім часом турбує тривожність і безсоння. Хотів(-ла) б поспілкуватися з психологом.\n\n"
        "Ми уважно прочитаємо ваше звернення і зв’яжемося з вами якомога швидше ❤️"
    )
    await state.set_state(SupportState.anon)
    await callback.answer()


@dp.callback_query(F.data == "not_anon")
async def not_anon(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "✉️ Опишіть вашу ситуацію одним повідомленням.\n\n"
        "Можна прикріпити фото або документ, якщо це допоможе нам краще зрозуміти проблему.\n\n"
        "🧠 Якщо вам потрібна <b>психологічна підтримка</b>, будь ласка, напишіть коротко, що саме вас турбує "
        "(наприклад: “Відчуваю тривогу”, “Проблеми на роботі”, “Потрібна розмова з психологом”).\n\n"
        "📌 <b>Приклад повідомлення:</b>\n"
        "Добрий день. Мене останнім часом турбує тривожність і безсоння. Хотів(-ла) б поспілкуватися з психологом.\n\n"
        "Ми уважно прочитаємо ваше звернення і зв’яжемося з вами якомога швидше ❤️"
    )
    await state.set_state(SupportState.not_anon)
    await callback.answer()


@dp.message(SupportState.anon)
async def handle_anon(message: Message, state: FSMContext):
    if is_spam(message.from_user.id):
        await message.answer(
            "⚠️ Ви надсилаєте повідомлення занадто часто.\n"
            "Будь ласка, зачекайте кілька хвилин перед наступним зверненням."
        )
        return

    if message.text and len(message.text) < 5:
        await message.answer("❌ Повідомлення занадто коротке. Будь ласка, опишіть вашу ситуацію детальніше.")
        return

    try:
        if message.text:
            await bot.send_message(CHAT_ID, f"<b>Анонімне звернення:</b>\n\n{message.text}")
        else:
            await bot.copy_message(CHAT_ID, message.chat.id, message.message_id,
                                   caption=f"<b>Анонімне звернення:</b>\n\n{message.caption or ''}")

        await message.answer("✅ Дякую! Ваше повідомлення прийняте")
    except Exception as e:
        await message.answer("❌ Виникла помилка при відправці. Спробуйте пізніше.")
        print(f"Error sending message: {e}")

    await state.clear()
    await start(message)


@dp.message(SupportState.not_anon)
async def handle_not_anon(message: Message, state: FSMContext):
    if is_spam(message.from_user.id):
        await message.answer(
            "⚠️ Ви надсилаєте повідомлення занадто часто.\n"
            "Будь ласка, зачекайте кілька хвилин перед наступним зверненням."
        )
        return

    if message.text and len(message.text) < 5:
        await message.answer("❌ Повідомлення занадто коротке. Будь ласка, опишіть вашу ситуацію детальніше.")
        return

    try:
        await bot.send_message(CHAT_ID,
                               f"⬇️ <b>Нове звернення</b> від {message.from_user.full_name} "
                               f"(@{message.from_user.username or 'Немає username'}):")
        await bot.forward_message(CHAT_ID, message.chat.id, message.message_id)
        await message.answer("✅ Дякую! Ваше повідомлення прийняте.")
    except Exception as e:
        await message.answer("❌ Виникла помилка при відправці. Спробуйте пізніше.")


    await state.clear()
    await start(message)


async def ping(request):

    return web.Response(text="✅")


async def main():
    app = web.Application()
    app.router.add_get("/", ping)

    asyncio.create_task(dp.start_polling(bot, skip_updates=True))


    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())