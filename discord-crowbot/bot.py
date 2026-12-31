# -*- coding: utf-8 -*-
"""
CROWBOT — Bot Discord complet (crowbot-like) pour serveur communauté.
Toute la configuration (token, IDs, salons, rôles, permissions, protection…)
est externalisée dans le fichier .env → voir .env.example.

Lancement :
    pip install -r requirements.txt
    cp .env.example .env   # puis remplir les valeurs
    python bot.py
"""
import asyncio
import logging

import discord
from discord.ext import commands

from config import config
from utils.database import init_db
from utils.helpers import embed

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("crowbot")

COGS = [
    "cogs.sanctions",
    "cogs.absences",
    "cogs.utils_cog",
    "cogs.roles",
    "cogs.protect",
    "cogs.voice",
    "cogs.backup",
    "cogs.help",
]

intents = discord.Intents.default()
intents.members = True          # join/leave, rôles, blacklist à l'arrivée
intents.message_content = True  # anti-spam / snipe / commandes prefix
intents.voice_states = True     # vocaux temporaires & stats

bot = commands.Bot(
    command_prefix=commands.when_mentioned_or(config.PREFIX),
    intents=intents,
    help_command=None,
    case_insensitive=True,
    owner_id=config.OWNER_DISCORD_ID or None,
)


@bot.event
async def on_ready():
    log.info("Connecté en tant que %s (%s)", bot.user, bot.user.id)
    status = config.BOT_STATUS_TEXT.replace("{GUILD_NAME}", config.GUILD_NAME)
    await bot.change_presence(activity=discord.CustomActivity(name=status[:128] or "/help"))
    try:
        synced = await bot.tree.sync(guild=discord.Object(id=config.GUILD_ID) if config.GUILD_ID else None)
        log.info("%s slash commands synchronisées.", len(synced))
    except Exception as e:
        log.warning("Sync slash impossible : %s", e)


@bot.event
async def on_command_error(ctx: commands.Context, error: commands.CommandError):
    from utils.helpers import err_embed
    if isinstance(error, commands.MissingRequiredArgument):
        return await ctx.reply(embed=err_embed(f"Argument manquant : `{error.param.name}`. "
                                               f"Usage : `{config.PREFIX}{ctx.command}`"))
    if isinstance(error, commands.CheckFailure):
        msg = str(error) or "Permission insuffisante."
        return await ctx.reply(embed=err_embed(msg))
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.MemberNotFound):
        return await ctx.reply(embed=err_embed("Membre introuvable."))
    log.exception("Erreur commande %s", ctx.command, exc_info=error)
    await ctx.reply(embed=err_embed(f"Erreur inattendue : `{type(error).__name__}`"))


# ---------- Bienvenue / Au revoir (contenu 100% configurable via .env) ----------
@bot.event
async def on_member_join(member: discord.Member):
    if member.guild.id != config.GUILD_ID and config.GUILD_ID:
        return
    chan = bot.get_channel(config.WELCOME_CHANNEL_ID)
    if chan:
        e = embed(f"Bienvenue chez {config.GUILD_NAME} ! 👑",
                  f"{member.mention} vient de rejoindre le serveur.\n"
                  f"Nous sommes maintenant **{member.guild.member_count}** membres.",
                  thumb=str(member.display_avatar))
        try:
            await chan.send(embed=e)
        except discord.Forbidden:
            pass


@bot.event
async def on_member_remove(member: discord.Member):
    chan = bot.get_channel(config.GOODBYE_CHANNEL_ID)
    if chan:
        try:
            await chan.send(embed=embed("Au revoir 👋",
                                        f"**{member}** a quitté le serveur."))
        except discord.Forbidden:
            pass


async def main():
    if not config.TOKEN or config.TOKEN == "votre_token_de_bot_ici":
        raise SystemExit("❌ DISCORD_TOKEN manquant : copie .env.example en .env et remplis-le.")
    init_db()
    for cog in COGS:
        try:
            await bot.load_extension(cog)
            log.info("Cog chargée : %s", cog)
        except Exception:
            log.exception("Échec du chargement de %s", cog)
    await bot.start(config.TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
