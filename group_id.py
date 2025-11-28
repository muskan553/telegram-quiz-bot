import asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, filters, ContextTypes

TOKEN = "8439603350:AAFuZ-JBLzWHdNMT0dYauMfxJ-dx5L4aI5I"

async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    print(f"\n🔍 Chat ID Detected: {chat_id}\n")
    await update.message.reply_text(f"Chat ID: {chat_id}")

    # Stop bot automatically after detection
    asyncio.get_event_loop().stop()

async def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(MessageHandler(filters.ALL, show_id))

    print("BOT RUNNING... Send ANY message in YOUR GROUP now.")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    
    # Keep running until stopped
    while True:
        await asyncio.sleep(1)

# START without using asyncio.run()
loop = asyncio.get_event_loop()
loop.create_task(main())
loop.run_forever()
