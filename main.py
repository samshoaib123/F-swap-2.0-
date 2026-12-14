import asyncio
import hashlib
import logging
import os
import re
import secrets
from collections import deque
from contextlib import suppress
from aiohttp import web
from telegram import Bot, Update
from telegram.error import TelegramError
from engine import swap_faces

logging.disable(logging.CRITICAL)
sessions = {}
seen = deque(maxlen=256)
queue = asyncio.Queue(12)
timers = set()


def clear(chat):
    entry = sessions.pop(chat, None)
    if entry:
        entry[1].cancel()


def remember(chat, image):
    clear(chat)
    timer = asyncio.get_running_loop().call_later(600, clear, chat)
    sessions[chat] = (image, timer)


async def erase(bot, chat, mid):
    with suppress(TelegramError):
        await bot.delete_message(chat, mid)


async def expire(bot, chat, mid):
    await asyncio.sleep(60)
    await erase(bot, chat, mid)


async def handle(bot, msg):
    chat = msg.chat_id
    cmd = (msg.text or "").split("@")[0].strip()
    if cmd == "/cancel":
        clear(chat)
        return await msg.reply_text("Session cleared.")
    if cmd == "/swap":
        if chat not in sessions and len(sessions) >= 4:
            return await msg.reply_text("Busy. Try /swap later.")
        remember(chat, None)
        return await msg.reply_text("⚡ 1/2 • Send a clear front-facing source photo. Use only consenting adults. Send /cancel to stop.")
    if cmd == "/privacy":
        return await msg.reply_text("Pending photos expire in RAM after 10 minutes. I try to remove inputs and delete results after 60 seconds. Telegram may retain copies.")
    if not msg.photo or chat not in sessions:
        return await msg.reply_text("✦ FACE SHIFT • /swap to begin. Send two photos separately, one face per photo. /privacy for details.")
    source = sessions[chat][0]
    clear(chat)
    photo = msg.photo[-1]
    if (photo.file_size or 0) > 4000000 or photo.width * photo.height > 5000000:
        return await msg.reply_text("Please resize and restart with /swap.")
    data = await (await photo.get_file()).download_as_bytearray()
    await erase(bot, chat, msg.message_id)
    if source is None:
        remember(chat, data)
        return await msg.reply_text("◎ 2/2 • Send the target photo within 10 minutes.")
    status = await msg.reply_text("⚡ Photos received ▰▱▱")
    with suppress(TelegramError):
        await status.edit_text("◌ Blending faces ▰▰▱")
    try:
        result = await asyncio.to_thread(swap_faces, source, data)
    except ValueError:
        return await status.edit_text("Face scan missed! Try /swap with one clear face in each photo.")
    finally:
        del source, data
    sent = await bot.send_photo(chat, result, caption="Edited image • Save now. Deletion attempted in 60 seconds.")
    task = asyncio.create_task(expire(bot, chat, sent.message_id))
    timers.add(task)
    task.add_done_callback(timers.discard)
    await status.edit_text("✓ Complete ▰▰▰")


async def worker(bot):
    while True:
        msg = await queue.get()
        try:
            await handle(bot, msg)
        except Exception:
            clear(msg.chat_id)
            with suppress(TelegramError):
                await msg.reply_text("Processing failed. Please retry /swap.")
        finally:
            del msg
            queue.task_done()


async def startup(app):
    async with Bot(os.environ["TELEGRAM_BOT_TOKEN"]) as bot:
        base = (os.getenv("WEBHOOK_BASE_URL") or os.environ["RENDER_EXTERNAL_URL"]).rstrip("/")
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+", base):
            raise RuntimeError("Invalid HTTPS host")
        secret = os.environ["TELEGRAM_WEBHOOK_SECRET"]
        if len(secret) < 16:
            raise RuntimeError("Invalid webhook secret")
        secret = hashlib.sha256(secret.encode()).hexdigest()
        app["bot"], app["secret"] = bot, secret
        await bot.set_webhook(base + "/telegram", secret_token=secret, allowed_updates=["message"], max_connections=1)
        task = asyncio.create_task(worker(bot))
        try:
            yield
        finally:
            task.cancel()
            for chat in list(sessions):
                clear(chat)
            for job in list(timers):
                job.cancel()
            await asyncio.gather(task, *timers, return_exceptions=True)


async def webhook(request):
    header = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not secrets.compare_digest(header.encode(), request.app["secret"].encode()):
        raise web.HTTPForbidden()
    update = Update.de_json(await request.json(), request.app["bot"])
    msg = update.message
    if msg and msg.chat.type == "private" and update.update_id not in seen:
        if queue.full():
            raise web.HTTPServiceUnavailable()
        queue.put_nowait(msg)
        seen.append(update.update_id)
    return web.Response(text="OK")


async def health(request):
    return web.json_response({"status": "ok"})


if __name__ == "__main__":
    app = web.Application()
    app.cleanup_ctx.append(startup)
    app.router.add_get("/healthz", health)
    app.router.add_post("/telegram", webhook)
    web.run_app(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")), access_log=None)
