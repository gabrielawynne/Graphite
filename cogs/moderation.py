import discord
from discord.ext import commands, tasks
from discord import app_commands
from datetime import timedelta, timezone, datetime
import re
import db

DURATION_RE = re.compile(r'^(\d+)([mhd])$')

def parse_duration(s: str) -> timedelta | None:
    m = DURATION_RE.match(s.strip().lower())
    if not m:
        return None
    amount, unit = int(m.group(1)), m.group(2)
    if unit == 'm':
        return timedelta(minutes=amount)
    if unit == 'h':
        return timedelta(hours=amount)
    return timedelta(days=amount)

def format_duration(s: str) -> str:
    m = DURATION_RE.match(s.strip().lower())
    if not m:
        return s
    amount, unit = int(m.group(1)), m.group(2)
    label = {'m': 'minute', 'h': 'hour', 'd': 'day'}[unit]
    return f"{amount} {label}{'s' if amount != 1 else ''}"


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.check_tempbans.start()

    def cog_unload(self):
        self.check_tempbans.cancel()

    # ── /warn ────────────────────────────────────────────────────────────────

    @app_commands.command(name="warn", description="Warn a user under a specific category")
    @app_commands.describe(
        user="The user to warn",
        category="Warning category (e.g. racism, spam)",
        reason="Optional extra context"
    )
    @app_commands.checks.has_permissions(moderate_members=True)
    async def warn(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        category: str,
        reason: str = None
    ):
        await interaction.response.defer(ephemeral=True)
        guild_id = interaction.guild_id
        category = category.lower().strip()

        try:
            async with db.pool.acquire() as conn:
                cat = await conn.fetchrow(
                    "SELECT id FROM warn_categories WHERE guild_id = $1 AND name = $2",
                    guild_id, category
                )
                if not cat:
                    await interaction.followup.send(
                        f"No warning category `{category}` exists for this server. "
                        "Set one up in the dashboard.",
                        ephemeral=True
                    )
                    return

                offense_number = await conn.fetchval(
                    "SELECT COUNT(*) FROM cases WHERE guild_id = $1 AND user_id = $2 AND category = $3",
                    guild_id, user.id, category
                ) + 1

                rule = await conn.fetchrow(
                    """
                    SELECT punishment, duration FROM escalation_rules
                    WHERE category_id = $1 AND offense_number = $2
                    """,
                    cat['id'], offense_number
                )
                if not rule:
                    rule = await conn.fetchrow(
                        """
                        SELECT punishment, duration FROM escalation_rules
                        WHERE category_id = $1
                        ORDER BY offense_number DESC LIMIT 1
                        """,
                        cat['id']
                    )
                if not rule:
                    await interaction.followup.send(
                        f"Category `{category}` has no escalation rules configured.",
                        ephemeral=True
                    )
                    return

                case_id = await conn.fetchval(
                    """
                    INSERT INTO cases (guild_id, user_id, mod_id, type, category, reason)
                    VALUES ($1, $2, $3, 'warn', $4, $5)
                    RETURNING case_id
                    """,
                    guild_id, user.id, interaction.user.id, category, reason
                )

            action = await self._apply_punishment(
                interaction, user, rule['punishment'], rule['duration'], category, reason, case_id
            )

            suffix = f" — {reason}" if reason else ""
            await interaction.followup.send(
                f"**Case #{case_id}** | {user.mention} warned for `{category}`{suffix}\n"
                f"Offense **#{offense_number}** → {action}",
                ephemeral=True
            )

        except discord.Forbidden:
            await interaction.followup.send(
                "I don't have permission to punish that user. Make sure my role is above theirs "
                "and they are not an administrator.",
                ephemeral=True
            )
        except Exception as e:
            print(f"[warn error] {type(e).__name__}: {e}")
            await interaction.followup.send(
                f"Something went wrong: `{type(e).__name__}: {e}`",
                ephemeral=True
            )

    # ── punishment dispatcher ────────────────────────────────────────────────

    async def _apply_punishment(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        punishment: str,
        duration_str: str | None,
        category: str,
        reason: str | None,
        case_id: int
    ) -> str:
        guild = interaction.guild
        audit = f"[Case #{case_id}] {category}" + (f": {reason}" if reason else "")

        if punishment == 'warn':
            await self._try_dm(user, guild.name, category, reason)
            return "warned (logged, no further action)"

        if punishment == 'mute':
            delta = parse_duration(duration_str) if duration_str else timedelta(minutes=15)
            until = discord.utils.utcnow() + delta
            await user.timeout(until, reason=audit)
            return f"muted for {format_duration(duration_str or '15m')}"

        if punishment == 'kick':
            await user.kick(reason=audit)
            return "kicked"

        if punishment == 'tempban':
            delta = parse_duration(duration_str) if duration_str else timedelta(hours=24)
            expires = discord.utils.utcnow() + delta
            await guild.ban(user, reason=audit, delete_message_days=0)
            async with db.pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO tempbans (guild_id, user_id, expires_at)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (guild_id, user_id) DO UPDATE SET expires_at = $3
                    """,
                    guild.id, user.id, expires
                )
            return f"temp banned for {format_duration(duration_str or '24h')}"

        if punishment == 'ban':
            await guild.ban(user, reason=audit, delete_message_days=0)
            return "permanently banned"

        return punishment

    async def _try_dm(self, user: discord.Member, guild_name: str, category: str, reason: str | None):
        try:
            msg = f"You were warned in **{guild_name}** for: `{category}`"
            if reason:
                msg += f"\nReason: {reason}"
            await user.send(msg)
        except discord.Forbidden:
            pass

    # ── temp ban expiry task ─────────────────────────────────────────────────

    @tasks.loop(minutes=1)
    async def check_tempbans(self):
        if db.pool is None:
            return
        async with db.pool.acquire() as conn:
            expired = await conn.fetch(
                "SELECT guild_id, user_id FROM tempbans WHERE expires_at <= NOW()"
            )
            for row in expired:
                guild = self.bot.get_guild(row['guild_id'])
                if guild:
                    try:
                        await guild.unban(
                            discord.Object(id=row['user_id']),
                            reason="Temp ban expired"
                        )
                    except (discord.NotFound, discord.Forbidden):
                        pass
                await conn.execute(
                    "DELETE FROM tempbans WHERE guild_id = $1 AND user_id = $2",
                    row['guild_id'], row['user_id']
                )

    @check_tempbans.before_loop
    async def before_check_tempbans(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
