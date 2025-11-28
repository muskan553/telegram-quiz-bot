#!/usr/bin/env python3
# quiz_bot_final_with_full_filters.py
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
API_TOKEN = "8439603350:AAFuZ-JBLzWHdNMT0dYauMfxJ-dx5L4aI5I"

GROUP_ID = -1003432422089
CHANNEL_ID = -1003432422089
ADMIN_USER_ID = 1403013685

POST_HOUR = 15
POST_MINUTE = 45
TIMEZONE = "Asia/Kolkata"

QUIZ_DURATION_HOURS = 2
QUIZ_DURATION_MINUTES = 0
# ===========================================

# ---------------- QUESTIONS WITH EXPLANATIONS ----------------
QUESTIONS = [
    {
        "question": "Which is the longest river in the world?",
        "options": ["Nile", "Amazon", "Yangtze", "Mississippi"],
        "answer": 0,
        "explanation": "The Nile is traditionally considered the longest river."
    },
    {
        "question": "Who is known as the Father of the Indian Constitution?",
        "options": ["Jawaharlal Nehru", "B. R. Ambedkar", "Mahatma Gandhi", "Rajendra Prasad"],
        "answer": 1,
        "explanation": "Dr. B.R. Ambedkar was the Chairman of the Drafting Committee."
    },
    {
        "question": "Which metal is liquid at room temperature?",
        "options": ["Mercury", "Iron", "Aluminium", "Copper"],
        "answer": 0,
        "explanation": "Mercury is the only metal that remains liquid at room temperature."
    },
    {
        "question": "What is the hardest natural substance on Earth?",
        "options": ["Diamond", "Gold", "Iron", "Quartz"],
        "answer": 0,
        "explanation": "Diamond is the hardest natural known material."
    }
]
# ----------------------------------------------------------------

POLL_MAP = {}
POLL_MESSAGES = {}
PARTICIPANTS = {}
TZ = ZoneInfo(TIMEZONE)


# ------------------------------------------------------
# AUTO CLOSE POLLS
# ------------------------------------------------------
async def close_all_polls(app):
    for poll_id, msg_id in POLL_MESSAGES.items():
        try:
            await app.bot.stop_poll(chat_id=GROUP_ID, message_id=msg_id)
        except:
            pass


# ------------------------------------------------------
# LEADERBOARD (FILTER EMPTY USERS)
# ------------------------------------------------------
async def send_leaderboard(app):
    try:
        total_questions = len(QUESTIONS)

        # Remove users who did not answer even ONE question
        valid_users = [
            (uid, data) for uid, data in PARTICIPANTS.items()
            if data.get("answers") and len(data["answers"]) > 0
        ]

        total_users = len(valid_users)

        # Sort by score
        ranking = sorted(
            valid_users,
            key=lambda x: x[1].get("correct", 0),
            reverse=True
        )

        msg = "🏆 *Top Results in Today's Quiz*\n\n"
        msg += f"🖊 {total_questions} Questions\n"
        msg += f"🤓 {total_users} participants\n\n"

        medals = ["🥇", "🥈", "🥉"]

        for i, (uid, data) in enumerate(ranking, start=1):
            name = data.get("first_name") or data.get("username") or f"User {uid}"
            score = data.get("correct", 0)

            # Time calculation
            ft = data.get("first_time")
            lt = data.get("last_time")
            if ft and lt:
                total_sec = int((lt - ft).total_seconds())
                mins = total_sec // 60
                secs = total_sec % 60
                time_text = f" ({mins} min {secs} sec)"
            else:
                time_text = ""

            # Medal for top 3
            if i <= 3:
                prefix = medals[i - 1] + " "
            else:
                prefix = f"{i}. "

            msg += f"{prefix}{name} – {score}{time_text}\n"

        await app.bot.send_message(
            chat_id=GROUP_ID,
            text=msg,
            parse_mode="Markdown"
        )

    except Exception as e:
        print("Error leaderboard:", e)


# ------------------------------------------------------
# TIMER HELPERS
# ------------------------------------------------------
async def hourly_countdown(app, total_seconds):
    hours_left = total_seconds // 3600

    # Prevent "0 hours left"
    for remaining in range(hours_left - 1, 0, -1):
        await asyncio.sleep(3600)
        await app.bot.send_message(
            chat_id=GROUP_ID,
            text=f"⏳ *{remaining} hours left!*",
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


# ------------------------------------------------------
# ANNOUNCEMENT
# ------------------------------------------------------
async def announce_channel(app):
    now = datetime.now(TZ)
    end = now + timedelta(hours=QUIZ_DURATION_HOURS, minutes=QUIZ_DURATION_MINUTES)

    msg = (
        "📢 *Today's Quiz is LIVE!*\n\n"
        f"🟢 *Starts:* {now.strftime('%I:%M %p')}\n"
        f"🔴 *Ends:* {end.strftime('%I:%M %p')}\n"
        f"🕒 Valid for {QUIZ_DURATION_HOURS} hours {QUIZ_DURATION_MINUTES} minutes."
    )

    await app.bot.send_message(chat_id=GROUP_ID, text=msg, parse_mode="Markdown")


# ------------------------------------------------------
# POST POLLS WITH SERIAL NUMBER + EXPLANATION
# ------------------------------------------------------
async def post_quiz_polls(app):
    global POLL_MAP, POLL_MESSAGES, PARTICIPANTS

    POLL_MAP.clear()
    POLL_MESSAGES.clear()
    PARTICIPANTS.clear()

    await announce_channel(app)

    total_seconds = QUIZ_DURATION_HOURS * 3600 + QUIZ_DURATION_MINUTES * 60

    for q_index, q in enumerate(QUESTIONS):
        try:
            full_question = f"[{q_index+1}/{len(QUESTIONS)}] {q['question']}"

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

            await asyncio.sleep(0.5)

        except Exception as e:
            print("Error posting poll:", e)

    # Schedulers
    asyncio.create_task(schedule_finish(app, total_seconds))
    asyncio.create_task(hourly_countdown(app, total_seconds))

    if total_seconds > 600:
        asyncio.create_task(run_after_delay(app, total_seconds - 600, send_10_min_left))

    asyncio.create_task(run_after_delay(app, total_seconds, send_quiz_closed))


# ------------------------------------------------------
# SCHEDULE QUIZ END
# ------------------------------------------------------
async def schedule_finish(app, delay_seconds):
    await asyncio.sleep(delay_seconds)
    await finish_quiz_and_export(app)


# ------------------------------------------------------
# EXPORT + LEADERBOARD
# ------------------------------------------------------
async def finish_quiz_and_export(app):
    from openpyxl import Workbook
    import io

    headers = ["User ID", "Username", "First Name", "Correct", "Wrong"]
    for i in range(len(QUESTIONS)):
        headers.append(f"Q{i+1}_Ans")

    wb = Workbook()
    ws = wb.active
    ws.append(headers)

    for uid, p in PARTICIPANTS.items():
        if not p.get("answers"):
            continue  # Skip users who never answered anything

        row = [
            uid, p.get("username",""), p.get("first_name",""),
            p.get("correct",0), p.get("wrong",0)
        ]

        for qi in range(len(QUESTIONS)):
            ans = p["answers"].get(qi)
            if ans is None:
                row.append("")
            else:
                row.append(QUESTIONS[qi]["options"][ans])

        ws.append(row)

    # Save Excel
    bio = io.BytesIO()
    ts = datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
    filename = f"quiz_results_{ts}.xlsx"
    wb.save(bio)
    bio.seek(0)

    # Send Excel
    try:
        await app.bot.send_document(
            chat_id=ADMIN_USER_ID,
            document=bio,
            filename=filename,
            caption="Quiz results (detailed)"
        )
    except:
        pass

    await close_all_polls(app)
    await send_leaderboard(app)


# ------------------------------------------------------
# HANDLE POLL ANSWERS (track only real responders)
# ------------------------------------------------------
async def poll_answer_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        pa = update.poll_answer
        user = pa.user
        poll_id = pa.poll_id
        option_ids = pa.option_ids

        # Ignore empty answers
        if poll_id not in POLL_MAP or not option_ids:
            return

        q_index = POLL_MAP[poll_id]
        selected = option_ids[0]

        # Only group members count
        try:
            member = await context.bot.get_chat_member(GROUP_ID, user.id)
            if member.status not in ("member", "administrator", "creator"):
                return
        except:
            return

        uid = str(user.id)
        now = datetime.now(TZ)

        p = PARTICIPANTS.setdefault(uid, {
            "username": f"@{user.username}" if user.username else "",
            "first_name": user.first_name or "",
            "correct": 0,
            "wrong": 0,
            "answers": {},
            "first_time": None,
            "last_time": None
        })

        # Update correctness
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

        # Track time
        if p["first_time"] is None:
            p["first_time"] = now
        p["last_time"] = now

    except Exception as exc:
        print("poll_answer error:", exc)


async def poll_update_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return


# ------------------------------------------------------
# SCHEDULER
# ------------------------------------------------------
async def schedule_job_runner(app):
    scheduler = AsyncIOScheduler(timezone=TZ)
    loop = asyncio.get_running_loop()

    def job_wrapper():
        asyncio.run_coroutine_threadsafe(post_quiz_polls(app), loop)

    scheduler.add_job(job_wrapper, trigger="cron", hour=POST_HOUR, minute=POST_MINUTE)
    scheduler.start()


# ------------------------------------------------------
# MAIN
# ------------------------------------------------------
async def main():
    app = ApplicationBuilder().token(API_TOKEN).build()

    app.add_handler(PollAnswerHandler(poll_answer_handler))
    app.add_handler(PollHandler(poll_update_handler))

    await app.initialize()
    await app.start()
    await schedule_job_runner(app)

    print("Bot started...")
    await app.updater.start_polling()
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
