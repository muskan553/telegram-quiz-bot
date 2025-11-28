#!/usr/bin/env python3
# quiz_bot_final_with_serial_explanation_timer_autoclose.py
# Requires: python-telegram-bot==20.7, apscheduler, openpyxl

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import os

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Poll, Update
from telegram.ext import (
    ApplicationBuilder,
    PollAnswerHandler,
    PollHandler,
    ContextTypes,
)

# ================= CONFIG =================
API_TOKEN = os.getenv("API_TOKEN", "8439603350:AAFuZ-JBLzWHdNMT0dYauMfxJ-dx5L4aI5I")

GROUP_ID = -1003432422089
CHANNEL_ID = -1003432422089  # currently unused, but kept
ADMIN_USER_ID = 1403013685

POST_HOUR = 17
POST_MINUTE = 40
TIMEZONE = "Asia/Kolkata"

QUIZ_DURATION_HOURS = 2
QUIZ_DURATION_MINUTES = 0
# ===========================================

# ---------------- QUESTIONS (WITH EXPLANATIONS) ----------------
QUESTIONS = [
    {
        "question": "Which planet is known as the Red Planet?",
        "options": ["Mars", "Jupiter", "Venus", "Saturn"],
        "answer": 0,
        "explanation": "Mars looks red due to iron oxide (rust) on its surface."
    },
    {
        "question": "Who wrote the Indian National Anthem?",
        "options": ["Bankim Chandra Chatterjee", "Rabindranath Tagore", "Sarojini Naidu", "Mahatma Gandhi"],
        "answer": 1,
        "explanation": "Rabindranath Tagore originally wrote 'Jana Gana Mana'."
    },
    {
        "question": "What is the chemical formula of water?",
        "options": ["H2O", "CO2", "O2", "H2"],
        "answer": 0,
        "explanation": "Water is composed of 2 hydrogen atoms and 1 oxygen atom."
    },
]
# ----------------------------------------------------------------

POLL_MAP = {}        # poll_id -> question index
POLL_MESSAGES = {}   # poll_id -> message_id
PARTICIPANTS = {}    # user_id (str) -> data
TZ = ZoneInfo(TIMEZONE)


# ------------------------------------------------------
# AUTO CLOSE POLLS
# ------------------------------------------------------
async def close_all_polls(app):
    print("Closing all polls...")
    for poll_id, msg_id in POLL_MESSAGES.items():
        try:
            await app.bot.stop_poll(chat_id=GROUP_ID, message_id=msg_id)
            print(f"Poll closed: {poll_id}")
        except Exception as e:
            print("Error closing poll:", e)


# ------------------------------------------------------
# LEADERBOARD
# ------------------------------------------------------
async def send_leaderboard(app):
    try:
        total_questions = len(QUESTIONS)
        total_users = len(PARTICIPANTS)

        ranking = sorted(
            PARTICIPANTS.items(),
            key=lambda x: x[1].get("correct", 0),
            reverse=True
        )

        msg = "🏆 *Top Results in Today's Quiz*\n\n"
        msg += f"🖊 {total_questions} Questions\n"
        msg += f"🤓 {total_users} participants\n\n"

        medals = ["🥇", "🥈", "🥉"]

        for i, (uid, data) in enumerate(ranking):
            score = data.get("correct", 0)
            name = data.get("first_name") or data.get("username") or f"User {uid}"

            ft = data.get("first_time")
            lt = data.get("last_time")

            if ft and lt:
                total_sec = int((lt - ft).total_seconds())
                mins = total_sec // 60
                secs = total_sec % 60
                time_text = f" ({mins} min {secs} sec)"
            else:
                time_text = ""

            if i < 3:
                msg += f"{medals[i]} {name} – {score}{time_text}\n"
            else:
                msg += f"{i+1}. {name} – {score}{time_text}\n"

        await app.bot.send_message(
            chat_id=GROUP_ID,
            text=msg,
            parse_mode="Markdown"
        )

    except Exception as e:
        print("Error sending leaderboard:", e)


# ------------------------------------------------------
# TIMER HELPERS
# ------------------------------------------------------
async def hourly_countdown(app, total_seconds):
    hours_left = total_seconds // 3600
    
    for i in range(hours_left, 0, -1):
        await asyncio.sleep(3600)
        await app.bot.send_message(
            chat_id=GROUP_ID,
            text=f"⏳ *{i-1} hours left!*",
            parse_mode="Markdown"
        )


async def send_10_min_left(app):
    await app.bot.send_message(
        chat_id=GROUP_ID,
        text="⏳ *Only 10 minutes left!* Finish quickly!",
        parse_mode="Markdown"
    )


async def send_quiz_closed(app):
    await app.bot.send_message(
        chat_id=GROUP_ID,
        text="🔴 *Quiz Closed!* No more responses allowed.",
        parse_mode="Markdown"
    )


async def run_after_delay(app, delay_seconds, callback):
    if delay_seconds > 0:
        await asyncio.sleep(delay_seconds)
    await callback(app)


# -------------------------------------------
# ANNOUNCE QUIZ
# -------------------------------------------
async def announce_channel(app):
    try:
        now = datetime.now(TZ)
        end_time = now + timedelta(
            hours=QUIZ_DURATION_HOURS,
            minutes=QUIZ_DURATION_MINUTES
        )

        msg = (
            "📢 *Today's Quiz is LIVE!*\n\n"
            f"🟢 *Starts:* {now.strftime('%I:%M %p')}\n"
            f"🔴 *Ends:* {end_time.strftime('%I:%M %p')}\n"
            f"🕒 Valid for {QUIZ_DURATION_HOURS} hours {QUIZ_DURATION_MINUTES} minutes."
        )

        await app.bot.send_message(
            chat_id=GROUP_ID,
            text=msg,
            parse_mode="Markdown"
        )

    except Exception as e:
        print("Announcement error:", e)


# -------------------------------------------
# POST ALL POLLS (WITH SERIAL NUMBERS)
# -------------------------------------------
async def post_quiz_polls(app):
    global POLL_MAP, PARTICIPANTS, POLL_MESSAGES

    POLL_MAP.clear()
    POLL_MESSAGES.clear()
    PARTICIPANTS.clear()

    await announce_channel(app)

    total_seconds = QUIZ_DURATION_HOURS * 3600 + QUIZ_DURATION_MINUTES * 60

    for q_index, q in enumerate(QUESTIONS):
        try:
            full_question = f"[{q_index + 1}/{len(QUESTIONS)}] {q['question']}"

            msg = await app.bot.send_poll(
                chat_id=GROUP_ID,
                question=full_question,
                options=q["options"],
                type=Poll.QUIZ,
                correct_option_id=q["answer"],
                is_anonymous=False,
                explanation=q.get("explanation")
            )

            POLL_MAP[msg.poll.id] = q_index
            POLL_MESSAGES[msg.poll.id] = msg.message_id

            print(f"Posted poll id={msg.poll.id} for Q{q_index + 1}")

            await asyncio.sleep(0.5)
        except Exception as e:
            print("Error posting poll:", e)

    asyncio.create_task(schedule_finish(app, total_seconds))
    asyncio.create_task(hourly_countdown(app, total_seconds))
    asyncio.create_task(run_after_delay(app, total_seconds - 600, send_10_min_left))
    asyncio.create_task(run_after_delay(app, total_seconds, send_quiz_closed))


# -------------------------------------------
# SCHEDULE FINISH
# -------------------------------------------
async def schedule_finish(app, delay_seconds):
    await asyncio.sleep(delay_seconds)
    await finish_quiz_and_export(app)


# -------------------------------------------
# EXPORT + LEADERBOARD + AUTO-CLOSE
# -------------------------------------------
async def finish_quiz_and_export(app):
    from openpyxl import Workbook
    import io

    print("Finishing quiz...")

    headers = ["User ID", "Username", "First Name", "Correct", "Wrong"]
    for i in range(len(QUESTIONS)):
        headers.append(f"Q{i + 1}_Ans")

    wb = Workbook()
    ws = wb.active
    ws.append(headers)

    rows = []

    for uid_str, p in PARTICIPANTS.items():
        correct = p.get("correct", 0)
        wrong = p.get("wrong", 0)

        row = [
            uid_str,
            p.get("username", ""),
            p.get("first_name", ""),
            correct,
            wrong
        ]

        for qi in range(len(QUESTIONS)):
            ans = p["answers"].get(qi) if "answers" in p else None
            if ans is None:
                row.append("")
            else:
                row.append(QUESTIONS[qi]["options"][ans])

        rows.append((correct, row))

    rows.sort(key=lambda x: x[0], reverse=True)

    for _, r in rows:
        ws.append(r)

    bio = io.BytesIO()
    ts = datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
    filename = f"quiz_results_{ts}.xlsx"

    wb.save(bio)
    bio.seek(0)

    try:
        await app.bot.send_document(
            chat_id=ADMIN_USER_ID,
            document=bio,
            filename=filename,
            caption="Quiz results (detailed)."
        )
    except Exception as e:
        print("Error sending Excel to admin:", e)

    await close_all_polls(app)
    await send_leaderboard(app)


# -------------------------------------------
# POLL ANSWER HANDLER (with time tracking)
# -------------------------------------------
async def poll_answer_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        pa = update.poll_answer
        user = pa.user
        poll_id = pa.poll_id
        option_ids = pa.option_ids

        if poll_id not in POLL_MAP or not option_ids:
            return

        q_index = POLL_MAP[poll_id]
        selected = option_ids[0]

        try:
            member = await context.bot.get_chat_member(GROUP_ID, user.id)
            if member.status not in ("member", "administrator", "creator"):
                return
        except Exception:
            return

        uid = str(user.id)

        p = PARTICIPANTS.setdefault(
            uid,
            {
                "username": f"@{user.username}" if user.username else "",
                "first_name": user.first_name or "",
                "correct": 0,
                "wrong": 0,
                "answers": {},
                "first_time": None,
                "last_time": None
            }
        )

        prev = p["answers"].get(q_index)
        correct_index = QUESTIONS[q_index]["answer"]

        if prev is not None:
            if prev == correct_index:
                p["correct"] -= 1
            else:
                p["wrong"] -= 1

        p["answers"][q_index] = selected

        if selected == correct_index:
            p["correct"] += 1
        else:
            p["wrong"] += 1

        now = datetime.now(TZ)
        if p["first_time"] is None:
            p["first_time"] = now
        p["last_time"] = now

    except Exception as exc:
        print("Poll answer error:", exc)


async def poll_update_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return


# -------------------------------------------
# SCHEDULER
# -------------------------------------------
async def schedule_job_runner(app):
    scheduler = AsyncIOScheduler(timezone=TZ)
    loop = asyncio.get_running_loop()

    def job_wrapper():
        asyncio.run_coroutine_threadsafe(post_quiz_polls(app), loop)

    scheduler.add_job(
        job_wrapper,
        trigger="cron",
        hour=POST_HOUR,
        minute=POST_MINUTE
    )

    scheduler.start()
    print(f"Scheduler started: {POST_HOUR:02d}:{POST_MINUTE:02d} {TIMEZONE}")


# -------------------------------------------
# MAIN
# -------------------------------------------
async def main():
    # IMPORTANT: disable Updater to avoid bug on Python 3.13
    app = ApplicationBuilder().token(API_TOKEN).updater(None).build()

    app.add_handler(PollAnswerHandler(poll_answer_handler))
    app.add_handler(PollHandler(poll_update_handler))
    
    await schedule_job_runner(app)

    print("Bot started, running polling...")
    await app.run_polling(close_loop=False)


if __name__ == "__main__":
    asyncio.run(main())
