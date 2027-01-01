import discord
from discord.ext import commands

import logging
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
import os

from libs.chat_channel import ChatChannel

from commands import COMMANDS, SLASH_COMMANDS


load_dotenv()

BOT_TOKEN = os.environ["BOT_TOKEN"]
BOT_PREFIX = os.environ["BOT_PREFIX"]


# Logging configuration
LOG_DIR = Path("logs")
MAX_LOGS = 10

LOG_DIR.mkdir(parents=True, exist_ok=True)


def cleanup_logs() -> None:
    """Keep only the 10 most recent log files."""
    log_files = sorted(
        LOG_DIR.glob("*.log"),
        key=lambda file: file.stat().st_mtime,
        reverse=True
    )

    for old_log in log_files[MAX_LOGS:]:
        old_log.unlink()


# Remove old logs before creating a new one
cleanup_logs()

# Create a new log file
log_filename = LOG_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S.log")

handler = logging.FileHandler(
    filename=log_filename,
    encoding="utf-8",
    mode="w"
)


# discord intents configuration
intents = discord.Intents.default()
intents.message_content = True


bot = commands.Bot(command_prefix=BOT_PREFIX, intents=intents)


# Register commands with the bot
for cmm in COMMANDS:
    bot.add_command(cmm)
    
for slash_cmm in SLASH_COMMANDS:
    bot.tree.add_command(slash_cmm)


@bot.event
async def on_ready() -> None:
    print("Successfully setup")
    ChatChannel()

@bot.event
async def on_connect() -> None:
    print("Connected to Discord")
    
@bot.event
async def setup_hook():
    synced = await bot.tree.sync()
    print(f"Synced {len(synced)} application commands.")
    
 
if __name__ == "__main__":
    bot.run(BOT_TOKEN, log_handler=handler)