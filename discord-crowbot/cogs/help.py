# -*- coding: utf-8 -*-
"""Cog Help : centre d'aide, commandes par permission, perms/rôles associés."""
import discord
from discord.ext import commands

from config import config
from utils.helpers import embed, err_embed, has_role_perm

# (permission, [commandes]) — calqué sur le modèle 'Gestions / permissions liées aux commandes'
PERM_MATRIX = [
    ("PERM_ABSENCE",     ["absence set", "absence reset", "absences", "avertissements", "helpall", "perms", "serveur pic"]),
    ("PERM_FIND",        ["find", "mutelist", "pic", "serveur banner", "vc"]),
    ("PERM_MODLIGHT",    ["serveur info", "tempmute", "unmute"]),
    ("PERM_SANCTIONS",   ["baninfo", "sanctions"]),
    ("PERM_SNIPE",       ["snipe"]),
    ("PERM_BLACKLIST",   ["bl info"]),
    ("PERM_BLRANK",      ["blrank list"]),
    ("PERM_NICK",        ["nick"]),
    ("PERM_MOVE",        ["mv", "lock", "unlock"]),
    ("PERM_ROLES",       ["addrole", "removerole", "rolemembers"]),
    ("PERM_WARN",        ["avert", "remove_avert"]),
    ("PERM_USER",        ["user"]),
    ("PERM_BLRANK_ADD",  ["blrank add"]),
    ("PERM_RANK",        ["blrank remove", "clear", "derank", "rank"]),
    ("PERM_RENEW",       ["renew"]),
]

CATEGORIES = {
    "📁 Aide": ["help", "helpall", "perms"],
    "📅 Absences": ["absence set", "absence reset", "absences"],
    "⚖️ Sanctions": ["avert", "avertissements", "baninfo", "bl info", "blrank list",
                     "mutelist", "sanctions", "tempmute", "unmute"],
    "🔧 Utilitaires": ["find", "pic", "serveur banner", "serveur info", "serveur pic",
                       "snipe", "vc", "user", "nick", "mv"],
    "🛡️ Rôles & Staff": ["addrole", "removerole", "rank", "derank", "clear", "rolemembers"],
    "🔐 Protection": ["lock", "unlock", "renew", "backup", "backups", "restore", "whitelist"],
}


class Help(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="help")
    async def help_cmd(self, ctx):
        p = config.PREFIX
        lines = []
        for cat, cmds in CATEGORIES.items():
            lines.append(f"**{cat}**")
            lines.append("```" + "\n".join(f"{p}{c}" for c in cmds) + "```")
        e = embed(f"📖 Centre d'aide — {config.BOT_NAME}",
                  "\n".join(lines),
                  footer=f"Préfixe : {p} • Slash : / • {config.GUILD_NAME}")
        await ctx.reply(embed=e)

    @commands.command(name="helpall")
    @commands.is_owner()
    async def helpall(self, ctx):
        lines = []
        for attr, cmds in PERM_MATRIX:
            perm_name = getattr(config, attr, attr)
            lines.append(f"**{perm_name}**\n> ↳ {', '.join(cmds)}")
        await ctx.reply(embed=embed(":book: Commandes par permission", "\n".join(lines)[:3900]))

    @commands.command(name="perms")
    async def perms(self, ctx):
        if not isinstance(ctx.author, discord.Member):
            return
        rows = []
        for attr, cmds in PERM_MATRIX:
            perm_name = getattr(config, attr, attr)
            has = has_role_perm(ctx.author, perm_name)
            icon = "✅" if has else "❌"
            rows.append(f"{icon} **{perm_name}** — {len(cmds)} commande(s)")
        e = embed(":key: Tes permissions", "\n".join(rows),
                  footer=f"Tu es {ctx.author.display_name}")
        await ctx.reply(embed=e, ephemeral=False)


async def setup(bot: commands.Bot):
    await bot.add_cog(Help(bot))
