import os
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

def parse_offset(offset_str):
    clean_str = offset_str.strip().replace('+', '')
    if ':' in clean_str:
        parts = clean_str.split(':')
        if len(parts) != 2:
            raise ValueError("Invalid colon format")

        hours = float(parts[0])
        minutes = float(parts[1]) / 60.0

        if clean_str.startswith('-') or hours < 0:
            return -abs(hours) - minutes
        else:
            return hours + minutes

    return float(clean_str)

def format_offset(offset_float):
    sign = "+" if offset_float >= 0 else "-"
    abs_val = abs(offset_float)
    hours = int(abs_val)
    minutes = int(round((abs_val % 1) * 60))

    if minutes == 0:
        return f"{sign}{hours}"
    else:
        return f"{sign}{hours}:{minutes:02d}"

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.reply(
        "Welcome to **Rime's Timezone Bot**! 🚀\n\n"
        "1️⃣ Use `/set +5:30` or `/set +6` to save a timezone.\n"
        "2️⃣ Use `/time` to see the current local time.\n\n"
        "*Tip: Reply to someone's message with `/time` or `/set` to do it for them!*"
    )

@dp.message(Command("set"))
async def cmd_set(message: types.Message):
    args = message.text.split()
    if len(args) < 2:
        return await message.reply("⚠️ Usage: `/set +6` or `/set +5:30`")

    raw_offset = args[1]

    try:
        clean_offset = parse_offset(raw_offset)
        pretty_offset = format_offset(clean_offset)
    except ValueError:
        return await message.reply("❌ Invalid format. Please use something like `+6`, `-5.5`, or `5:30`.")

    target = message.reply_to_message.from_user if message.reply_to_message else message.from_user
    user_id = target.id
    username = target.username
    display_name = target.first_name or username or "User"

    url = f"{SUPABASE_URL}/rest/v1/users"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }

    data = {
        "user_id": user_id,
        "username": username,
        "tz_offset": str(clean_offset)
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=data) as response:
                if response.status in [200, 201, 204]:
                    # Display the pretty version to the user
                    await message.reply(f"✅ Success! **{display_name}**'s offset is set to **{pretty_offset}**.")
                    print(f"-> Saved Data: {username or user_id} | Saved DB Float: {clean_offset}")
                else:
                    await message.reply("❌ Database Error.")
    except Exception as e:
        await message.reply("❌ Network Error.")
        print(f"Connection Error: {e}")

@dp.message(Command("time"))
async def cmd_time(message: types.Message):
    target = message.reply_to_message.from_user if message.reply_to_message else message.from_user
    user_id = target.id
    display_name = target.first_name or target.username or "User"

    url = f"{SUPABASE_URL}/rest/v1/users?user_id=eq.{user_id}&select=tz_offset"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}"
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()

                    if data and len(data) > 0:
                        offset_str = data[0].get("tz_offset")

                        try:
                            offset_hours = float(offset_str)
                            user_tz = timezone(timedelta(hours=offset_hours))
                            current_time = datetime.now(user_tz)

                            pretty_offset = format_offset(offset_hours)

                            time_12h = current_time.strftime("%I:%M %p")
                            time_24h = current_time.strftime("%H:%M")
                            date_str = current_time.strftime("%b %d, %Y")

                            prefix = "🕒 Your" if target.id == message.from_user.id else f"🕒 **{display_name}**'s"

                            await message.reply(
                                f"{prefix} local time is: **{time_12h}** `({time_24h})`\n"
                                f"📅 {date_str}\n"
                                f"*(Offset: {pretty_offset})*",
                                parse_mode="Markdown"
                            )

                        except ValueError:
                            await message.reply(f"❌ Invalid offset in database for {display_name}.")
                    else:
                        await message.reply(f"⚠️ I don't know **{display_name}**'s timezone yet!")
                else:
                    await message.reply("❌ Failed to fetch data from Supabase.")
    except Exception as e:
        await message.reply("❌ Network Error.")

async def main():
    print("--- 🚀 Rime's Timezone is Online ---")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
