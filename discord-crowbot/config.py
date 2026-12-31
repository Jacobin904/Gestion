# ============================================================
#  CROWBOT — Fichier de config (tout est lisible depuis .env)
#  → Copier .env.example en .env et remplir les valeurs.
# ============================================================
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float = 0.0) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _ids(name: str) -> list[int]:
    raw = os.getenv(name, "")
    out = []
    for part in raw.replace(" ", "").split(","):
        if part.isdigit() and int(part) != 0:
            out.append(int(part))
    return out


def _color(name: str, default: str = "#5865F2") -> int:
    raw = os.getenv(name, default).strip().lstrip("#")
    try:
        return int(raw, 16)
    except ValueError:
        return int(default.lstrip("#"), 16)


class Config:
    # --- Bot / identité ---
    TOKEN = os.getenv("DISCORD_TOKEN", "")
    CLIENT_ID = _int("CLIENT_ID", 0)
    GUILD_ID = _int("GUILD_ID", 0)
    BOT_NAME = os.getenv("BOT_NAME", "CrowBot")
    BOT_AVATAR_URL = os.getenv("BOT_AVATAR_URL", "") or None
    BOT_BANNER_URL = os.getenv("BOT_BANNER_URL", "") or None
    BOT_STATUS_TEXT = os.getenv("BOT_STATUS_TEXT", "/help")
    PREFIX = os.getenv("PREFIX", "-")
    SUPPORT_INVITE = os.getenv("SUPPORT_INVITE", "")

    # --- Communauté / branding ---
    GUILD_NAME = os.getenv("GUILD_NAME", "Mon Serveur")
    GUILD_THEME = os.getenv("GUILD_THEME", "")
    BRAND_EMOJI_PREFIX = os.getenv("BRAND_EMOJI_PREFIX", "")
    EMBED_COLOR = _color("EMBED_COLOR")

    # --- Salons ---
    LOG_CHANNEL_ID = _int("LOG_CHANNEL_ID")
    SANCTION_LOG_CHANNEL_ID = _int("SANCTION_LOG_CHANNEL_ID")
    ABSENCE_LOG_CHANNEL_ID = _int("ABSENCE_LOG_CHANNEL_ID")
    PROTECT_LOG_CHANNEL_ID = _int("PROTECT_LOG_CHANNEL_ID")
    WELCOME_CHANNEL_ID = _int("WELCOME_CHANNEL_ID")
    GOODBYE_CHANNEL_ID = _int("GOODBYE_CHANNEL_ID")
    VOTE_CHANNEL_ID = _int("VOTE_CHANNEL_ID")
    TICKET_CATEGORY_ID = _int("TICKET_CATEGORY_ID")
    VC_STATS_CHANNEL_ID = _int("VC_STATS_CHANNEL_ID")
    TEMPVC_CATEGORY_ID = _int("TEMPVC_CATEGORY_ID")

    # --- Rôles ---
    OWNER_ROLE_ID = _int("OWNER_ROLE_ID")
    ADMIN_ROLE_ID = _int("ADMIN_ROLE_ID")
    MANAGER_ROLE_ID = _int("MANAGER_ROLE_ID")
    MOD_ROLE_ID = _int("MOD_ROLE_ID")
    HELPER_ROLE_ID = _int("HELPER_ROLE_ID")
    MUTE_ROLE_ID = _int("MUTE_ROLE_ID")
    BLACKLIST_ROLE_ID = _int("BLACKLIST_ROLE_ID")
    VERIFIED_ROLE_ID = _int("VERIFIED_ROLE_ID")
    BOOSTER_ROLE_ID = _int("BOOSTER_ROLE_ID")
    BOT_ROLE_ID = _int("BOT_ROLE_ID")
    AUTOROLE_IDS = _ids("AUTOROLE_IDS")
    RANK_ROLE_IDS = _ids("RANK_ROLE_IDS")

    # --- Permissions custom (rôles nommés du serveur) ---
    PERM_ABSENCE = os.getenv("PERM_ABSENCE", "Permission 1")
    PERM_FIND = os.getenv("PERM_FIND", "Permission 2")
    PERM_MODLIGHT = os.getenv("PERM_MODLIGHT", "Permission 3")
    PERM_SANCTIONS = os.getenv("PERM_SANCTIONS", "Permission 4")
    PERM_SNIPE = os.getenv("PERM_SNIPE", "Permission 5")
    PERM_BLACKLIST = os.getenv("PERM_BLACKLIST", "Permission 6")
    PERM_BLRANK = os.getenv("PERM_BLRANK", "Permission 7")
    PERM_NICK = os.getenv("PERM_NICK", "Permission 8")
    PERM_MOVE = os.getenv("PERM_MOVE", "Permission 9")
    PERM_ROLES = os.getenv("PERM_ROLES", "Permission 10")
    PERM_LOCK = os.getenv("PERM_LOCK", "Permission 11")
    PERM_WARN = os.getenv("PERM_WARN", "Permission 12")
    PERM_USER = os.getenv("PERM_USER", "Permission 13")
    PERM_BLRANK_ADD = os.getenv("PERM_BLRANK_ADD", "Permission 14")
    PERM_RANK = os.getenv("PERM_RANK", "Permission 15")
    PERM_RENEW = os.getenv("PERM_RENEW", "Permission 16")

    # --- Sanctions ---
    WARN_EXPIRE_DAYS = _int("WARN_EXPIRE_DAYS", 90)
    WARN_KICK_THRESHOLD = _int("WARN_KICK_THRESHOLD", 3)
    WARN_MUTE_THRESHOLD = _int("WARN_MUTE_THRESHOLD", 4)
    WARN_BAN_THRESHOLD = _int("WARN_BAN_THRESHOLD", 5)
    DEFAULT_TEMPDMUTE_HOURS = _int("DEFAULT_TEMPDMUTE_HOURS", 1)

    # --- Protection / anti-raid ---
    PROTECT_ENABLED = _bool("PROTECT_ENABLED", True)
    ANTI_RAID_JOIN_RATE = _int("ANTI_RAID_JOIN_RATE", 8)
    ANTI_RAID_WINDOW_SECONDS = _int("ANTI_RAID_WINDOW_SECONDS", 10)
    ANTI_SPAM_MESSAGES_PER_5S = _int("ANTI_SPAM_MESSAGES_PER_5S", 5)
    ANTI_SPAM_MUTE_MINUTES = _int("ANTI_SPAM_MUTE_MINUTES", 10)
    ANTI_LINK_ENABLED = _bool("ANTI_LINK_ENABLED", True)
    ANTI_INVITE_ENABLED = _bool("ANTI_INVITE_ENABLED", True)
    WHITELIST_DOMAINS = [d.strip().lower() for d in os.getenv("WHITELIST_DOMAINS", "").split(",") if d.strip()]
    ANTINUKE_ENABLED = _bool("ANTINUKE_ENABLED", True)
    LOCKDOWN_ON_NUKE = _bool("LOCKDOWN_ON_NUKE", True)

    # --- Whitelist ---
    OWNER_DISCORD_ID = _int("OWNER_DISCORD_ID")
    STAFF_WHITELIST_IDS = _ids("STAFF_WHITELIST_IDS")

    # --- Absences ---
    ABSENCE_MAX_DAYS = _int("ABSENCE_MAX_DAYS", 30)

    # --- Backup ---
    BACKUP_ENABLED = _bool("BACKUP_ENABLED", True)
    BACKUP_AUTO_HOURS = _int("BACKUP_AUTO_HOURS", 24)
    BACKUP_MAX_KEEP = _int("BACKUP_MAX_KEEP", 10)

    # --- Divers ---
    DATABASE_PATH = os.getenv("DATABASE_PATH", "data/crowbot.db")
    SNIPE_TTL_SECONDS = _int("SNIPE_TTL_SECONDS", 120)
    HELP_PAGE_SIZE = _int("HELP_PAGE_SIZE", 8)


config = Config()
