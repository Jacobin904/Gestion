# -*- coding: utf-8 -*-
"""Helpers : embeds, checks de permissions custom (rôles 'Permission X'), logs."""
import discord
from discord.ext import commands
from config import config


def embed(title: str = "", description: str = "", color: int | None = None,
          footer: str = "", thumb: str = "") -> discord.Embed:
    e = discord.Embed(title=title or None, description=description or None,
                      color=discord.Color(color if color is not None else config.EMBED_COLOR))
    if footer:
        e.set_footer(text=footer)
    if thumb:
        e.set_thumbnail(url=thumb)
    return e


def ok_embed(msg: str) -> discord.Embed:
    return embed("✅ Réussi", msg)


def err_embed(msg: str) -> discord.Embed:
    return embed("❌ Erreur", msg, color=0xED4245)


def has_role_perm(member: discord.Member, perm_name: str) -> bool:
    """Vérifie que le membre possède un rôle portant le nom de permission configuré."""
    if member.guild_permissions.administrator:
        return True
    if member.id == config.OWNER_DISCORD_ID:
        return True
    return any(r.name.strip().lower() == perm_name.strip().lower() for r in member.roles)


def perm_check(perm_attr: str):
    """Décorateur de commande : exige la permission custom nommée dans config.<perm_attr>."""
    perm_name = getattr(config, perm_attr, perm_attr)

    async def predicate(ctx: commands.Context) -> bool:
        if not ctx.guild:
            return False
        if not isinstance(ctx.author, discord.Member):
            return False
        if has_role_perm(ctx.author, perm_name):
            return True
        raise commands.CheckFailure(f"Permission requise : **{perm_name}**")

    return commands.check(predicate)


def staff_or_perm(perm_attr: str):
    """Autorise les rôles staff (admin/gérant/modo) OU la permission custom."""
    staff_roles = {config.ADMIN_ROLE_ID, config.MANAGER_ROLE_ID, config.MOD_ROLE_ID}
    perm_name = getattr(config, perm_attr, perm_attr)

    async def predicate(ctx: commands.Context) -> bool:
        if not ctx.guild or not isinstance(ctx.author, discord.Member):
            return False
        role_ids = {r.id for r in ctx.author.roles}
        if role_ids & staff_roles or ctx.author.id in config.STAFF_WHITELIST_IDS:
            return True
        if has_role_perm(ctx.author, perm_name):
            return True
        raise commands.CheckFailure(f"Permission requise : **{perm_name}** (ou rôle staff)")

    return commands.check(predicate)


async def log_to_channel(bot: commands.Bot, channel_id: int, *,
                         title: str, description: str = "", color: int | None = None,
                         fields: dict | None = None) -> None:
    if not channel_id:
        return
    chan = bot.get_channel(channel_id)
    if chan is None:
        try:
            chan = await bot.fetch_channel(channel_id)
        except discord.HTTPException:
            return
    e = embed(title, description, color=color or config.EMBED_COLOR,
              footer=f"{config.BOT_NAME} • Log")
    for k, v in (fields or {}).items():
        e.add_field(name=k, value=str(v)[:1024], inline=True)
    try:
        await chan.send(embed=e)
    except discord.Forbidden:
        pass


def parse_duration(text: str) -> int | None:
    """'30m', '2h', '3d' -> secondes. None si invalide."""
    text = text.strip().lower()
    units = {"s": 1, "m": 60, "h": 3600, "j": 86400, "d": 86400, "jour": 86400, "semaine": 604800, "w": 604800}
    for suf, mult in sorted(units.items(), key=lambda x: -len(x[0])):
        if text.endswith(suf):
            num = text[: -len(suf)].strip()
            try:
                return int(float(num) * mult)
            except ValueError:
                return None
    try:
        return int(text) * 60  # par défaut : minutes
    except ValueError:
        return None


def humanize_seconds(seconds: float) -> str:
    d, rem = divmod(int(seconds), 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    parts = []
    if d:
        parts.append(f"{d}j")
    if h:
        parts.append(f"{h}h")
    if m and not d:
        parts.append(f"{m}m")
    return " ".join(parts) or f"{int(seconds)}s"
