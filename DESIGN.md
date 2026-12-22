# Graphite: System Design

How Graphite works, what each piece does, and why it's built that way. The README lists the full feature plan; this doc covers what is **built so far**: the warning/escalation system, temp bans, and the dashboard's login and server picker.

## The problem

Most moderation bots treat a warning as just a note. On a real server, a mod wants "third spam warning = 1-hour mute, fifth = ban" applied **the same way by every mod**, without anyone counting by hand. And the rules should be set up in a web page, not by typing config commands.

## Architecture

```
            Discord
           ▲      ▲
  gateway  │      │  REST + OAuth2
           │      │
     bot.py       server.py (FastAPI)  ◄── browser: website/*.html
  discord.py         │  login with Discord, list your servers,
  cogs/moderation    │  read server info and channels
           │         │
           └──► PostgreSQL ◄──┘   warn_categories, escalation_rules, cases, tempbans
                 (asyncpg pool)
```

**Two processes, one database.** The bot holds the gateway connection and acts on members; the web server handles HTTP and logins. They share state only through Postgres, so either can restart without the other.

## The escalation system

```sql
warn_categories  (guild_id, name)                      e.g. "spam", "nsfw"
escalation_rules (category_id, offense_number, punishment, duration)
cases            (guild_id, user_id, mod_id, type, category, reason, created_at)
tempbans         (guild_id, user_id, expires_at)
```

`/warn @user spam [reason]`:

1. Look up the category for this server; refuse if it doesn't exist.
2. **Offense number** = how many earlier cases this user has in this category + 1.
3. Find the rule for that offense number. **If there isn't one, use the highest rule**, so "after the 3rd, always ban" needs only three rows.
4. Insert a case (`RETURNING case_id` gives the case number).
5. Apply the punishment: `warn` (DM only), `mute` (Discord timeout, default 15m), `kick`, `tempban` (default 24h), `ban`. The audit-log reason is `[Case #N] category: reason`, so Discord's own audit log links back to the case.

### Decisions

- **Counting cases instead of storing a counter.** The offense number is derived from the `cases` table, so there's no second number that can drift out of sync. An index on `(guild_id, user_id)` keeps the count fast.
- **Rules as data, not code.** Each server's escalation ladder is rows in a table, so the dashboard can edit it without a deploy. `UNIQUE(category_id, offense_number)` prevents two rules for the same step; `ON DELETE CASCADE` removes a category's rules with it.
- **Native timeouts for mutes.** Discord's `timeout` replaces the old "Muted role" trick: no role to set up, and it can't be bypassed by channel overrides.
- **Temp bans survive restarts.** The expiry is stored in `tempbans`, and a `tasks.loop(minutes=1)` job unbans anything past `expires_at`. An in-memory timer would be lost on restart. `ON CONFLICT ... DO UPDATE` means a second tempban just moves the expiry.
- **Slash commands with permission checks.** `@app_commands.checks.has_permissions(moderate_members=True)` lets Discord hide and block the command for non-mods. Replies are **ephemeral**, so moderation doesn't happen in public.
- **`defer` first.** Discord requires a response within 3 seconds; deferring buys time for the database work.

## The dashboard

**Login is Discord OAuth2** (authorization-code flow, scopes `identify guilds`): `/login` redirects to Discord, `/callback` swaps the code for an access token, fetches the user, and stores them in a **signed session cookie** (Starlette `SessionMiddleware`, one week).

`/api/guilds` fetches **your** servers (with your token) and **the bot's** servers (with the bot token) in parallel, then shows only servers where you have Administrator or Manage Server, marked with whether the bot is already there. The front end is plain HTML/CSS/JS served by the same FastAPI app, so there's no separate build step or CORS setup.

## Known issues (to fix before real use)

- **Guild endpoints don't check permissions.** `/api/guilds/{id}` and `/api/guilds/{id}/channels` only check that you're logged in, then read the server with the bot's token. Any logged-in user could read any server the bot is in by guessing its ID. Each should verify the user manages that guild (as `/api/guilds` does).
- **The OAuth token response is printed** to the console on every login, which puts access tokens in logs.
- **Session defaults are development settings:** the fallback secret `dev-secret-change-me` and `https_only=False` must be replaced in production.
- **The invite link asks for Administrator** (`permissions: 8`). Requesting only what's used (ban, kick, moderate members) is safer.
- `/warn` shows the raw exception text to the moderator on unexpected errors.

## Concepts to study

- **Discord bots:** gateway vs REST, intents, slash commands, interaction deadlines.
- **OAuth2 authorization-code flow,** scopes, and bot tokens vs user tokens.
- **Authorization vs authentication** and IDOR (insecure direct object reference).
- **Async Python:** `asyncio`, connection pools (asyncpg), running requests concurrently with `gather`.
- **Relational design:** deriving counts vs storing them, unique constraints, cascading deletes, composite indexes.
- **Durable scheduling:** persisting deadlines in the database instead of in-memory timers.
