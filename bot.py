import asyncio
import discord
from discord.ext import commands
import config
import db

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.presences = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Graphite online — logged in as {bot.user} ({bot.user.id})")

async def main():
    async with bot:
        await db.init()
        await bot.load_extension("cogs.moderation")
        await bot.start(config.TOKEN)

asyncio.run(main())
