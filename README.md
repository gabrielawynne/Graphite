<div align="center">

<img src="logo.svg" alt="Graphite logo" width="150">

# Graphite

A Discord moderation and community bot with a web-based dashboard for per-server configuration.

[**System design**](DESIGN.md) · [What it does](#what-it-does) · [Stack](#stack) · [Project structure](#project-structure)

</div>

## What it does

Graphite is a full-featured Discord bot built around making server moderation and management easier. It covers:

- **Moderation** — warnings with automatic escalation, mutes, kicks, bans, tempbans, softbans, case management, and moderation history per user
- **Automod** — word filtering, anti-spam, auto-dehoist, alt account detection, and raid mode lockdown
- **Logging** — mod logs, voice logs, role/nickname change logs, server setting logs, and invite tracking
- **Community** — welcome/leave messages, polls, reminders, starboard, support tickets, server stat channels, and role menus
- **Fun & Engagement** — trivia, economy system, custom commands, birthdays, and anonymous confessions
- **Levels** — XP tracking, rank cards, leaderboards, level-up role rewards, and per-channel XP blocking
- **Premium** — giveaways, reaction roles, music/voice playback, AI-powered moderation, server analytics, crossposting, and custom bot branding

## Stack

| Layer | Tech |
|---|---|
| Bot | Python, discord.py |
| Web server | FastAPI |
| Database | PostgreSQL (asyncpg) |
| Dashboard | Vanilla HTML/CSS/JS |

## Project structure

```
Graphite/
├── bot.py           # Bot entry point
├── config.py        # Configuration and environment variables
├── db.py            # Database connection and helpers
├── server.py        # FastAPI web server
├── cogs/
│   └── moderation.py  # Moderation commands cog
└── website/
    ├── index.html         # Public homepage
    ├── commands.html      # Public commands reference
    ├── dashboard.html     # Server selection (post-login)
    ├── modules.html       # Per-server module toggles and config
    ├── server-commands.html  # Per-server command toggles
    ├── server-overview.html  # Server overview page
    ├── server-logs.html   # Log viewer
    ├── style.css          # Global styles
    ├── nav.js             # Sidebar navigation logic
    └── server.js          # Shared server-context helpers
```

## Setup

1. Clone the repo
2. Copy `.env.example` to `.env` and fill in your values:
   ```
   DISCORD_TOKEN=
   CLIENT_ID=
   CLIENT_SECRET=
   DATABASE_URL=
   ```
3. Install dependencies:
   ```
   pip install discord.py fastapi uvicorn asyncpg
   ```
4. Run the bot:
   ```
   py bot.py
   ```
5. Run the dashboard server:
   ```
   py server.py
   ```

<sub>Logo: ASCII art drawn in code.</sub>
