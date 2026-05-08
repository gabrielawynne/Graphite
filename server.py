import os
from asyncio import gather as asyncio_gather
from pathlib import Path
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
import httpx
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "dev-secret-change-me"),
    https_only=False,
    max_age=60 * 60 * 24 * 7,  # 1 week
)

CLIENT_ID     = os.getenv("DISCORD_CLIENT_ID")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET")
REDIRECT_URI  = os.getenv("DISCORD_REDIRECT_URI", "http://localhost:8000/callback")
BOT_TOKEN     = os.getenv("TOKEN")
API           = "https://discord.com/api/v10"

WEBSITE = Path(__file__).parent / "website"


# ── Auth ──────────────────────────────────────────────────────────────────────

@app.get("/login")
async def login():
    params = urlencode({
        "client_id":     CLIENT_ID,
        "redirect_uri":  REDIRECT_URI,
        "response_type": "code",
        "scope":         "identify guilds",
    })
    return RedirectResponse(f"https://discord.com/oauth2/authorize?{params}")


@app.get("/callback")
async def callback(request: Request, code: str = None, error: str = None):
    if error or not code:
        return RedirectResponse("/dashboard.html")

    async with httpx.AsyncClient() as http:
        tok = await http.post(
            f"{API}/oauth2/token",
            data={
                "client_id":     CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "grant_type":    "authorization_code",
                "code":          code,
                "redirect_uri":  REDIRECT_URI,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        tokens = tok.json()
        print("Discord token response:", tokens)
        access_token = tokens.get("access_token")
        if not access_token:
            print("No access token. Discord said:", tokens)
            return JSONResponse({"error": "oauth_failed", "discord": tokens}, status_code=400)

        user_resp = await http.get(
            f"{API}/users/@me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        user = user_resp.json()

    request.session["user"] = {
        "id":           user["id"],
        "username":     user.get("global_name") or user["username"],
        "avatar":       user.get("avatar"),
        "access_token": access_token,
    }
    return RedirectResponse("/dashboard.html")


@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/")


@app.get("/invite")
async def invite():
    params = urlencode({
        "client_id":  CLIENT_ID,
        "permissions": 8,
        "scope":       "bot applications.commands",
    })
    return RedirectResponse(f"https://discord.com/oauth2/authorize?{params}")


# ── API ───────────────────────────────────────────────────────────────────────

def _avatar(user: dict) -> str:
    if user.get("avatar"):
        return f"https://cdn.discordapp.com/avatars/{user['id']}/{user['avatar']}.png?size=64"
    return f"https://cdn.discordapp.com/embed/avatars/{int(user['id']) % 5}.png"


@app.get("/api/me")
async def api_me(request: Request):
    user = request.session.get("user")
    if not user:
        return JSONResponse({"error": "unauthenticated"}, status_code=401)
    return JSONResponse({
        "id":       user["id"],
        "username": user["username"],
        "avatar":   _avatar(user),
    })


@app.get("/api/guilds")
async def api_guilds(request: Request):
    user = request.session.get("user")
    if not user:
        return JSONResponse({"error": "unauthenticated"}, status_code=401)

    async with httpx.AsyncClient() as http:
        ug, bg = await asyncio_gather(
            http.get(f"{API}/users/@me/guilds",
                     headers={"Authorization": f"Bearer {user['access_token']}"}),
            http.get(f"{API}/users/@me/guilds",
                     headers={"Authorization": f"Bot {BOT_TOKEN}"}),
        )
        user_guilds = ug.json()
        bot_guild_ids = {g["id"] for g in bg.json()}

    ADMIN  = 0x8
    MANAGE = 0x20
    result = []
    for g in user_guilds:
        perms = int(g.get("permissions", 0))
        if not (perms & ADMIN or perms & MANAGE):
            continue
        result.append({
            "id":      g["id"],
            "name":    g["name"],
            "icon":    (f"https://cdn.discordapp.com/icons/{g['id']}/{g['icon']}.png?size=64"
                        if g.get("icon") else None),
            "has_bot": g["id"] in bot_guild_ids,
        })

    return JSONResponse(result)


@app.get("/api/guilds/{guild_id}")
async def api_guild(request: Request, guild_id: str):
    user = request.session.get("user")
    if not user:
        return JSONResponse({"error": "unauthenticated"}, status_code=401)

    async with httpx.AsyncClient() as http:
        resp = await http.get(
            f"{API}/guilds/{guild_id}",
            headers={"Authorization": f"Bot {BOT_TOKEN}"},
        )
    if resp.status_code != 200:
        return JSONResponse({"error": "guild not found"}, status_code=404)

    g = resp.json()
    return JSONResponse({
        "id":   g["id"],
        "name": g["name"],
        "icon": (f"https://cdn.discordapp.com/icons/{g['id']}/{g['icon']}.png?size=64"
                 if g.get("icon") else None),
    })


@app.get("/api/guilds/{guild_id}/channels")
async def api_guild_channels(request: Request, guild_id: str):
    user = request.session.get("user")
    if not user:
        return JSONResponse({"error": "unauthenticated"}, status_code=401)

    async with httpx.AsyncClient() as http:
        resp = await http.get(
            f"{API}/guilds/{guild_id}/channels",
            headers={"Authorization": f"Bot {BOT_TOKEN}"},
        )
    if resp.status_code != 200:
        return JSONResponse({"error": "failed"}, status_code=resp.status_code)

    channels = [
        {"id": c["id"], "name": c["name"]}
        for c in resp.json()
        if c.get("type") == 0  # text channels only
    ]
    channels.sort(key=lambda c: c["name"])
    return JSONResponse(channels)


# ── Static files (must be last) ───────────────────────────────────────────────

app.mount("/", StaticFiles(directory=str(WEBSITE), html=True), name="static")
