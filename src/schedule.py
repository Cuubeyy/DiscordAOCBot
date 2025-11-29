import shelve
from datetime import datetime
from logging import warning, info, debug, error, critical

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.config import EST
from src.Leaderboard import Leaderboard
from src.utils import build_leaderboard_embed

# Create the scheduler (but DO NOT start it yet)
scheduler = AsyncIOScheduler()


async def init_scheduler():
    """
    Call this once from your bot (e.g., on_ready).
    Ensures the scheduler starts after the event loop is running.
    """
    if not scheduler.running:
        scheduler.start()
        info("AsyncIOScheduler started!")


async def run_schedule(ctx, arg):
    if not arg:
        # Send the next scheduled send time
        try:
            with shelve.open('senjougahara.hitagi') as db:
                hours, minutes = db["scoreboard_send_time"]
                await ctx.message.channel.send(
                    f"The next scheduled scoreboard will send at {hours}:{minutes} EST."
                )
        except KeyError:
            warning("no scheduled scoreboard send time found")
            await ctx.message.channel.send(
                "There is no scheduled next time to send."
            )
        return

    if len(arg) < 2:
        warning(f"invalid schedule input '{arg}'")
        await ctx.message.channel.send(
            "Invalid input. Usage: !schedule +/-offset (where offset is time before (-) or after (+) open)."
        )
        return

    indicator = arg[0]
    offset = arg[1:]

    # Validate input
    if not (indicator in ["-", "+"] and offset.isnumeric()):
        warning(f"invalid schedule input '{arg}'")
        await ctx.message.channel.send(
            "Invalid input. Usage: !schedule +/-offset (where offset is time before (-) or after (+) open)."
        )
        return

    # Calculate offset
    if indicator == "-":
        minutes = -int(offset)
    else:
        minutes = int(offset)

    hours = 24 - (abs(minutes // 60)) if indicator == "-" else abs(minutes) // 60
    minutes = minutes % 60
    print(hours, minutes)

    # Save schedule to disk
    with shelve.open('senjougahara.hitagi') as db:
        db["scoreboard_send_time"] = (hours, minutes)

    # Initialize scheduler with new job
    await schedule_job(ctx)


async def schedule_job(ctx):
    with shelve.open('senjougahara.hitagi') as db:
        hours, minutes = db["scoreboard_send_time"]

    scheduler.remove_all_jobs()

    if datetime.now().month >= 11:
        scheduler.add_job(
            send_scheduled_message,
            CronTrigger(
                hour=str(hours),
                minute=str(minutes),
                second="0",
                timezone=EST
            ),
            args=[ctx]
        )
        await ctx.message.channel.send(
            f"Successfully added scheduled time! The next scheduled scoreboard will send at {hours}:{minutes} EST."
        )
    else:
        warning("No longer scheduling scoreboard messages, as it is not November or December")
        await ctx.message.channel.send(
            "No longer scheduling scoreboard messages, as it is not November or December."
        )


async def send_scheduled_message(ctx):
    with shelve.open('hachikuji.mayoi') as db:
        leaderboard = Leaderboard(db)
        await ctx.message.channel.send(
            embed=build_leaderboard_embed(
                "Custom",
                leaderboard.players[0].name,
                leaderboard.custom_leaderboard()
            )
        )

    # Re-schedule next job
    await schedule_job(ctx)
