import asyncio
import base64
import hashlib
import hmac
import html
import json
import logging
import os
import random
import re
import sqlite3
from contextlib import closing
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo

import aiohttp as aiohttp_client
from aiohttp import web
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.constants import ChatType, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)
from dotenv import load_dotenv

from chat_texts import LANGS, club_phrase, lang_from_code, players_word, t, teams_word


load_dotenv()

DB_PATH = os.getenv("DB_PATH", "invites.sqlite3")
# Team logos live next to the database, one file per team ("<team_id>").
TEAM_LOGO_DIR = Path(os.getenv("TEAM_LOGO_DIR", str(Path(DB_PATH).resolve().parent / "team_logos")))
TEAM_LOGO_MAX_BYTES = 300 * 1024
BOT_TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")
CAPTAIN_GROUP_ID = os.getenv("CAPTAIN_GROUP_ID", "")
FACEIT_API_KEY = os.getenv("FACEIT_API_KEY", "")
FACEIT_HUB_ID = os.getenv("FACEIT_HUB_ID", "")
# FACEIT turned hubs into "clubs": the old /ru/hub/<id> link now gives "Page not found".
# Without a language part FACEIT opens the page in the visitor's own language.
FACEIT_HUB_URL = os.getenv("FACEIT_HUB_URL", "").strip() or (
    f"https://www.faceit.com/club/{FACEIT_HUB_ID}" if FACEIT_HUB_ID else ""
)
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
WEBAPP_HOST = os.getenv("WEBAPP_HOST", "127.0.0.1")
WEBAPP_PORT = int(os.getenv("WEBAPP_PORT", "8080"))
WEB_DIR = Path(__file__).parent / "web"
CLUB_INFO_PATH = Path(os.getenv("CLUB_INFO_PATH", str(Path(__file__).parent / "club_info.json")))
SNAPSHOT_TZ = ZoneInfo(os.getenv("SNAPSHOT_TZ", "Europe/Warsaw"))
WEEKLY_RESET_WEEKDAY = 6
WEEKLY_RESET_TIME = time(23, 59)
TOURNAMENT_BRACKET_HOUR = 4
TOURNAMENT_BRACKET_MINUTE = 0
VALID_BRACKET_SIZES = [4, 8, 16]
LEAGUE_GAMES = {
    "cs2": "CS2",
}
LEAGUE_FORMATS = {
    "2x2": {"title": "2×2", "min": 2, "max": 2},
    "5x5": {"title": "5×5", "min": 5, "max": 6},
}
LEAGUE_ADMIN_IDS = {
    int(value.strip())
    for value in os.getenv("LEAGUE_ADMIN_IDS", "").split(",")
    if value.strip().isdigit()
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def utc_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def db() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with closing(db()) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS invite_links (
                invite_link TEXT PRIMARY KEY,
                owner_id INTEGER NOT NULL,
                owner_username TEXT,
                owner_full_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS invited_members (
                chat_id INTEGER NOT NULL,
                invited_user_id INTEGER NOT NULL,
                invite_link TEXT NOT NULL,
                owner_id INTEGER NOT NULL,
                joined_at TEXT NOT NULL,
                PRIMARY KEY (chat_id, invited_user_id)
            );

            CREATE TABLE IF NOT EXISTS app_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS weekly_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                file_path TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id INTEGER PRIMARY KEY,
                club_login TEXT NOT NULL DEFAULT '',
                coins INTEGER NOT NULL DEFAULT 0,
                visits INTEGER NOT NULL DEFAULT 0,
                last_daily_reward_date TEXT NOT NULL DEFAULT '',
                last_visit_reward_date TEXT NOT NULL DEFAULT '',
                visit_streak INTEGER NOT NULL DEFAULT 0,
                instagram_reward_claimed INTEGER NOT NULL DEFAULT 0,
                discord_reward_claimed INTEGER NOT NULL DEFAULT 0,
                instagram_reward_requested_at TEXT NOT NULL DEFAULT '',
                discord_reward_requested_at TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                code TEXT NOT NULL UNIQUE,
                leader_id INTEGER NOT NULL,
                is_public INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clan_members (
                user_id INTEGER PRIMARY KEY,
                clan_id INTEGER NOT NULL,
                role TEXT NOT NULL DEFAULT 'member',
                username TEXT NOT NULL DEFAULT '',
                full_name TEXT NOT NULL DEFAULT '',
                joined_at TEXT NOT NULL,
                FOREIGN KEY (clan_id) REFERENCES clans(id)
            );

            CREATE TABLE IF NOT EXISTS clan_xp_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                clan_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                kind TEXT NOT NULL,
                day_key TEXT NOT NULL,
                week_start TEXT NOT NULL,
                month_key TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (clan_id) REFERENCES clans(id)
            );

            CREATE TABLE IF NOT EXISTS clan_daily_goals (
                clan_id INTEGER NOT NULL,
                day_key TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (clan_id, day_key)
            );

            CREATE TABLE IF NOT EXISTS league_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id INTEGER NOT NULL UNIQUE,
                username TEXT NOT NULL DEFAULT '',
                game_nick_cs2 TEXT NOT NULL DEFAULT '',
                faceit_nickname TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'player',
                xp INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS league_seasons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game TEXT NOT NULL,
                format TEXT,
                name TEXT NOT NULL DEFAULT '',
                start_date TEXT NOT NULL DEFAULT '',
                end_date TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'registration',
                winner_team_id INTEGER
            );

            CREATE TABLE IF NOT EXISTS league_teams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                game TEXT NOT NULL,
                format TEXT,
                captain_id INTEGER NOT NULL,
                season_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                invite_token TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY (captain_id) REFERENCES league_users(id),
                FOREIGN KEY (season_id) REFERENCES league_seasons(id)
            );

            CREATE TABLE IF NOT EXISTS league_team_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                season_id INTEGER,
                joined_at TEXT NOT NULL,
                UNIQUE (team_id, user_id),
                FOREIGN KEY (team_id) REFERENCES league_teams(id),
                FOREIGN KEY (user_id) REFERENCES league_users(id)
            );

            CREATE TABLE IF NOT EXISTS league_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_id INTEGER NOT NULL,
                team1_id INTEGER NOT NULL,
                team2_id INTEGER NOT NULL,
                scheduled_at TEXT NOT NULL DEFAULT '',
                score1 INTEGER,
                score2 INTEGER,
                status TEXT NOT NULL DEFAULT 'scheduled',
                winner_id INTEGER,
                FOREIGN KEY (season_id) REFERENCES league_seasons(id),
                FOREIGN KEY (team1_id) REFERENCES league_teams(id),
                FOREIGN KEY (team2_id) REFERENCES league_teams(id)
            );

            CREATE TABLE IF NOT EXISTS league_match_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL,
                reported_by INTEGER NOT NULL,
                score_own INTEGER NOT NULL,
                score_opponent INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (match_id, reported_by),
                FOREIGN KEY (match_id) REFERENCES league_matches(id),
                FOREIGN KEY (reported_by) REFERENCES league_users(id)
            );

            CREATE TABLE IF NOT EXISTS league_standings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                rank INTEGER NOT NULL,
                prev_rank INTEGER,
                played INTEGER NOT NULL DEFAULT 0,
                wins INTEGER NOT NULL DEFAULT 0,
                losses INTEGER NOT NULL DEFAULT 0,
                points INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (season_id) REFERENCES league_seasons(id),
                FOREIGN KEY (team_id) REFERENCES league_teams(id)
            );

            CREATE TABLE IF NOT EXISTS tournaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                season_id INTEGER NOT NULL,
                format TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'registration',
                week_start TEXT NOT NULL,
                bracket_generated_at TEXT NOT NULL DEFAULT '',
                winner_team_id INTEGER,
                created_at TEXT NOT NULL,
                FOREIGN KEY (season_id) REFERENCES league_seasons(id)
            );

            CREATE TABLE IF NOT EXISTS tournament_registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                registered_at TEXT NOT NULL,
                priority INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'registered',
                UNIQUE (tournament_id, team_id),
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id),
                FOREIGN KEY (team_id) REFERENCES league_teams(id)
            );

            CREATE TABLE IF NOT EXISTS tournament_bracket_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tournament_id INTEGER NOT NULL,
                round INTEGER NOT NULL,
                match_number INTEGER NOT NULL,
                team1_id INTEGER,
                team2_id INTEGER,
                winner_id INTEGER,
                score1 INTEGER,
                score2 INTEGER,
                status TEXT NOT NULL DEFAULT 'pending',
                thread_id INTEGER,
                scheduled_at TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (tournament_id) REFERENCES tournaments(id)
            );

            CREATE TABLE IF NOT EXISTS tournament_match_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id INTEGER NOT NULL,
                team_id INTEGER NOT NULL,
                reported_by INTEGER NOT NULL,
                score1 INTEGER NOT NULL,
                score2 INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE (match_id, team_id),
                FOREIGN KEY (match_id) REFERENCES tournament_bracket_matches(id)
            );

            -- Chat language of each Telegram user: pl / ru / en.
            -- manual = 1 when the person picked it (/lang or the app switch), 0 = from Telegram settings.
            CREATE TABLE IF NOT EXISTS user_lang (
                tg_id INTEGER PRIMARY KEY,
                lang TEXT NOT NULL,
                manual INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        ensure_user_profile_columns(connection)
        ensure_league_format_columns(connection)
        ensure_league_member_columns(connection)
        ensure_league_user_faceit_column(connection)
        ensure_tournament_indexes(connection)
        ensure_bracket_faceit_column(connection)
        ensure_team_logo_columns(connection)
        ensure_weekly_period_start(connection)
        ensure_default_league_seasons(connection)
        connection.commit()


def ensure_tournament_indexes(connection: sqlite3.Connection) -> None:
    connection.execute("CREATE INDEX IF NOT EXISTS idx_tournament_season ON tournaments (season_id)")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_bracket_tournament ON tournament_bracket_matches (tournament_id, round)")


def ensure_bracket_faceit_column(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(tournament_bracket_matches)").fetchall()}
    if "faceit_match_url" not in columns:
        connection.execute("ALTER TABLE tournament_bracket_matches ADD COLUMN faceit_match_url TEXT NOT NULL DEFAULT ''")


def ensure_team_logo_columns(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(league_teams)").fetchall()}
    if "logo_version" not in columns:
        connection.execute("ALTER TABLE league_teams ADD COLUMN logo_version INTEGER NOT NULL DEFAULT 0")
    if "logo_mime" not in columns:
        connection.execute("ALTER TABLE league_teams ADD COLUMN logo_mime TEXT NOT NULL DEFAULT ''")


def team_logo_url(row: sqlite3.Row) -> str:
    """Public URL of a team logo ('' if none); the version busts the browser cache after a change."""
    try:
        version = int(row["logo_version"] or 0)
    except (IndexError, KeyError):
        return ""
    return f"/team-logo/{int(row['id'])}?v={version}" if version else ""


def ensure_league_user_faceit_column(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(league_users)").fetchall()
    }
    if "faceit_nickname" not in columns:
        connection.execute("ALTER TABLE league_users ADD COLUMN faceit_nickname TEXT NOT NULL DEFAULT ''")


def ensure_user_profile_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(user_profiles)").fetchall()
    }
    if "coins" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN coins INTEGER NOT NULL DEFAULT 0")
    if "visits" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN visits INTEGER NOT NULL DEFAULT 0")
    if "last_daily_reward_date" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN last_daily_reward_date TEXT NOT NULL DEFAULT ''")
    if "last_visit_reward_date" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN last_visit_reward_date TEXT NOT NULL DEFAULT ''")
    if "visit_streak" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN visit_streak INTEGER NOT NULL DEFAULT 0")
    if "instagram_reward_claimed" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN instagram_reward_claimed INTEGER NOT NULL DEFAULT 0")
    if "discord_reward_claimed" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN discord_reward_claimed INTEGER NOT NULL DEFAULT 0")
    if "instagram_reward_requested_at" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN instagram_reward_requested_at TEXT NOT NULL DEFAULT ''")
    if "discord_reward_requested_at" not in columns:
        connection.execute("ALTER TABLE user_profiles ADD COLUMN discord_reward_requested_at TEXT NOT NULL DEFAULT ''")


def ensure_league_format_columns(connection: sqlite3.Connection) -> None:
    season_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(league_seasons)").fetchall()
    }
    if "format" not in season_columns:
        connection.execute("ALTER TABLE league_seasons ADD COLUMN format TEXT")
    if "name" not in season_columns:
        connection.execute("ALTER TABLE league_seasons ADD COLUMN name TEXT NOT NULL DEFAULT ''")
    connection.execute("UPDATE league_seasons SET format = '5x5' WHERE game = 'cs2' AND (format IS NULL OR format = '')")
    connection.execute(
        """
        UPDATE league_seasons
        SET name = CASE
            WHEN game = 'cs2' THEN 'CS2 · ' || COALESCE(format, '5x5')
            ELSE game || ' · Сезон'
        END
        WHERE name = ''
        """
    )
    team_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(league_teams)").fetchall()
    }
    if "format" not in team_columns:
        connection.execute("ALTER TABLE league_teams ADD COLUMN format TEXT")
    connection.execute("UPDATE league_teams SET format = '5x5' WHERE game = 'cs2' AND (format IS NULL OR format = '')")
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_seasons_game_format_status
        ON league_seasons (game, format, status)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_teams_season_format
        ON league_teams (season_id, format)
        """
    )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_standings_season_team
        ON league_standings (season_id, team_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_standings_rank
        ON league_standings (season_id, rank ASC)
        """
    )


def ensure_league_member_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(league_team_members)").fetchall()
    }
    if "season_id" not in columns:
        connection.execute("ALTER TABLE league_team_members ADD COLUMN season_id INTEGER")
        connection.execute(
            """
            UPDATE league_team_members
            SET season_id = (
                SELECT season_id
                FROM league_teams
                WHERE league_teams.id = league_team_members.team_id
            )
            WHERE season_id IS NULL
            """
        )
    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_league_member_season
        ON league_team_members (user_id, season_id)
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_league_team_code
        ON league_teams (invite_token)
        """
    )


# ── FACEIT INTEGRATION ──

class FaceitUnavailable(Exception):
    """FACEIT could not be asked (blocked server, wrong key, timeout): we don't know if the nick exists."""


async def faceit_get_player(nickname: str) -> Optional[Dict]:
    """Player data if the nickname exists, None if FACEIT says it doesn't.

    Raises FaceitUnavailable when FACEIT doesn't give a real answer, e.g. its
    Cloudflare protection blocks the server ("Just a moment..." page, HTTP 403).
    """
    if not FACEIT_API_KEY:
        raise FaceitUnavailable("no API key")
    url = "https://open.faceit.com/data/v4/players"
    headers = {"Authorization": f"Bearer {FACEIT_API_KEY}", "Accept": "application/json"}
    try:
        async with aiohttp_client.ClientSession() as session:
            async with session.get(url, params={"nickname": nickname}, headers=headers,
                                   timeout=aiohttp_client.ClientTimeout(total=10)) as resp:
                is_json = "json" in (resp.headers.get("Content-Type") or "")
                if resp.status == 200 and is_json:
                    return await resp.json()
                if resp.status == 404 and is_json:
                    return None
                raise FaceitUnavailable(f"HTTP {resp.status} ({'json' if is_json else 'not json'})")
    except FaceitUnavailable:
        raise
    except Exception as error:
        raise FaceitUnavailable(repr(error)) from error


def previous_weekly_reset(now: Optional[datetime] = None) -> datetime:
    local_now = (now or datetime.now(timezone.utc)).astimezone(SNAPSHOT_TZ)
    candidate = datetime.combine(local_now.date(), WEEKLY_RESET_TIME, tzinfo=SNAPSHOT_TZ)
    days_since_reset_day = (local_now.weekday() - WEEKLY_RESET_WEEKDAY) % 7
    candidate -= timedelta(days=days_since_reset_day)
    if candidate > local_now:
        candidate -= timedelta(days=7)
    return candidate.astimezone(timezone.utc)


def closed_registration_week(now: Optional[datetime] = None) -> str:
    """Week key of the registration that closed last Sunday 23:59.
    Looks 12 hours back so a Monday 04:00 run (even if late) still lands in the closed week."""
    return utc_iso(previous_weekly_reset((now or datetime.now(timezone.utc)) - timedelta(hours=12)))


def next_bracket_generation(now: Optional[datetime] = None) -> datetime:
    """Next Monday 04:00 Warsaw time"""
    local_now = (now or datetime.now(timezone.utc)).astimezone(SNAPSHOT_TZ)
    days_until_monday = (0 - local_now.weekday()) % 7
    if days_until_monday == 0 and (local_now.hour > TOURNAMENT_BRACKET_HOUR or
       (local_now.hour == TOURNAMENT_BRACKET_HOUR and local_now.minute >= TOURNAMENT_BRACKET_MINUTE)):
        days_until_monday = 7
    target = datetime.combine(
        local_now.date() + timedelta(days=days_until_monday),
        time(TOURNAMENT_BRACKET_HOUR, TOURNAMENT_BRACKET_MINUTE),
        tzinfo=SNAPSHOT_TZ,
    )
    return target.astimezone(timezone.utc)


def ensure_weekly_period_start(connection: sqlite3.Connection) -> None:
    row = connection.execute("SELECT value FROM app_state WHERE key = 'weekly_period_start'").fetchone()
    if row:
        return
    connection.execute(
        "INSERT INTO app_state (key, value) VALUES ('weekly_period_start', ?)",
        (utc_iso(previous_weekly_reset()),),
    )


def ensure_default_league_seasons(connection: sqlite3.Connection) -> None:
    today = datetime.now(SNAPSHOT_TZ).date().isoformat()
    defaults = [
        ("cs2", "5x5", "CS2 · 5×5 · Регистрация"),
        ("cs2", "2x2", "CS2 · 2×2 · Регистрация"),
    ]
    for game, league_format, name in defaults:
        row = connection.execute(
            """
            SELECT id FROM league_seasons
            WHERE game = ?
              AND (format IS ? OR format = ?)
              AND status IN ('registration', 'active')
            LIMIT 1
            """,
            (game, league_format, league_format),
        ).fetchone()
        if row:
            continue
        connection.execute(
            """
            INSERT INTO league_seasons (game, format, name, start_date, end_date, status, winner_team_id)
            VALUES (?, ?, ?, ?, '', 'registration', NULL)
            """,
            (game, league_format, name, today),
        )


def weekly_period_start() -> str:
    """Start of the current tournament week (last Sunday 23:59, Europe/Warsaw).
    Computed from the calendar: it used to be advanced by the removed invite-rating job."""
    return utc_iso(previous_weekly_reset())


def normalize_club_login(value: object) -> str:
    login = str(value or "").strip()
    login = " ".join(login.split())
    if len(login) > 40:
        raise web.HTTPBadRequest(reason="Логин слишком длинный")
    return login


def save_club_login(user_id: int, club_login: str) -> None:
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO user_profiles (user_id, club_login, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                club_login = excluded.club_login,
                updated_at = excluded.updated_at
            """,
            (user_id, club_login, utc_now()),
        )
        connection.commit()


def club_login_for_user(user_id: int) -> str:
    with closing(db()) as connection:
        row = connection.execute(
            "SELECT club_login FROM user_profiles WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return str(row["club_login"]) if row else ""


def save_user_lang(tg_id: int, lang: str, manual: bool) -> None:
    """Remember a user's chat language. An automatic guess never replaces a manual choice."""
    if lang not in LANGS or not tg_id:
        return
    with closing(db()) as connection:
        connection.execute(
            """
            INSERT INTO user_lang (tg_id, lang, manual, updated_at) VALUES (?, ?, ?, ?)
            ON CONFLICT(tg_id) DO UPDATE SET lang = excluded.lang, manual = excluded.manual, updated_at = excluded.updated_at
            WHERE excluded.manual = 1 OR user_lang.manual = 0
            """,
            (int(tg_id), lang, 1 if manual else 0, utc_now()),
        )
        connection.commit()


def stored_user_lang(tg_id: int) -> str:
    with closing(db()) as connection:
        row = connection.execute("SELECT lang FROM user_lang WHERE tg_id = ?", (int(tg_id),)).fetchone()
    return str(row["lang"]) if row and row["lang"] in LANGS else ""


def default_chat_lang(info: Optional[Dict[str, object]] = None) -> str:
    """Language for group chats and for people whose language is unknown (club_info.json → "chat_lang")."""
    value = str((info if info is not None else load_club_info()).get("chat_lang") or "").strip().lower()
    return value if value in LANGS else "ru"


def lang_for_user(tg_id: int, language_code: Optional[str] = None) -> str:
    """Saved choice → Telegram language → club default."""
    saved = stored_user_lang(tg_id) if tg_id else ""
    if saved:
        return saved
    if language_code:
        lang = lang_from_code(language_code)
        save_user_lang(tg_id, lang, manual=False)
        return lang
    return default_chat_lang()


def lang_for_update(update: Update) -> str:
    user = update.effective_user
    if not user:
        return default_chat_lang()
    return lang_for_user(user.id, user.language_code)


def month_key(offset_months: int = 0) -> str:
    local_now = datetime.now(timezone.utc).astimezone(SNAPSHOT_TZ)
    year = local_now.year
    month = local_now.month + offset_months
    while month < 1:
        month += 12
        year -= 1
    while month > 12:
        month -= 12
        year += 1
    return f"{year:04d}-{month:02d}"


def normalize_league_game(value: object) -> str:
    game = str(value or "").strip().lower()
    if game not in LEAGUE_GAMES:
        raise web.HTTPBadRequest(reason="Выберите дисциплину CS2")
    return game


def normalize_league_format(value: object, game: str) -> Optional[str]:
    league_format = str(value or "").strip().lower().replace("×", "x")
    if not league_format:
        raise web.HTTPBadRequest(reason="Выберите формат CS2")
    if league_format not in LEAGUE_FORMATS:
        raise web.HTTPBadRequest(reason="Неверный формат CS2")
    return league_format


def league_format_title(value: Optional[str]) -> str:
    return LEAGUE_FORMATS.get(value, {}).get("title", value)


def league_team_limit(row: sqlite3.Row) -> int:
    return int(LEAGUE_FORMATS.get(str(row["format"] or "5x5"), LEAGUE_FORMATS["5x5"])["max"])


def normalize_league_name(value: object, label: str = "Название") -> str:
    name = " ".join(str(value or "").strip().split())
    if len(name) < 2:
        raise web.HTTPBadRequest(reason=f"{label} слишком короткое")
    if len(name) > 40:
        raise web.HTTPBadRequest(reason=f"{label} слишком длинное")
    return name


def normalize_league_invite_code(value: object) -> str:
    clean = re.sub(r"[^A-Z0-9]", "", str(value or "").upper())
    if clean.startswith("HL"):
        clean = clean[2:]
    if len(clean) != 6:
        raise ValueError("invalid_code")
    return f"HL-{clean}"


def league_error(error: str, message: str, status: int) -> web.Response:
    return web.json_response({"ok": False, "error": error, "message": message}, status=status)


def league_invite_token(connection: sqlite3.Connection) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(30):
        token = "HL-" + "".join(random.choice(alphabet) for _ in range(6))
        row = connection.execute("SELECT id FROM league_teams WHERE invite_token = ?", (token,)).fetchone()
        if not row:
            return token
    raise web.HTTPInternalServerError(reason="Не удалось создать invite token")


def is_league_admin(connection: sqlite3.Connection, tg_id: int) -> bool:
    if tg_id in LEAGUE_ADMIN_IDS:
        return True
    row = connection.execute("SELECT role FROM league_users WHERE tg_id = ?", (tg_id,)).fetchone()
    return bool(row and str(row["role"]) == "admin")


def ensure_league_user(connection: sqlite3.Connection, user: Dict[str, object]) -> sqlite3.Row:
    tg_id = int(user["id"])
    username = str(user.get("username") or "")
    existing = connection.execute("SELECT * FROM league_users WHERE tg_id = ?", (tg_id,)).fetchone()
    if existing:
        role = "admin" if tg_id in LEAGUE_ADMIN_IDS else str(existing["role"] or "player")
        connection.execute(
            "UPDATE league_users SET username = ?, role = ? WHERE tg_id = ?",
            (username, role, tg_id),
        )
    else:
        role = "admin" if tg_id in LEAGUE_ADMIN_IDS else "player"
        connection.execute(
            """
            INSERT INTO league_users (tg_id, username, role, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (tg_id, username, role, utc_now()),
        )
    return connection.execute("SELECT * FROM league_users WHERE tg_id = ?", (tg_id,)).fetchone()


def league_seasons(connection: sqlite3.Connection) -> List[sqlite3.Row]:
    ensure_default_league_seasons(connection)
    return connection.execute(
        "SELECT * FROM league_seasons WHERE game = 'cs2' ORDER BY status = 'active' DESC, status = 'registration' DESC, id DESC"
    ).fetchall()


def league_season_for_game(connection: sqlite3.Connection, game: str, league_format: Optional[str] = None) -> sqlite3.Row:
    ensure_default_league_seasons(connection)
    row = connection.execute(
        """
        SELECT * FROM league_seasons
        WHERE game = ?
          AND (format IS ? OR format = ?)
          AND status IN ('registration', 'active')
        ORDER BY status = 'active' DESC, id DESC
        LIMIT 1
        """,
        (game, league_format, league_format),
    ).fetchone()
    if not row:
        if game == "cs2" and league_format:
            raise web.HTTPBadRequest(reason=f"Сейчас регистрация на {league_format_title(league_format)} закрыта")
        raise web.HTTPBadRequest(reason="Для этой дисциплины нет активного сезона")
    return row


def league_user_team(connection: sqlite3.Connection, league_user_id: int, season_id: int) -> Optional[sqlite3.Row]:
    return connection.execute(
        """
        SELECT teams.*
        FROM league_team_members members
        JOIN league_teams teams ON teams.id = members.team_id
        WHERE members.user_id = ? AND teams.season_id = ?
        LIMIT 1
        """,
        (league_user_id, season_id),
    ).fetchone()


def team_week_entry(connection: sqlite3.Connection, team_id: int) -> str:
    """Team's place in the weekly tournament: '' (not entered), 'registered' (this week's sign-up),
    'active' (playing in a running bracket) or 'reserve'."""
    query = """
        SELECT r.status, t.status AS tournament_status FROM tournament_registrations r
        JOIN tournaments t ON t.id = r.tournament_id
        WHERE r.team_id = ? AND t.week_start = ?
        ORDER BY r.registered_at DESC LIMIT 1
    """
    row = connection.execute(query, (team_id, weekly_period_start())).fetchone()
    if row:
        return str(row["status"])
    # Bracket made on Monday belongs to last week's sign-up; show it while it is being played.
    row = connection.execute(query, (team_id, closed_registration_week())).fetchone()
    if row and str(row["tournament_status"]) == "active" and str(row["status"]) == "active":
        return "active"
    return ""


def serialize_league_team(connection: sqlite3.Connection, row: sqlite3.Row) -> Dict[str, object]:
    captain = connection.execute("SELECT * FROM league_users WHERE id = ?", (int(row["captain_id"]),)).fetchone()
    members = connection.execute(
        """
        SELECT users.*
        FROM league_team_members members
        JOIN league_users users ON users.id = members.user_id
        WHERE members.team_id = ?
        ORDER BY members.joined_at ASC
        """,
        (int(row["id"]),),
    ).fetchall()
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "game": row["game"],
        "gameTitle": LEAGUE_GAMES.get(str(row["game"]), str(row["game"]).upper()),
        "format": row["format"],
        "formatTitle": league_format_title(row["format"]),
        "captainId": int(row["captain_id"]),
        "captainName": f"@{captain['username']}" if captain and captain["username"] else str(captain["tg_id"]) if captain else "",
        "seasonId": int(row["season_id"]),
        "status": row["status"],
        "inviteToken": row["invite_token"],
        "logoUrl": team_logo_url(row),
        "weekEntry": team_week_entry(connection, int(row["id"])),
        "maxMembers": league_team_limit(row),
        "members": [
            {
                "id": int(member["id"]),
                "tgId": int(member["tg_id"]),
                "username": member["username"],
                "nick": member["game_nick_cs2"],
                "faceitNick": member["faceit_nickname"],
            }
            for member in members
        ],
    }


def league_team_rows(connection: sqlite3.Connection, season_id: Optional[int] = None) -> List[sqlite3.Row]:
    if season_id:
        return connection.execute(
            "SELECT * FROM league_teams WHERE season_id = ? AND game = 'cs2' ORDER BY status = 'pending' DESC, created_at DESC",
            (season_id,),
        ).fetchall()
    return connection.execute(
        "SELECT * FROM league_teams WHERE game = 'cs2' ORDER BY status = 'pending' DESC, created_at DESC"
    ).fetchall()


def league_standings(connection: sqlite3.Connection, season_id: int, league_user_id: Optional[int] = None) -> List[Dict[str, object]]:
    teams = connection.execute(
        "SELECT * FROM league_teams WHERE season_id = ? AND status = 'active' ORDER BY created_at ASC",
        (season_id,),
    ).fetchall()
    current_team = league_user_team(connection, league_user_id, season_id) if league_user_id else None
    current_team_id = int(current_team["id"]) if current_team else 0
    result = []
    for team in teams:
        team_id = int(team["id"])
        matches = connection.execute(
            """
            SELECT * FROM league_matches
            WHERE season_id = ? AND status = 'played' AND (team1_id = ? OR team2_id = ?)
            """,
            (season_id, team_id, team_id),
        ).fetchall()
        wins = 0
        losses = 0
        for match in matches:
            if int(match["winner_id"] or 0) == team_id:
                wins += 1
            else:
                losses += 1
        points = wins * 3
        result.append(
            {
                "teamId": team_id,
                "name": team["name"],
                "logoUrl": team_logo_url(team),
                "played": len(matches),
                "wins": wins,
                "losses": losses,
                "points": points,
                "trend": "new" if not matches else "0",
                "isCurrentUserTeam": team_id == current_team_id,
            }
        )
    result.sort(key=lambda item: (-int(item["points"]), -int(item["wins"]), str(item["name"])))
    for index, item in enumerate(result, start=1):
        item["place"] = index
    return result


def league_standing_tabs(connection: sqlite3.Connection, league_user_id: int) -> List[Dict[str, object]]:
    tabs = [
        ("cs2-5x5", "CS2 5×5", "cs2", "5x5"),
        ("cs2-2x2", "CS2 2×2", "cs2", "2x2"),
    ]
    result = []
    for key, title, game, league_format in tabs:
        season = connection.execute(
            """
            SELECT *
            FROM league_seasons
            WHERE game = ?
              AND (format IS ? OR format = ?)
              AND status IN ('registration', 'active', 'finished')
            ORDER BY status = 'active' DESC, status = 'registration' DESC, id DESC
            LIMIT 1
            """,
            (game, league_format, league_format),
        ).fetchone()
        if not season:
            result.append({"key": key, "title": title, "season": None, "standings": []})
            continue
        teams_registered = connection.execute(
            "SELECT COUNT(*) AS total FROM league_teams WHERE season_id = ? AND status = 'active'",
            (int(season["id"]),),
        ).fetchone()["total"]
        result.append(
            {
                "key": key,
                "title": title,
                "season": {
                    "id": int(season["id"]),
                    "game": season["game"],
                    "gameTitle": LEAGUE_GAMES.get(str(season["game"]), str(season["game"]).upper()),
                    "format": season["format"],
                    "formatTitle": league_format_title(season["format"]),
                    "name": season["name"],
                    "startDate": season["start_date"],
                    "endDate": season["end_date"],
                    "status": season["status"],
                    "teamsRegistered": int(teams_registered or 0),
                },
                "standings": league_standings(connection, int(season["id"]), league_user_id),
            }
        )
    return result


def serialize_league(connection: sqlite3.Connection, user: Dict[str, object]) -> Dict[str, object]:
    league_user = ensure_league_user(connection, user)
    tg_id = int(user["id"])
    seasons = league_seasons(connection)
    selected = seasons[0] if seasons else None
    my_teams = []
    for season in seasons:
        team = league_user_team(connection, int(league_user["id"]), int(season["id"]))
        if team:
            my_teams.append(serialize_league_team(connection, team))
    teams = [serialize_league_team(connection, row) for row in league_team_rows(connection)]
    pending = [team for team in teams if team["status"] == "pending"]
    standing_tabs = league_standing_tabs(connection, int(league_user["id"]))
    preferred_key = "cs2-5x5"
    if my_teams:
        first_team = my_teams[0]
        preferred_key = f"cs2-{first_team.get('format') or '5x5'}"
    return {
        "user": {
            "id": int(league_user["id"]),
            "tgId": int(league_user["tg_id"]),
            "username": league_user["username"],
            "role": "admin" if is_league_admin(connection, tg_id) else league_user["role"],
            "xp": int(league_user["xp"]),
            "gameNickCs2": league_user["game_nick_cs2"],
            "faceitNickname": league_user["faceit_nickname"],
            "isAdmin": is_league_admin(connection, tg_id),
            "faceitHubUrl": FACEIT_HUB_URL,
        },
        "seasons": [
            {
                "id": int(season["id"]),
                "game": season["game"],
                "gameTitle": LEAGUE_GAMES.get(str(season["game"]), str(season["game"]).upper()),
                "format": season["format"],
                "formatTitle": league_format_title(season["format"]),
                "name": season["name"],
                "startDate": season["start_date"],
                "endDate": season["end_date"],
                "status": season["status"],
            }
            for season in seasons
        ],
        "selectedSeasonId": int(selected["id"]) if selected else None,
        "myTeams": my_teams,
        "teams": teams,
        "pendingTeams": pending,
        "standings": league_standings(connection, int(selected["id"]), int(league_user["id"])) if selected else [],
        "standingTabs": standing_tabs,
        "defaultStandingTab": preferred_key,
        "games": [{"key": key, "title": title} for key, title in LEAGUE_GAMES.items()],
    }


# ── TOURNAMENT LOGIC ──

def get_or_create_tournament(connection: sqlite3.Connection, season_id: int, fmt: str) -> sqlite3.Row:
    week_start = weekly_period_start()
    row = connection.execute(
        "SELECT * FROM tournaments WHERE season_id = ? AND format = ? AND week_start = ? AND status IN ('registration','active')",
        (season_id, fmt, week_start),
    ).fetchone()
    if row:
        return row
    connection.execute(
        "INSERT INTO tournaments (season_id, format, status, week_start, created_at) VALUES (?, ?, 'registration', ?, ?)",
        (season_id, fmt, week_start, utc_now()),
    )
    connection.commit()
    return connection.execute(
        "SELECT * FROM tournaments WHERE season_id = ? AND format = ? AND week_start = ?",
        (season_id, fmt, week_start),
    ).fetchone()


def register_team_for_tournament(connection: sqlite3.Connection, tournament_id: int, team_id: int) -> None:
    count = int(connection.execute(
        "SELECT COUNT(*) AS c FROM tournament_registrations WHERE tournament_id = ?",
        (tournament_id,),
    ).fetchone()["c"])
    connection.execute(
        """
        INSERT INTO tournament_registrations (tournament_id, team_id, registered_at, priority, status)
        VALUES (?, ?, ?, ?, 'registered')
        ON CONFLICT(tournament_id, team_id) DO NOTHING
        """,
        (tournament_id, team_id, utc_now(), count + 1),
    )


def bracket_size_for_count(count: int) -> int:
    for size in VALID_BRACKET_SIZES:
        if count <= size:
            return size
    return VALID_BRACKET_SIZES[-1]


def _spread_byes(team_ids: List[Optional[int]], size: int) -> List[Optional[int]]:
    """First-round slots: every empty slot faces a team (no empty-vs-empty match), and the
    bye matches are spread out — odd matches first, then even — so two bye teams don't
    land in the same next-round match while there are teams that still have to play."""
    pairs = size // 2
    byes = size - len(team_ids)
    order = list(range(0, pairs, 2)) + list(range(1, pairs, 2))
    bye_matches = set(order[:byes])
    slots: List[Optional[int]] = []
    teams = iter(team_ids)
    for i in range(pairs):
        if i in bye_matches:
            slots += [next(teams, None), None]
        else:
            slots += [next(teams, None), next(teams, None)]
    return slots


def generate_bracket(connection: sqlite3.Connection, tournament_id: int) -> Dict[str, object]:
    regs = connection.execute(
        "SELECT * FROM tournament_registrations WHERE tournament_id = ? AND status = 'registered' ORDER BY priority ASC",
        (tournament_id,),
    ).fetchall()
    if not regs:
        return {"ok": False, "message": "Нет зарегистрированных команд"}
    count = len(regs)
    size = bracket_size_for_count(count)
    participating = [dict(r) for r in regs[:size]]
    reserve = [dict(r) for r in regs[size:]]
    for reg in reserve:
        connection.execute(
            "UPDATE tournament_registrations SET status = 'reserve' WHERE id = ?",
            (reg["id"],),
        )
    for reg in participating:
        connection.execute(
            "UPDATE tournament_registrations SET status = 'active' WHERE id = ?",
            (reg["id"],),
        )
    team_ids = [reg["team_id"] for reg in participating]
    random.shuffle(team_ids)
    team_ids = _spread_byes(team_ids, size)
    num_rounds = size.bit_length() - 1
    match_num = 1
    now = utc_now()
    for i in range(0, len(team_ids), 2):
        t1 = team_ids[i]
        t2 = team_ids[i + 1] if i + 1 < len(team_ids) else None
        if t1 is None and t2 is None:
            continue
        winner = None
        status = "pending"
        if t1 is None:
            winner = t2
            status = "bye"
        elif t2 is None:
            winner = t1
            status = "bye"
        connection.execute(
            """
            INSERT INTO tournament_bracket_matches
                (tournament_id, round, match_number, team1_id, team2_id, winner_id, status, created_at)
            VALUES (?, 1, ?, ?, ?, ?, ?, ?)
            """,
            (tournament_id, match_num, t1, t2, winner, status, now),
        )
        match_num += 1
    for rnd in range(2, num_rounds + 1):
        matches_in_round = size // (2 ** rnd)
        for mn in range(1, matches_in_round + 1):
            connection.execute(
                """
                INSERT INTO tournament_bracket_matches
                    (tournament_id, round, match_number, status, created_at)
                VALUES (?, ?, ?, 'pending', ?)
                """,
                (tournament_id, rnd, mn, now),
            )
    # Third-place match: final round, match 2 (semi-final losers).
    connection.execute(
        """
        INSERT INTO tournament_bracket_matches
            (tournament_id, round, match_number, status, created_at)
        VALUES (?, ?, 2, 'pending', ?)
        """,
        (tournament_id, num_rounds, now),
    )
    # Teams with a bye go straight to the next round.
    for bye in connection.execute(
        "SELECT id FROM tournament_bracket_matches WHERE tournament_id = ? AND round = 1 AND status = 'bye' ORDER BY match_number",
        (tournament_id,),
    ).fetchall():
        advance_winner(connection, tournament_id, int(bye["id"]))
    connection.execute(
        "UPDATE tournaments SET status = 'active', bracket_generated_at = ? WHERE id = ?",
        (now, tournament_id),
    )
    return {
        "ok": True,
        "size": size,
        "participating": len(participating),
        "reserve": len(reserve),
        "rounds": num_rounds,
    }


def _team_brief(connection: sqlite3.Connection, team_id: Optional[int]) -> Optional[Dict]:
    if not team_id:
        return None
    row = connection.execute("SELECT id, name, format, logo_version FROM league_teams WHERE id = ?", (team_id,)).fetchone()
    if not row:
        return None
    return {"id": int(row["id"]), "name": row["name"], "format": row["format"], "logoUrl": team_logo_url(row)}


def _bracket_match(connection: sqlite3.Connection, tournament_id: int, rnd: int, num: int) -> Optional[sqlite3.Row]:
    return connection.execute(
        "SELECT * FROM tournament_bracket_matches WHERE tournament_id = ? AND round = ? AND match_number = ?",
        (tournament_id, rnd, num),
    ).fetchone()


def _finish_if_decided(connection: sqlite3.Connection, tournament_id: int, final_round: int) -> None:
    final = _bracket_match(connection, tournament_id, final_round, 1)
    third = _bracket_match(connection, tournament_id, final_round, 2)
    if not final or not final["winner_id"]:
        return
    if third and str(third["status"]) not in {"played", "bye"}:
        return
    connection.execute(
        "UPDATE tournaments SET winner_team_id = ?, status = 'finished' WHERE id = ?",
        (final["winner_id"], tournament_id),
    )


def _send_loser_to_third_place(connection: sqlite3.Connection, tournament_id: int, semi: sqlite3.Row, final_round: int) -> None:
    """Semi-final loser goes to the third-place match (semi 1 → slot 1, semi 2 → slot 2).
    If a semi-final was a bye there is no loser: the other loser takes third place without a game."""
    third = _bracket_match(connection, tournament_id, final_round, 2)
    if not third:
        return
    winner = semi["winner_id"]
    loser = semi["team2_id"] if winner == semi["team1_id"] else semi["team1_id"]
    column = "team1_id" if int(semi["match_number"]) % 2 == 1 else "team2_id"
    if loser:
        connection.execute(f"UPDATE tournament_bracket_matches SET {column} = ? WHERE id = ?", (loser, int(third["id"])))
    semis = connection.execute(
        "SELECT * FROM tournament_bracket_matches WHERE tournament_id = ? AND round = ?",
        (tournament_id, final_round - 1),
    ).fetchall()
    if all(s["winner_id"] for s in semis):
        third = _bracket_match(connection, tournament_id, final_round, 2)
        teams = [x for x in (third["team1_id"], third["team2_id"]) if x]
        if len(teams) < 2:
            connection.execute(
                "UPDATE tournament_bracket_matches SET status = 'bye', winner_id = ? WHERE id = ?",
                (teams[0] if teams else None, int(third["id"])),
            )
            _finish_if_decided(connection, tournament_id, final_round)


def advance_winner(connection: sqlite3.Connection, tournament_id: int, match_id: int) -> None:
    match = connection.execute(
        "SELECT * FROM tournament_bracket_matches WHERE id = ?", (match_id,)
    ).fetchone()
    if not match or not match["winner_id"]:
        return
    current_round = int(match["round"])
    current_num = int(match["match_number"])
    final_round = int(connection.execute(
        "SELECT MAX(round) AS r FROM tournament_bracket_matches WHERE tournament_id = ?", (tournament_id,)
    ).fetchone()["r"])
    if current_round == final_round:
        # Match 1 is the final, match 2 the third-place match: finish when both are decided.
        _finish_if_decided(connection, tournament_id, final_round)
        return
    if current_round == final_round - 1:
        _send_loser_to_third_place(connection, tournament_id, match, final_round)
    next_round = current_round + 1
    next_match_num = (current_num + 1) // 2
    next_match = connection.execute(
        "SELECT * FROM tournament_bracket_matches WHERE tournament_id = ? AND round = ? AND match_number = ?",
        (tournament_id, next_round, next_match_num),
    ).fetchone()
    if not next_match:
        connection.execute(
            "UPDATE tournaments SET winner_team_id = ?, status = 'finished' WHERE id = ?",
            (match["winner_id"], tournament_id),
        )
        return
    if current_num % 2 == 1:
        connection.execute(
            "UPDATE tournament_bracket_matches SET team1_id = ? WHERE id = ?",
            (match["winner_id"], int(next_match["id"])),
        )
    else:
        connection.execute(
            "UPDATE tournament_bracket_matches SET team2_id = ? WHERE id = ?",
            (match["winner_id"], int(next_match["id"])),
        )


def serialize_bracket(connection: sqlite3.Connection, tournament_id: int) -> Dict[str, object]:
    tournament = connection.execute(
        "SELECT * FROM tournaments WHERE id = ?", (tournament_id,)
    ).fetchone()
    if not tournament:
        return {}
    matches = connection.execute(
        "SELECT * FROM tournament_bracket_matches WHERE tournament_id = ? ORDER BY round ASC, match_number ASC",
        (tournament_id,),
    ).fetchall()
    rounds: Dict[int, List] = {}
    for match in matches:
        rnd = int(match["round"])
        if rnd not in rounds:
            rounds[rnd] = []
        rounds[rnd].append({
            "id": int(match["id"]),
            "round": rnd,
            "matchNumber": int(match["match_number"]),
            "team1": _team_brief(connection, match["team1_id"]),
            "team2": _team_brief(connection, match["team2_id"]),
            "winner": _team_brief(connection, match["winner_id"]),
            "score1": match["score1"],
            "score2": match["score2"],
            "status": match["status"],
            "scheduledAt": match["scheduled_at"],
            "faceitMatchUrl": match["faceit_match_url"] or "",
            "reportedTeamIds": [
                int(r["team_id"])
                for r in connection.execute(
                    "SELECT team_id FROM tournament_match_reports WHERE match_id = ?", (int(match["id"]),)
                ).fetchall()
            ],
        })
    total = len(matches)
    played = sum(1 for m in matches if str(m["status"]) in {"played", "bye"})
    return {
        "tournamentId": int(tournament["id"]),
        "format": tournament["format"],
        "status": tournament["status"],
        "weekStart": tournament["week_start"],
        "bracketGeneratedAt": tournament["bracket_generated_at"],
        "rounds": rounds,
        "totalMatches": total,
        "playedMatches": played,
        "winnerId": tournament["winner_team_id"],
    }


async def whats_new(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(t("whats_new", lang_for_update(update)))


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(t("help", lang_for_update(update)))


async def chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_chat or not update.message:
        return
    await update.message.reply_text(t("chat_id", lang_for_update(update), id=update.effective_chat.id))


async def app_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    lang = lang_for_update(update)
    if not WEBAPP_URL:
        await update.message.reply_text(t("app_no_url", lang))
        return
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton(t("app_open_btn", lang), web_app=WebAppInfo(WEBAPP_URL))]]
    )
    await update.message.reply_text(t("app_open_text", lang), reply_markup=keyboard)


LANG_BUTTONS = (("pl", "🇵🇱 Polski"), ("ru", "🇷🇺 Русский"), ("en", "🇬🇧 English"))


def lang_keyboard(current: str) -> InlineKeyboardMarkup:
    row = [
        InlineKeyboardButton(("✓ " if code == current else "") + label, callback_data=f"lang:{code}")
        for code, label in LANG_BUTTONS
    ]
    return InlineKeyboardMarkup([row, [InlineKeyboardButton(t("btn_back", current), callback_data="club:menu")]])


async def lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    lang = lang_for_update(update)
    await update.message.reply_text(t("lang_choose", lang), reply_markup=lang_keyboard(lang))


async def lang_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data or not query.from_user:
        return
    lang = query.data.split(":", 1)[1]
    if lang not in LANGS:
        await query.answer()
        return
    save_user_lang(query.from_user.id, lang, manual=True)
    await query.answer(t("lang_saved", lang))
    # Show the main menu again, already in the new language.
    text, keyboard = club_section("menu", load_club_info(), lang)
    try:
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard, disable_web_page_preview=True)
    except BadRequest as error:
        if "not modified" not in str(error).lower():
            raise


# ── CLUB MENU (/start) ──────────────────────────────────────────────

def load_club_info() -> Dict[str, object]:
    """Read club_info.json on every call so price edits apply without a restart."""
    try:
        with CLUB_INFO_PATH.open(encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        logging.exception("Failed to read club info from %s", CLUB_INFO_PATH)
        return {}


def _text(value: object) -> str:
    return str(value or "").strip()


def _items(info: Dict[str, object], key: str) -> List[Dict[str, object]]:
    raw = info.get(key)
    if not isinstance(raw, list):
        return []
    return [item for item in raw if isinstance(item, dict) and _text(item.get("title"))]


def _club_i18n(info: Dict[str, object]) -> Dict[str, object]:
    raw = info.get("i18n")
    return raw if isinstance(raw, dict) else {}


def _tr(info: Dict[str, object], value: object, lang: str) -> str:
    """A club text from club_info.json in the chat language (Russian if no translation)."""
    return club_phrase(_text(value), lang, _club_i18n(info))


def _price_line(item: Dict[str, object], info: Dict[str, object], lang: str) -> str:
    title = html.escape(_tr(info, item.get("title"), lang))
    price = _tr(info, item.get("price"), lang)
    unit = _tr(info, item.get("unit"), lang)
    note = _tr(info, item.get("note"), lang)
    if price:
        value = f"<b>{html.escape(price)}</b>" + (f" / {html.escape(unit)}" if unit else "")
    else:
        value = t("price_ask", lang)
    line = f"• {title} — {value}"
    if note:
        line += f"\n   <i>{html.escape(note)}</i>"
    return line


def webapp_url_for(view: str = "") -> str:
    if not WEBAPP_URL or not view:
        return WEBAPP_URL
    separator = "&" if "?" in WEBAPP_URL else "?"
    return f"{WEBAPP_URL}{separator}view={view}"


def club_welcome_text(info: Dict[str, object], lang: str) -> str:
    name = html.escape(_text(info.get("name")) or "HardPoint")
    tagline = html.escape(_tr(info, info.get("tagline"), lang))
    lines = [t("welcome_title", lang, name=name)]
    if tagline:
        lines.append(tagline)
    lines.append("")
    lines.append(t("welcome_text", lang))
    return "\n".join(lines)


def _active_promos(info: Dict[str, object]) -> List[str]:
    today = datetime.now(SNAPSHOT_TZ).date().isoformat()
    result: List[str] = []
    for promo in info.get("promos", []) or []:
        if isinstance(promo, dict):
            text, until = _text(promo.get("text")), _text(promo.get("until"))
            if until and until < today:
                continue  # expired: hide automatically
        else:
            text = _text(promo)
        if text:
            result.append(text)
    return result


def club_prices_text(info: Dict[str, object], lang: str) -> str:
    sections: List[str] = []
    promos = _active_promos(info)
    if promos:
        sections.append(t("promos_title", lang) + "\n" + "\n".join(f"• {html.escape(_tr(info, p, lang))}" for p in promos))
    for section in info.get("price_sections", []) or []:
        if not isinstance(section, dict):
            continue
        items = _items(section, "items")
        if not items:
            continue
        header = f"<b>{html.escape(_tr(info, section.get('title'), lang))}</b>"
        note = _tr(info, section.get("note"), lang)
        if note:
            header += f" <i>({html.escape(note)})</i>"
        sections.append(header + "\n" + "\n".join(_price_line(item, info, lang) for item in items))
    if not any(isinstance(x, dict) and _items(x, "items") for x in info.get("price_sections", []) or []):
        sections.append(t("prices_soon", lang))
    return t("prices_title", lang) + "\n\n" + "\n\n".join(sections)


def club_hours_text(info: Dict[str, object], lang: str) -> str:
    lines = [t("hours_title", lang)]
    hours = [h for h in info.get("hours", []) or [] if isinstance(h, dict) and _text(h.get("days")) and _text(h.get("time"))]
    if hours:
        lines += [f"• {html.escape(_tr(info, h['days'], lang))}: <b>{html.escape(_text(h['time']))}</b>" for h in hours]
    else:
        lines.append(t("hours_soon", lang))
    note = _tr(info, info.get("hours_note"), lang)
    if note:
        lines.append(f"<i>{html.escape(note)}</i>")
    address = _text(info.get("address"))
    phone = _text(info.get("phone"))
    if address or phone:
        lines.append("")
        lines.append(t("find_us", lang))
        if address:
            lines.append(html.escape(address))
        if phone:
            lines.append(f"☎️ {html.escape(phone)}")
    return "\n".join(lines)


def club_series_text(info: Dict[str, object], lang: str) -> str:
    body = html.escape(_tr(info, info.get("series_text"), lang) or t("series_default", lang))
    return f"🏆 <b>HardPoint Series</b>\n\n{body}"


def _webapp_button(label: str, view: str = "") -> Optional[InlineKeyboardButton]:
    url = webapp_url_for(view)
    return InlineKeyboardButton(label, web_app=WebAppInfo(url)) if url else None


def _back_row(lang: str) -> List[InlineKeyboardButton]:
    return [InlineKeyboardButton(t("btn_back", lang), callback_data="club:menu")]


def club_menu_keyboard(info: Dict[str, object], lang: str) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(t("btn_prices", lang), callback_data="club:prices"),
            InlineKeyboardButton(t("btn_hours", lang), callback_data="club:hours"),
        ],
        [InlineKeyboardButton(t("btn_series", lang), callback_data="club:series")],
    ]
    booking = _text(info.get("booking_url"))
    if booking:
        rows.append([InlineKeyboardButton(t("btn_book", lang), url=booking)])
    app_button = _webapp_button(t("btn_app", lang))
    if app_button:
        rows.append([app_button])
    rows.append([InlineKeyboardButton(t("btn_lang", lang), callback_data="club:lang")])
    return InlineKeyboardMarkup(rows)


def club_section(section: str, info: Dict[str, object], lang: str) -> tuple:
    if section == "lang":
        return t("lang_choose", lang), lang_keyboard(lang)
    if section == "prices":
        rows: List[List[InlineKeyboardButton]] = []
        booking = _text(info.get("booking_url"))
        if booking:
            rows.append([InlineKeyboardButton(t("btn_book", lang), url=booking)])
        rows.append([InlineKeyboardButton(t("btn_hours", lang), callback_data="club:hours")])
        app_button = _webapp_button(t("btn_app_prices", lang), "club")
        if app_button:
            rows.append([app_button])
        rows.append(_back_row(lang))
        return club_prices_text(info, lang), InlineKeyboardMarkup(rows)
    if section == "hours":
        rows = []
        map_url = _text(info.get("map_url"))
        if map_url:
            rows.append([InlineKeyboardButton(t("btn_map", lang), url=map_url)])
        socials = []
        if _text(info.get("instagram")):
            socials.append(InlineKeyboardButton("Instagram", url=_text(info.get("instagram"))))
        if _text(info.get("discord")):
            socials.append(InlineKeyboardButton("Discord", url=_text(info.get("discord"))))
        if _text(info.get("website")):
            socials.append(InlineKeyboardButton(t("btn_site", lang), url=_text(info.get("website"))))
        if socials:
            rows.append(socials)
        rows.append([InlineKeyboardButton(t("btn_prices", lang), callback_data="club:prices")])
        rows.append(_back_row(lang))
        return club_hours_text(info, lang), InlineKeyboardMarkup(rows)
    if section == "series":
        rows = []
        for key, view in (("btn_team", "series"), ("btn_live", "live")):
            button = _webapp_button(t(key, lang), view)
            if button:
                rows.append([button])
        if FACEIT_HUB_URL:
            rows.append([InlineKeyboardButton("FACEIT Hub", url=FACEIT_HUB_URL)])
        rows.append(_back_row(lang))
        return club_series_text(info, lang), InlineKeyboardMarkup(rows)
    return club_welcome_text(info, lang), club_menu_keyboard(info, lang)


def _hours_range(value: str) -> Optional[tuple]:
    found = re.findall(r"(\d{1,2}):(\d{2})", value)
    if len(found) != 2:
        return None
    start = int(found[0][0]) * 60 + int(found[0][1])
    end = int(found[1][0]) * 60 + int(found[1][1])
    if end <= start:
        end += 24 * 60  # closes after midnight
    return start, end


def _fmt_minutes(value: int) -> str:
    value %= 24 * 60
    return f"{value // 60:02d}:{value % 60:02d}"


def club_open_status(info: Dict[str, object], now: Optional[datetime] = None) -> Dict[str, object]:
    """Is the club open right now, and what are today's hours (Europe/Warsaw)."""
    now = now or datetime.now(SNAPSHOT_TZ)
    by_day: Dict[int, Dict[str, object]] = {}
    for entry in info.get("hours", []) or []:
        if not isinstance(entry, dict):
            continue
        rng = _hours_range(_text(entry.get("time")))
        if not rng:
            continue
        for day in entry.get("weekdays", []) or []:
            if isinstance(day, int) and 1 <= day <= 7:
                by_day[day] = {"days": _text(entry.get("days")), "time": _text(entry.get("time")), "start": rng[0], "end": rng[1]}
    minutes = now.hour * 60 + now.minute
    today = by_day.get(now.isoweekday())
    yesterday = by_day.get((now.isoweekday() - 2) % 7 + 1)
    # Still inside last night's session (e.g. 01:00 after a 14:00–02:00 day).
    if yesterday and yesterday["end"] > 24 * 60 and minutes < yesterday["end"] - 24 * 60:
        return {"known": True, "openNow": True, "today": yesterday["time"], "closesAt": _fmt_minutes(yesterday["end"]), "opensAt": ""}
    if not today:
        return {"known": bool(by_day), "openNow": False, "today": "", "closesAt": "", "opensAt": ""}
    if today["start"] <= minutes < today["end"]:
        return {"known": True, "openNow": True, "today": today["time"], "closesAt": _fmt_minutes(today["end"]), "opensAt": ""}
    opens_at = _fmt_minutes(today["start"]) if minutes < today["start"] else ""
    return {"known": True, "openNow": False, "today": today["time"], "closesAt": "", "opensAt": opens_at}


def home_promo(info: Dict[str, object], now: Optional[datetime] = None) -> Optional[Dict[str, object]]:
    """Permanent promo ("permanent": true) that is running right now, for the home strip; otherwise None."""
    now = now or datetime.now(SNAPSHOT_TZ)
    minutes = now.hour * 60 + now.minute
    for promo in info.get("promos", []) or []:
        if not isinstance(promo, dict) or promo.get("permanent") is not True:
            continue
        title = _text(promo.get("title")) or _text(promo.get("text")).split(": ")[0]
        rng = _hours_range(_text(promo.get("time")))
        days = [d for d in promo.get("weekdays", []) or [] if isinstance(d, int)]
        if not title or not rng or (days and now.isoweekday() not in days):
            continue
        if rng[0] <= minutes < rng[1]:
            ends = now.replace(second=0, microsecond=0) + timedelta(minutes=rng[1] - minutes)
            return {"title": title, "short": _text(promo.get("short")), "endsAt": utc_iso(ends)}
    return None


def _season_payload(info: Dict[str, object]) -> Optional[Dict[str, object]]:
    """Season announcement for the home cover story: {"title", "starts": "YYYY-MM-DD", "text"}."""
    season = info.get("season")
    if not isinstance(season, dict) or not _text(season.get("title")):
        return None
    starts_at = ""
    try:
        day = datetime.strptime(_text(season.get("starts")), "%Y-%m-%d")
        starts_at = utc_iso(day.replace(tzinfo=SNAPSHOT_TZ))
    except ValueError:
        pass
    details = [_text(d) for d in season.get("details", []) or [] if _text(d)]
    video = _asset_video(season.get("video"))
    return {"title": _text(season.get("title")), "text": _text(season.get("text")),
            "starts": _text(season.get("starts")), "startsAt": starts_at, "details": details,
            "video": video}


def _news_payload(info: Dict[str, object], limit: int = 5) -> List[Dict[str, str]]:
    """Home news feed: newest first; an item with "until" in the past disappears by itself."""
    today = datetime.now(SNAPSHOT_TZ).date().isoformat()
    items = []
    for item in info.get("news", []) or []:
        if not isinstance(item, dict) or not _text(item.get("title")):
            continue
        until = _text(item.get("until"))
        if until and until < today:
            continue
        go = _text(item.get("go"))
        items.append({
            "date": _text(item.get("date")), "tag": _text(item.get("tag")),
            "title": _text(item.get("title")), "text": _text(item.get("text")),
            "go": go if go in {"club", "tournaments", "live", "register"} else "",
            "url": _text(item.get("url")),
        })
    items.sort(key=lambda i: i["date"], reverse=True)
    return items[:limit]


def _asset_video(value: object) -> str:
    """A video path from club_info.json: our own assets folder or an https link, else ''."""
    video = _text(value)
    if video.startswith(("assets/", "/assets/")):
        return "/" + video.lstrip("/")
    return video if video.startswith("https://") else ""


def club_public_payload(info: Dict[str, object]) -> Dict[str, object]:
    sections = []
    for section in info.get("price_sections", []) or []:
        if isinstance(section, dict) and _items(section, "items"):
            sections.append({
                "title": _text(section.get("title")),
                "note": _text(section.get("note")),
                "items": [
                    {"title": _text(i.get("title")), "price": _text(i.get("price")), "unit": _text(i.get("unit")), "note": _text(i.get("note"))}
                    for i in _items(section, "items")
                ],
            })
    hours = [
        {"days": _text(h.get("days")), "time": _text(h.get("time")), "weekdays": h.get("weekdays", [])}
        for h in info.get("hours", []) or []
        if isinstance(h, dict) and _text(h.get("days")) and _text(h.get("time"))
    ]
    return {
        "name": _text(info.get("name")) or "HardPoint",
        "tagline": _text(info.get("tagline")),
        "address": _text(info.get("address")),
        "phone": _text(info.get("phone")),
        "mapUrl": _text(info.get("map_url")),
        "bookingUrl": _text(info.get("booking_url")),
        "instagram": _text(info.get("instagram")),
        "discord": _text(info.get("discord")),
        "website": _text(info.get("website")),
        "hours": hours,
        "hoursNote": _text(info.get("hours_note")),
        "status": club_open_status(info),
        "today": datetime.now(SNAPSHOT_TZ).isoweekday(),
        "promos": _active_promos(info),
        "homePromo": home_promo(info),
        "permanentPromos": [
            _text(p.get("title")) for p in info.get("promos", []) or []
            if isinstance(p, dict) and p.get("permanent") is True and _text(p.get("title"))
        ],
        "season": _season_payload(info),
        "news": _news_payload(info),
        "priceSections": sections,
        "clubVideo": _asset_video(info.get("club_video")),
        "i18n": info.get("i18n") if isinstance(info.get("i18n"), dict) else {},
    }


async def api_club(request: web.Request) -> web.Response:
    """Public club info for the mini-app (prices, hours, contacts)."""
    payload = club_public_payload(load_club_info())
    payload["nextBracketAt"] = utc_iso(next_bracket_generation())
    return web.json_response(payload, headers={"Cache-Control": "no-store"})


async def send_club_section(update: Update, context: ContextTypes.DEFAULT_TYPE, section: str) -> None:
    if not update.message:
        return
    lang = lang_for_update(update)
    chat = update.effective_chat
    if chat and chat.type != ChatType.PRIVATE:
        # Web-app buttons only work in private chats: send people to the bot instead.
        username = context.bot.username
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton(t("group_open_bot_btn", lang), url=f"https://t.me/{username}?start={section}")]]
        )
        await update.message.reply_text(t("group_go_private", lang), reply_markup=keyboard)
        return
    text, keyboard = club_section(section, load_club_info(), lang)
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard, disable_web_page_preview=True)


START_PAYLOAD_SECTIONS = {"prices": "prices", "hours": "hours", "address": "hours", "series": "series", "lang": "lang"}


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Deep links like t.me/<bot>?start=prices open the matching section directly
    # (handy for ads and posts). Any other payload shows the main menu.
    payload = (context.args[0].lower() if context.args else "").strip()
    await send_club_section(update, context, START_PAYLOAD_SECTIONS.get(payload, "menu"))


async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_club_section(update, context, "menu")


async def prices_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_club_section(update, context, "prices")


async def hours_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_club_section(update, context, "hours")


async def series_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_club_section(update, context, "series")


async def club_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data:
        return
    section = query.data.split(":", 1)[1]
    await query.answer()
    text, keyboard = club_section(section, load_club_info(), lang_for_update(update))
    try:
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard, disable_web_page_preview=True)
    except BadRequest as error:
        if "not modified" not in str(error).lower():
            raise


# Telegram shows the command list in the user's app language; other languages get English.
COMMAND_LANGS = {"pl": "pl", "ru": "ru", "uk": "ru", "be": "ru", "kk": "ru", "": "en"}


async def set_bot_commands(bot: Bot) -> None:
    for code, lang in COMMAND_LANGS.items():
        commands = [
            (name, t(f"cmd_{name}", lang))
            for name in ("menu", "prices", "hours", "series", "app", "lang")
        ]
        try:
            await bot.set_my_commands(commands, language_code=code or None)
        except TelegramError:
            logging.exception("Failed to set bot commands for %r", code)


def verify_init_data(init_data: str) -> Dict[str, str]:
    if not BOT_TOKEN:
        raise web.HTTPUnauthorized(reason="Bot token is not configured")
    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", "")
    if not received_hash:
        raise web.HTTPUnauthorized(reason="Telegram hash is missing")
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated_hash, received_hash):
        raise web.HTTPUnauthorized(reason="Telegram auth check failed")
    return parsed


def user_from_init_data(request: web.Request) -> Dict[str, object]:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    parsed = verify_init_data(init_data)
    user_raw = parsed.get("user")
    if not user_raw:
        raise web.HTTPUnauthorized(reason="Telegram user is missing")
    return json.loads(user_raw)


async def api_me(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    full_name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or str(user["id"])
    return web.json_response(
        {
            "user": {
                "id": user["id"],
                "name": full_name,
                "username": user.get("username"),
                "clubLogin": club_login_for_user(int(user["id"])),
            },
        }
    )


async def api_save_club_login(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    club_login = normalize_club_login(payload.get("clubLogin", ""))
    save_club_login(int(user["id"]), club_login)
    return web.json_response({"ok": True, "clubLogin": club_login})


async def api_save_lang(request: web.Request) -> web.Response:
    """The mini-app reports its language so chat messages match it."""
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Bad JSON") from error
    lang = str(payload.get("lang") or "")
    if lang not in LANGS:
        raise web.HTTPBadRequest(reason="Unknown language")
    save_user_lang(int(user["id"]), lang, manual=bool(payload.get("manual")))
    return web.json_response({"ok": True, "lang": stored_user_lang(int(user["id"]))})


async def api_league(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    with closing(db()) as connection:
        data = serialize_league(connection, user)
        data["nextBracketAt"] = utc_iso(next_bracket_generation())
        connection.commit()
        return web.json_response(data)


async def api_league_active_seasons(request: web.Request) -> web.Response:
    user_from_init_data(request)
    with closing(db()) as connection:
        seasons = league_seasons(connection)
        payload = [
            {
                "id": int(season["id"]),
                "game": season["game"],
                "gameTitle": LEAGUE_GAMES.get(str(season["game"]), str(season["game"]).upper()),
                "format": season["format"],
                "formatTitle": league_format_title(season["format"]),
                "status": season["status"],
                "name": season["name"],
                "start_date": season["start_date"],
                "end_date": season["end_date"],
            }
            for season in seasons
            if season["status"] in {"registration", "active"} and season["game"] == "cs2"
        ]
        connection.commit()
        return web.json_response({"seasons": payload})


async def api_league_standings(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    game = normalize_league_game(request.match_info.get("game"))
    league_format = normalize_league_format(request.query.get("format"), game)
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        try:
            season = league_season_for_game(connection, game, league_format)
        except web.HTTPBadRequest:
            return web.json_response({"season": None, "standings": []})
        teams_registered = connection.execute(
            "SELECT COUNT(*) AS total FROM league_teams WHERE season_id = ? AND status = 'active'",
            (int(season["id"]),),
        ).fetchone()["total"]
        payload = {
            "season": {
                "id": int(season["id"]),
                "game": season["game"],
                "status": season["status"],
                "name": season["name"],
                "format": season["format"],
                "formatTitle": league_format_title(season["format"]),
                "teamsRegistered": int(teams_registered or 0),
            },
            "standings": league_standings(connection, int(season["id"]), int(league_user["id"])),
        }
        connection.commit()
        return web.json_response(payload)


PUBLIC_CORS = {"Access-Control-Allow-Origin": "*", "Cache-Control": "public, max-age=60"}


async def api_public_standings(request: web.Request) -> web.Response:
    """Open read-only season table for the club website: team, place, points.

    No Telegram login needed, so it lists only team-level data — never players,
    captains, Telegram ids/usernames, invite codes or FACEIT nicknames.
    """
    base = WEBAPP_URL.rstrip("/")
    with closing(db()) as connection:
        tabs = league_standing_tabs(connection, 0)
    payload = {"updatedAt": utc_iso(datetime.now(timezone.utc)), "tabs": []}
    for tab in tabs:
        season = tab["season"]
        logo = lambda row: f"{base}{row['logoUrl']}" if row["logoUrl"] and base else row["logoUrl"]
        payload["tabs"].append(
            {
                "key": tab["key"],
                "title": tab["title"],
                "season": None
                if not season
                else {
                    "name": season["name"],
                    "status": season["status"],
                    "startDate": season["startDate"],
                    "endDate": season["endDate"],
                    "teamsRegistered": season["teamsRegistered"],
                },
                "standings": [
                    {
                        "place": row["place"],
                        "team": row["name"],
                        "logoUrl": logo(row),
                        "played": row["played"],
                        "wins": row["wins"],
                        "losses": row["losses"],
                        "points": row["points"],
                    }
                    for row in tab["standings"]
                ],
            }
        )
    return web.json_response(payload, headers=PUBLIC_CORS)


async def api_league_register(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    game = normalize_league_game(payload.get("game"))
    nick = normalize_league_name(payload.get("nick"), "Ник")
    faceit_nick = str(payload.get("faceitNick") or "").strip()

    # Verify FACEIT nickname if provided
    if faceit_nick and FACEIT_API_KEY:
        try:
            player_data = await faceit_get_player(faceit_nick)
        except FaceitUnavailable as error:
            # Don't lock players out when FACEIT itself can't be reached: save the nick unchecked.
            logging.warning("FACEIT check skipped for %r: %s", faceit_nick, error)
            player_data = {"nickname": faceit_nick}
        if not player_data:
            raise web.HTTPBadRequest(reason=f"FACEIT никнейм «{faceit_nick}» не найден. Проверьте правильность")

    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        connection.execute(
            "UPDATE league_users SET game_nick_cs2 = ?, faceit_nickname = ? WHERE id = ?",
            (nick, faceit_nick, int(league_user["id"])),
        )
        data = serialize_league(connection, user)
        connection.commit()
        return web.json_response({"ok": True, "league": data})


async def api_league_create_team(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    game = normalize_league_game(payload.get("game"))
    league_format = normalize_league_format(payload.get("format"), game)
    name = normalize_league_name(payload.get("name"), "Название команды")
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        season = league_season_for_game(connection, game, league_format)
        if league_user_team(connection, int(league_user["id"]), int(season["id"])):
            raise web.HTTPBadRequest(reason="В этом сезоне у вас уже есть команда")
        if not str(league_user["game_nick_cs2"] or "").strip():
            raise web.HTTPBadRequest(reason="Сначала укажите игровой ник для этой дисциплины")
        token = league_invite_token(connection)
        cursor = connection.execute(
            """
            INSERT INTO league_teams (name, game, format, captain_id, season_id, status, invite_token, created_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (name, game, league_format, int(league_user["id"]), int(season["id"]), token, utc_now()),
        )
        team_id = int(cursor.lastrowid)
        connection.execute(
            "INSERT INTO league_team_members (team_id, user_id, season_id, joined_at) VALUES (?, ?, ?, ?)",
            (team_id, int(league_user["id"]), int(season["id"]), utc_now()),
        )
        if str(league_user["role"]) == "player":
            connection.execute("UPDATE league_users SET role = 'captain' WHERE id = ?", (int(league_user["id"]),))
        data = serialize_league(connection, user)
        connection.commit()

        # Send FACEIT Hub link to captain
        if FACEIT_HUB_URL:
            try:
                tg_id = int(league_user["tg_id"])
                lang = lang_for_user(tg_id, str(user.get("language_code") or ""))
                hub_msg = t("team_created", lang, team=name, hub=FACEIT_HUB_URL)
                application: Application = request.app["telegram_application"]
                await application.bot.send_message(chat_id=tg_id, text=hub_msg)
            except Exception:
                logging.exception("Failed to send FACEIT hub link to captain")

        return web.json_response({"ok": True, "league": data})


async def api_league_join_team(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError:
        return league_error("bad_request", "Неверный формат данных", 400)
    try:
        invite_code = normalize_league_invite_code(payload.get("invite_code") or payload.get("code"))
    except ValueError:
        return league_error("team_not_found", "Команда не найдена. Проверь код", 404)
    captain_tg_id = 0
    captain_message = ""
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        has_cs2_nick = bool(str(league_user["game_nick_cs2"] or "").strip())
        if not has_cs2_nick:
            return league_error("no_nick", "Сначала укажи игровой ник", 400)
        team = connection.execute(
            "SELECT * FROM league_teams WHERE invite_token = ?",
            (invite_code,),
        ).fetchone()
        if not team:
            return league_error("team_not_found", "Команда не найдена. Проверь код", 404)
        if str(team["status"]) not in {"pending", "active"}:
            return league_error("team_rejected", "Эта команда не принята в лигу", 403)
        if str(team["game"]) != "cs2" or not str(league_user["game_nick_cs2"] or "").strip():
            return league_error("wrong_discipline", "Этот код для другой дисциплины", 409)
        existing_team = league_user_team(connection, int(league_user["id"]), int(team["season_id"]))
        if existing_team:
            return league_error("already_in_team", "Ты уже в команде этого сезона", 409)
        member_count_row = connection.execute(
            "SELECT COUNT(*) AS total FROM league_team_members WHERE team_id = ?",
            (int(team["id"]),),
        ).fetchone()
        member_count = int(member_count_row["total"] or 0)
        if member_count >= league_team_limit(team):
            return league_error("team_full", "Состав команды заполнен", 409)
        try:
            connection.execute(
                "INSERT INTO league_team_members (team_id, user_id, season_id, joined_at) VALUES (?, ?, ?, ?)",
                (int(team["id"]), int(league_user["id"]), int(team["season_id"]), utc_now()),
            )
        except sqlite3.IntegrityError:
            return league_error("already_in_team", "Ты уже в команде этого сезона", 409)
        captain = connection.execute(
            "SELECT * FROM league_users WHERE id = ?",
            (int(team["captain_id"]),),
        ).fetchone()
        member_count = connection.execute(
            "SELECT COUNT(*) AS total FROM league_team_members WHERE team_id = ?",
            (int(team["id"]),),
        ).fetchone()["total"]
        captain_tg_id = int(captain["tg_id"]) if captain else 0
        username = str(league_user["username"] or "").strip()
        player_name = f"@{username}" if username else f"id {league_user['tg_id']}"
        captain_lang = lang_for_user(captain_tg_id)
        captain_message = t(
            "player_joined", captain_lang, player=player_name, team=team["name"],
            count=member_count, players=players_word(int(member_count), captain_lang),
        )
        data = serialize_league(connection, user)
        response_team = serialize_league_team(connection, team)
        connection.commit()
    if captain_tg_id and captain_tg_id != int(user["id"]):
        try:
            telegram_application = request.app.get("telegram_application")
            if telegram_application:
                await telegram_application.bot.send_message(chat_id=captain_tg_id, text=captain_message)
        except TelegramError:
            logging.info("Could not notify league captain %s", captain_tg_id)
    return web.json_response(
        {
            "ok": True,
            "team": {
                "id": response_team["id"],
                "name": response_team["name"],
                "game": response_team["game"],
                "members_count": len(response_team["members"]),
            },
            "league": data,
        }
    )


async def api_league_update_team(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    status = str(payload.get("status", "")).strip().lower()
    if status not in {"active", "rejected"}:
        raise web.HTTPBadRequest(reason="Неверный статус заявки")
    team_id = int(payload.get("teamId") or 0)
    with closing(db()) as connection:
        ensure_league_user(connection, user)
        if not is_league_admin(connection, int(user["id"])):
            raise web.HTTPForbidden(reason="Доступно только админу")
        row = connection.execute("SELECT id FROM league_teams WHERE id = ?", (team_id,)).fetchone()
        if not row:
            raise web.HTTPBadRequest(reason="Команда не найдена")
        connection.execute("UPDATE league_teams SET status = ? WHERE id = ?", (status, team_id))
        data = serialize_league(connection, user)
        connection.commit()
        captain = connection.execute(
            "SELECT lt.name, lu.tg_id FROM league_teams lt JOIN league_users lu ON lu.id = lt.captain_id WHERE lt.id = ?",
            (team_id,),
        ).fetchone()
    if status == "active" and captain:
        # Approved team: its captain gets a personal link to the captains chat.
        application: Application = request.app["telegram_application"]
        await invite_captain_to_group(application.bot, int(captain["tg_id"]), str(captain["name"]))
    return web.json_response({"ok": True, "league": data})


async def api_league_report_match(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    match_id = int(payload.get("matchId") or 0)
    score_own = int(payload.get("scoreOwn") or 0)
    score_opponent = int(payload.get("scoreOpponent") or 0)
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        match = connection.execute("SELECT * FROM league_matches WHERE id = ?", (match_id,)).fetchone()
        if not match:
            raise web.HTTPBadRequest(reason="Матч не найден")
        captain_team = connection.execute(
            """
            SELECT * FROM league_teams
            WHERE captain_id = ? AND id IN (?, ?)
            """,
            (int(league_user["id"]), int(match["team1_id"]), int(match["team2_id"])),
        ).fetchone()
        if not captain_team:
            raise web.HTTPForbidden(reason="Результат может внести только капитан команды")
        connection.execute(
            """
            INSERT INTO league_match_reports (match_id, reported_by, score_own, score_opponent, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(match_id, reported_by) DO UPDATE SET
                score_own = excluded.score_own,
                score_opponent = excluded.score_opponent,
                created_at = excluded.created_at
            """,
            (match_id, int(league_user["id"]), score_own, score_opponent, utc_now()),
        )
        reports = connection.execute(
            "SELECT * FROM league_match_reports WHERE match_id = ? ORDER BY created_at ASC",
            (match_id,),
        ).fetchall()
        if len(reports) >= 2:
            first, second = reports[0], reports[1]
            if int(first["score_own"]) == int(second["score_opponent"]) and int(first["score_opponent"]) == int(second["score_own"]):
                team1_score = score_own if int(captain_team["id"]) == int(match["team1_id"]) else score_opponent
                team2_score = score_opponent if int(captain_team["id"]) == int(match["team1_id"]) else score_own
                winner_id = int(match["team1_id"]) if team1_score > team2_score else int(match["team2_id"])
                connection.execute(
                    "UPDATE league_matches SET score1 = ?, score2 = ?, winner_id = ?, status = 'played' WHERE id = ?",
                    (team1_score, team2_score, winner_id, match_id),
                )
            else:
                connection.execute("UPDATE league_matches SET status = 'disputed' WHERE id = ?", (match_id,))
        data = serialize_league(connection, user)
        connection.commit()
        return web.json_response({"ok": True, "league": data})


async def api_bracket(request: web.Request) -> web.Response:
    """Public Live bracket endpoint"""
    fmt = request.query.get("format", "5x5")
    with closing(db()) as connection:
        season = connection.execute(
            "SELECT * FROM league_seasons WHERE game = 'cs2' AND (format IS ? OR format = ?) AND status IN ('registration','active') ORDER BY id DESC LIMIT 1",
            (fmt, fmt),
        ).fetchone()
        if not season:
            return web.json_response({"bracket": None, "message": "Нет активного сезона"})
        tournament = connection.execute(
            "SELECT * FROM tournaments WHERE season_id = ? AND format = ? AND status IN ('active','finished') ORDER BY id DESC LIMIT 1",
            (int(season["id"]), fmt),
        ).fetchone()
        if not tournament:
            week_start = weekly_period_start()
            reg_tournament = connection.execute(
                "SELECT * FROM tournaments WHERE season_id = ? AND format = ? AND week_start = ?",
                (int(season["id"]), fmt, week_start),
            ).fetchone()
            reg_count = 0
            if reg_tournament:
                reg_count = connection.execute(
                    "SELECT COUNT(*) AS c FROM tournament_registrations WHERE tournament_id = ? AND status = 'registered'",
                    (int(reg_tournament["id"]),),
                ).fetchone()["c"]
            return web.json_response({
                "bracket": None,
                "status": "registration",
                "registeredTeams": int(reg_count),
                "nextBracketAt": utc_iso(next_bracket_generation()),
                "message": "Сетка будет сгенерирована в понедельник в 04:00"
            })
        bracket = serialize_bracket(connection, int(tournament["id"]))
        reg_count = connection.execute(
            "SELECT COUNT(*) AS c FROM tournament_registrations WHERE tournament_id = ? AND status = 'active'",
            (int(tournament["id"]),),
        ).fetchone()["c"]
        bracket["registeredTeams"] = int(reg_count)
        return web.json_response({"bracket": bracket, "viewer": bracket_viewer(request, connection), "faceitHubUrl": FACEIT_HUB_URL, "nextBracketAt": utc_iso(next_bracket_generation())})


async def api_bracket_register(request: web.Request) -> web.Response:
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Неверный формат данных") from error
    fmt = str(payload.get("format", "5x5"))
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        season = league_season_for_game(connection, "cs2", fmt)
        team = league_user_team(connection, int(league_user["id"]), int(season["id"]))
        if not team:
            raise web.HTTPBadRequest(reason="Сначала создай или вступи в команду")
        if str(team["status"]) != "active":
            raise web.HTTPBadRequest(reason="Команда ещё не подтверждена администратором")
        tournament = get_or_create_tournament(connection, int(season["id"]), fmt)
        if str(tournament["status"]) != "registration":
            raise web.HTTPBadRequest(reason="Регистрация на этот турнир закрыта")
        register_team_for_tournament(connection, int(tournament["id"]), int(team["id"]))
        connection.commit()
        reg_count = connection.execute(
            "SELECT COUNT(*) AS c FROM tournament_registrations WHERE tournament_id = ? AND status = 'registered'",
            (int(tournament["id"]),),
        ).fetchone()["c"]
        return web.json_response({
            "ok": True,
            "message": f"Команда зарегистрирована! Всего команд: {reg_count}",
            "registeredTeams": int(reg_count),
        })


def bracket_viewer(request: web.Request, connection: sqlite3.Connection) -> Dict[str, object]:
    """Who is looking at the bracket: admin flag and teams they captain (empty if not from Telegram)."""
    try:
        user = user_from_init_data(request)
    except web.HTTPException:
        return {"isAdmin": False, "captainTeamIds": []}
    rows = connection.execute(
        """
        SELECT t.id FROM league_teams t
        JOIN league_users u ON u.id = t.captain_id
        WHERE u.tg_id = ?
        """,
        (int(user["id"]),),
    ).fetchall()
    return {"isAdmin": is_league_admin(connection, int(user["id"])), "captainTeamIds": [int(r["id"]) for r in rows]}


def _apply_bracket_result(connection: sqlite3.Connection, match: sqlite3.Row, score1: int, score2: int) -> None:
    winner_id = int(match["team1_id"]) if score1 > score2 else int(match["team2_id"])
    connection.execute(
        "UPDATE tournament_bracket_matches SET score1 = ?, score2 = ?, winner_id = ?, status = 'played' WHERE id = ?",
        (score1, score2, winner_id, int(match["id"])),
    )
    advance_winner(connection, int(match["tournament_id"]), int(match["id"]))


def _parse_score(value: object) -> int:
    try:
        score = int(value)
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(reason="Score must be a number")
    if score < 0 or score > 99:
        raise web.HTTPBadRequest(reason="Score out of range")
    return score


async def api_bracket_result(request: web.Request) -> web.Response:
    """Captains report the score (team1:team2 order). It counts only when both captains
    report the same score; different scores mark the match as disputed for an admin.
    Admins can set the final score directly (also to resolve disputes)."""
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Bad JSON") from error
    match_id = int(payload.get("matchId") or 0)
    score1 = _parse_score(payload.get("score1"))
    score2 = _parse_score(payload.get("score2"))
    if score1 == score2:
        return web.json_response({"ok": False, "message": "Ничьей быть не может — укажите победителя."}, status=400)
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        match = connection.execute("SELECT * FROM tournament_bracket_matches WHERE id = ?", (match_id,)).fetchone()
        if not match:
            return web.json_response({"ok": False, "message": "Матч не найден."}, status=404)
        if str(match["status"]) not in {"pending", "disputed"} or not match["team1_id"] or not match["team2_id"]:
            return web.json_response({"ok": False, "message": "Для этого матча счёт внести нельзя."}, status=400)
        tournament_id = int(match["tournament_id"])
        admin = is_league_admin(connection, int(user["id"]))
        captain_team = connection.execute(
            "SELECT * FROM league_teams WHERE captain_id = ? AND id IN (?, ?)",
            (int(league_user["id"]), int(match["team1_id"]), int(match["team2_id"])),
        ).fetchone()
        ready_before = ready_bracket_match_ids(connection, tournament_id)
        if admin and (not captain_team or payload.get("asAdmin")):
            _apply_bracket_result(connection, match, score1, score2)
            connection.commit()
            _announce_later(request, tournament_id, ready_before)
            return web.json_response({"ok": True, "message": "Счёт засчитан администратором.", "bracket": serialize_bracket(connection, tournament_id)})
        if not captain_team:
            return web.json_response({"ok": False, "message": "Счёт вносят только капитаны этих команд."}, status=403)
        connection.execute(
            """
            INSERT INTO tournament_match_reports (match_id, team_id, reported_by, score1, score2, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(match_id, team_id) DO UPDATE SET
                reported_by = excluded.reported_by, score1 = excluded.score1,
                score2 = excluded.score2, created_at = excluded.created_at
            """,
            (match_id, int(captain_team["id"]), int(league_user["id"]), score1, score2, utc_now()),
        )
        other_team_id = int(match["team2_id"]) if int(captain_team["id"]) == int(match["team1_id"]) else int(match["team1_id"])
        other = connection.execute(
            "SELECT * FROM tournament_match_reports WHERE match_id = ? AND team_id = ?", (match_id, other_team_id)
        ).fetchone()
        if not other:
            message = "Счёт отправлен. Ждём подтверждения капитана соперника."
        elif int(other["score1"]) == score1 and int(other["score2"]) == score2:
            _apply_bracket_result(connection, match, score1, score2)
            message = "Оба капитана подтвердили — счёт засчитан!"
        else:
            connection.execute("UPDATE tournament_bracket_matches SET status = 'disputed' WHERE id = ?", (match_id,))
            message = "Счёт не совпадает с версией соперника. Матч отмечен как спорный — решит администратор."
        connection.commit()
        bracket = serialize_bracket(connection, tournament_id)
    _announce_later(request, tournament_id, ready_before)
    return web.json_response({"ok": True, "message": message, "bracket": bracket})


def _announce_later(request: web.Request, tournament_id: int, ready_before: set) -> None:
    """Announce next-round matches in the background, so the app gets its answer right away."""
    application: Application = request.app["telegram_application"]

    async def run() -> None:
        with closing(db()) as connection:
            await notify_new_bracket_matches(application.bot, connection, tournament_id, ready_before)

    task = asyncio.create_task(run())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


_background_tasks: set = set()


FACEIT_ROOM_RE = re.compile(r"^https://(www\.)?faceit\.com/[A-Za-z0-9_./\-]+$")


async def api_bracket_faceit_room(request: web.Request) -> web.Response:
    """Captain or admin saves the FACEIT room link for a bracket match, so both teams see it.
    (FACEIT's public API cannot create hub matches, so the room is created in the Hub by hand.)"""
    user = user_from_init_data(request)
    try:
        payload = await request.json()
    except json.JSONDecodeError as error:
        raise web.HTTPBadRequest(reason="Bad JSON") from error
    match_id = int(payload.get("matchId") or 0)
    url = str(payload.get("url") or "").strip().split("?")[0]
    if url and not FACEIT_ROOM_RE.match(url):
        return web.json_response({"ok": False, "message": "Нужна ссылка вида https://www.faceit.com/…/room/…"}, status=400)
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        match = connection.execute("SELECT * FROM tournament_bracket_matches WHERE id = ?", (match_id,)).fetchone()
        if not match or not match["team1_id"] or not match["team2_id"]:
            return web.json_response({"ok": False, "message": "Матч не найден."}, status=404)
        captain_team = connection.execute(
            "SELECT id FROM league_teams WHERE captain_id = ? AND id IN (?, ?)",
            (int(league_user["id"]), int(match["team1_id"]), int(match["team2_id"])),
        ).fetchone()
        if not captain_team and not is_league_admin(connection, int(user["id"])):
            return web.json_response({"ok": False, "message": "Ссылку добавляют капитаны этих команд или админ."}, status=403)
        connection.execute("UPDATE tournament_bracket_matches SET faceit_match_url = ? WHERE id = ?", (url, match_id))
        connection.commit()
    return web.json_response({"ok": True, "faceitMatchUrl": url, "message": "Ссылка на комнату сохранена." if url else "Ссылка удалена."})


async def api_faceit_verify(request: web.Request) -> web.Response:
    """Verify FACEIT nickname and return player info"""
    user_from_init_data(request)
    nickname = request.query.get("nickname", "").strip()
    if not nickname:
        raise web.HTTPBadRequest(reason="Укажите FACEIT никнейм")
    try:
        player = await faceit_get_player(nickname)
    except FaceitUnavailable as error:
        logging.warning("FACEIT check unavailable for %r: %s", nickname, error)
        return web.json_response({"ok": True, "unverified": True, "player": {"nickname": nickname}})
    if not player:
        return web.json_response({"ok": False, "message": "Никнейм не найден на FACEIT"})
    return web.json_response({
        "ok": True,
        "player": {
            "nickname": player.get("nickname"),
            "avatar": player.get("avatar", ""),
            "country": player.get("country", ""),
            "skillLevel": player.get("games", {}).get("cs2", {}).get("skill_level", 0),
            "faceitElo": player.get("games", {}).get("cs2", {}).get("faceit_elo", 0),
        }
    })


def _logo_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return ""


async def api_team_logo_upload(request: web.Request) -> web.Response:
    """Captain sets or removes the team logo. Body: {teamId, image: "data:image/png;base64,..."} or {teamId, remove: true}."""
    user = user_from_init_data(request)
    try:
        payload = await request.json()
        team_id = int(payload.get("teamId"))
    except (json.JSONDecodeError, TypeError, ValueError):
        return league_error("bad_request", "Неверный формат данных", 400)
    remove = bool(payload.get("remove"))
    data = b""
    mime = ""
    if not remove:
        raw = str(payload.get("image") or "")
        try:
            data = base64.b64decode(raw.split(",", 1)[-1], validate=True)
        except (ValueError, base64.binascii.Error):
            return league_error("bad_image", "Не удалось прочитать картинку", 400)
        mime = _logo_mime(data)
        if not mime:
            return league_error("bad_image", "Подойдёт картинка PNG или JPG", 400)
        if len(data) > TEAM_LOGO_MAX_BYTES:
            return league_error("too_big", "Картинка слишком большая", 400)
    with closing(db()) as connection:
        league_user = ensure_league_user(connection, user)
        team = connection.execute("SELECT * FROM league_teams WHERE id = ?", (team_id,)).fetchone()
        if not team:
            return league_error("not_found", "Команда не найдена", 404)
        is_admin = int(user["id"]) in LEAGUE_ADMIN_IDS
        if int(team["captain_id"]) != int(league_user["id"]) and not is_admin:
            return league_error("forbidden", "Логотип может менять только капитан", 403)
        TEAM_LOGO_DIR.mkdir(parents=True, exist_ok=True)
        path = TEAM_LOGO_DIR / str(team_id)
        if remove:
            path.unlink(missing_ok=True)
            connection.execute("UPDATE league_teams SET logo_version = 0, logo_mime = '' WHERE id = ?", (team_id,))
        else:
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(path)
            connection.execute(
                "UPDATE league_teams SET logo_version = ?, logo_mime = ? WHERE id = ?",
                (int(datetime.now(timezone.utc).timestamp()), mime, team_id),
            )
        connection.commit()
        return web.json_response({"ok": True, "message": "Логотип убран" if remove else "Логотип сохранён", "league": serialize_league(connection, user)})


async def team_logo(request: web.Request) -> web.StreamResponse:
    try:
        team_id = int(request.match_info["team_id"])
    except ValueError:
        raise web.HTTPNotFound()
    with closing(db()) as connection:
        row = connection.execute("SELECT logo_mime FROM league_teams WHERE id = ?", (team_id,)).fetchone()
    path = TEAM_LOGO_DIR / str(team_id)
    if not row or row["logo_mime"] not in ("image/png", "image/jpeg") or not path.is_file():
        raise web.HTTPNotFound()
    return web.Response(
        body=path.read_bytes(),
        content_type=row["logo_mime"],
        headers={"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff"},
    )


async def web_index(request: web.Request) -> web.FileResponse:
    # Always revalidate the page so new app.js?v=... links reach users right after a deploy.
    return web.FileResponse(WEB_DIR / "index.html", headers={"Cache-Control": "no-cache"})


async def start_web_server(application: Application) -> web.AppRunner:
    web_app = web.Application()
    web_app["telegram_application"] = application
    web_app.router.add_get("/", web_index)
    web_app.router.add_get("/api/club", api_club)
    web_app.router.add_get("/api/season/standings", api_public_standings)
    web_app.router.add_get("/api/me", api_me)
    web_app.router.add_post("/api/club-login", api_save_club_login)
    web_app.router.add_post("/api/lang", api_save_lang)
    web_app.router.add_get("/api/league", api_league)
    web_app.router.add_get("/api/league/seasons/active", api_league_active_seasons)
    web_app.router.add_get("/league/seasons/active", api_league_active_seasons)
    web_app.router.add_get("/api/league/standings/{game}", api_league_standings)
    web_app.router.add_get("/league/standings/{game}", api_league_standings)
    web_app.router.add_post("/api/league/register", api_league_register)
    web_app.router.add_post("/api/league/team", api_league_create_team)
    web_app.router.add_post("/api/league/team/join", api_league_join_team)
    web_app.router.add_post("/league/teams/join", api_league_join_team)
    web_app.router.add_post("/api/league/team/status", api_league_update_team)
    web_app.router.add_post("/api/league/match/report", api_league_report_match)
    web_app.router.add_get("/api/bracket", api_bracket)
    web_app.router.add_post("/api/bracket/register", api_bracket_register)
    web_app.router.add_post("/api/bracket/result", api_bracket_result)
    web_app.router.add_post("/api/bracket/faceit-room", api_bracket_faceit_room)
    web_app.router.add_get("/api/faceit/verify", api_faceit_verify)
    web_app.router.add_post("/api/league/team/logo", api_team_logo_upload)
    web_app.router.add_get("/team-logo/{team_id}", team_logo)
    web_app.router.add_static("/assets", WEB_DIR / "assets")
    web_app.router.add_static("/", WEB_DIR)
    runner = web.AppRunner(web_app)
    await runner.setup()
    site = web.TCPSite(runner, WEBAPP_HOST, WEBAPP_PORT)
    await site.start()
    logging.info("Web server is running on http://%s:%s", WEBAPP_HOST, WEBAPP_PORT)
    return runner


async def _notify_group(bot: Bot, text: str) -> None:
    if not GROUP_ID:
        return
    try:
        await bot.send_message(chat_id=GROUP_ID, text=text)
    except TelegramError:
        logging.exception("Failed to notify group")


async def invite_captain_to_group(bot: Bot, tg_id: int, team_name: str) -> str:
    """Send a captain a one-person invite link to the captains chat.
    Returns 'member' (already there), 'sent', 'blocked' (bot can't DM them) or 'off'."""
    if not CAPTAIN_GROUP_ID or not tg_id:
        return "off"
    try:
        member = await bot.get_chat_member(CAPTAIN_GROUP_ID, tg_id)
        if member.status in ("member", "administrator", "creator", "restricted"):
            return "member"
    except TelegramError:
        pass  # never been in the chat
    try:
        link = await bot.create_chat_invite_link(CAPTAIN_GROUP_ID, member_limit=1, name=f"captain {team_name}"[:32])
    except TelegramError:
        logging.exception("Failed to create captains chat invite")
        return "off"
    try:
        await bot.send_message(chat_id=tg_id, text=t("captain_invite", lang_for_user(tg_id), team=team_name, link=link.invite_link))
        return "sent"
    except TelegramError:
        try:
            await bot.revoke_chat_invite_link(CAPTAIN_GROUP_ID, link.invite_link)
        except TelegramError:
            pass
        return "blocked"


def _match_stage(connection: sqlite3.Connection, match: sqlite3.Row) -> str:
    """Stage key for chat texts: first / final / third / semi / quarter / round."""
    final_round = int(connection.execute(
        "SELECT MAX(round) AS r FROM tournament_bracket_matches WHERE tournament_id = ?", (int(match["tournament_id"]),)
    ).fetchone()["r"])
    rnd = int(match["round"])
    if rnd == 1:
        return "first"
    if rnd == final_round:
        return "third" if int(match["match_number"]) == 2 else "final"
    if rnd == final_round - 1:
        return "semi"
    if rnd == final_round - 2:
        return "quarter"
    return "round"


def ready_bracket_match_ids(connection: sqlite3.Connection, tournament_id: int) -> set:
    """Matches that have both teams and are still to be played."""
    return {
        int(r["id"]) for r in connection.execute(
            "SELECT id FROM tournament_bracket_matches WHERE tournament_id = ? AND status = 'pending' "
            "AND team1_id IS NOT NULL AND team2_id IS NOT NULL",
            (tournament_id,),
        ).fetchall()
    }


async def _notify_match(bot: Bot, connection: sqlite3.Connection, match: sqlite3.Row) -> None:
    """Pair announcement: captains chat + a private message to both captains."""
    t1 = _team_brief(connection, match["team1_id"])
    t2 = _team_brief(connection, match["team2_id"])
    if not t1 or not t2:
        return
    cap1 = connection.execute(
        "SELECT lu.tg_id, lu.username FROM league_teams lt JOIN league_users lu ON lu.id = lt.captain_id WHERE lt.id = ?",
        (match["team1_id"],),
    ).fetchone()
    cap2 = connection.execute(
        "SELECT lu.tg_id, lu.username FROM league_teams lt JOIN league_users lu ON lu.id = lt.captain_id WHERE lt.id = ?",
        (match["team2_id"],),
    ).fetchone()
    stage = _match_stage(connection, match)
    group_lang = default_chat_lang()
    cap1_tag = f"@{cap1['username']}" if cap1 and cap1["username"] else t("captain_n", group_lang, n=1)
    cap2_tag = f"@{cap2['username']}" if cap2 and cap2["username"] else t("captain_n", group_lang, n=2)
    hub_line = t("hub_line", group_lang, hub=FACEIT_HUB_URL) if FACEIT_HUB_URL else ""
    if stage == "first":
        msg = t("match_group", group_lang, t1=t1["name"], t2=t2["name"], c1=cap1_tag, c2=cap2_tag, hub=hub_line)
    else:
        msg = t("next_match_group", group_lang, stage=t(f"stage_{stage}", group_lang),
                t1=t1["name"], t2=t2["name"], c1=cap1_tag, c2=cap2_tag, hub=hub_line)
    if CAPTAIN_GROUP_ID:
        try:
            await bot.send_message(chat_id=CAPTAIN_GROUP_ID, text=msg)
        except TelegramError:
            logging.exception("Failed to send to captain group")
    for cap, team in [(cap1, t1), (cap2, t2)]:
        if not cap:
            continue
        await invite_captain_to_group(bot, int(cap["tg_id"]), str(team["name"]))
        try:
            cap_lang = lang_for_user(int(cap["tg_id"]))
            if stage == "first":
                text = t("match_captain", cap_lang, t1=t1["name"], t2=t2["name"])
            else:
                text = t("next_match_captain", cap_lang, stage=t(f"stage_{stage}", cap_lang), t1=t1["name"], t2=t2["name"])
            await bot.send_message(chat_id=int(cap["tg_id"]), text=text)
        except TelegramError:
            pass


async def notify_new_bracket_matches(bot: Bot, connection: sqlite3.Connection, tournament_id: int, before: set) -> None:
    """Announce matches that got both teams since `before` (e.g. after a score was entered)."""
    for match_id in sorted(ready_bracket_match_ids(connection, tournament_id) - before):
        match = connection.execute("SELECT * FROM tournament_bracket_matches WHERE id = ?", (match_id,)).fetchone()
        try:
            await _notify_match(bot, connection, match)
        except Exception:
            logging.exception("Failed to announce bracket match %s", match_id)


async def _notify_captains(bot: Bot, connection: sqlite3.Connection, tournament_id: int) -> None:
    """Right after the bracket is made: every match that already has two teams."""
    await notify_new_bracket_matches(bot, connection, tournament_id, set())


async def generate_weekly_brackets(bot: Bot) -> None:
    logging.info("Generating weekly tournament brackets...")
    with closing(db()) as connection:
        for fmt in ["5x5", "2x2"]:
            season = connection.execute(
                "SELECT * FROM league_seasons WHERE game = 'cs2' AND (format IS ? OR format = ?) AND status IN ('registration','active') ORDER BY id DESC LIMIT 1",
                (fmt, fmt),
            ).fetchone()
            if not season:
                continue
            # Runs Monday 04:00, after the Sunday 23:59 week switch: the bracket is for the week that just closed.
            week_start = closed_registration_week()
            tournament = connection.execute(
                "SELECT * FROM tournaments WHERE season_id = ? AND format = ? AND week_start = ? AND status = 'registration'",
                (int(season["id"]), fmt, week_start),
            ).fetchone()
            if not tournament:
                logging.info("No registration tournament for %s", fmt)
                continue
            reg_count = int(connection.execute(
                "SELECT COUNT(*) AS c FROM tournament_registrations WHERE tournament_id = ? AND status = 'registered'",
                (int(tournament["id"]),),
            ).fetchone()["c"])
            if reg_count < 4:
                group_lang = default_chat_lang()
                msg = t("not_enough_teams", group_lang, fmt=fmt, count=reg_count, teams=teams_word(reg_count, group_lang))
                await _notify_group(bot, msg)
                continue
            result = generate_bracket(connection, int(tournament["id"]))
            connection.commit()
            if result["ok"]:
                size = result["size"]
                participating = result["participating"]
                reserve = result["reserve"]
                group_lang = default_chat_lang()
                reserve_text = t("reserve", group_lang, count=reserve, teams=teams_word(int(reserve), group_lang)) if reserve else ""
                hub_line = t("hub_line", group_lang, hub=FACEIT_HUB_URL) if FACEIT_HUB_URL else ""
                msg = t("bracket_ready", group_lang, fmt=fmt, n=participating, size=size, reserve=reserve_text, hub=hub_line)
                await _notify_group(bot, msg)
                await _notify_captains(bot, connection, int(tournament["id"]))


async def bracket_scheduler(bot: Bot) -> None:
    while True:
        next_gen = next_bracket_generation()
        delay = max(1, (next_gen - datetime.now(timezone.utc)).total_seconds())
        logging.info("Next bracket generation scheduled for %s", utc_iso(next_gen))
        await asyncio.sleep(delay)
        try:
            await generate_weekly_brackets(bot)
        except Exception:
            logging.exception("Failed to generate brackets")


def build_application() -> Application:
    if not BOT_TOKEN:
        raise RuntimeError("Set BOT_TOKEN in environment or .env file")
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler(["menu", "club"], menu_command))
    application.add_handler(CommandHandler("prices", prices_command))
    application.add_handler(CommandHandler("hours", hours_command))
    application.add_handler(CommandHandler("series", series_command))
    application.add_handler(CallbackQueryHandler(club_callback, pattern=r"^club:"))
    application.add_handler(CallbackQueryHandler(lang_callback, pattern=r"^lang:"))
    application.add_handler(CommandHandler("lang", lang_command))
    application.add_handler(CommandHandler(["new", "changes"], whats_new))
    application.add_handler(CommandHandler("chatid", chat_id))
    application.add_handler(CommandHandler("app", app_command))
    application.add_handler(CommandHandler("help", help_command))
    return application


async def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs every request URL at INFO, and Telegram URLs contain the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    init_db()
    application = build_application()
    web_runner: Optional[web.AppRunner] = None
    bracket_task: Optional[asyncio.Task[None]] = None
    await application.initialize()
    await application.start()
    await set_bot_commands(application.bot)
    bracket_task = asyncio.create_task(bracket_scheduler(application.bot))
    web_runner = await start_web_server(application)
    await application.updater.start_polling(allowed_updates=["message", "callback_query"])
    logging.info("Invite counter bot is running")
    try:
        await asyncio.Event().wait()
    finally:
        await application.updater.stop()
        if bracket_task:
            bracket_task.cancel()
        if web_runner:
            await web_runner.cleanup()
        await application.stop()
        await application.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
