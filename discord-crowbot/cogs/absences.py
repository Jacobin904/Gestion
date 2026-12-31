# -*- coding: utf-8 -*-
"""Cog Absences : déposer / consulter / annuler une absence staff."""
import datetime as dt
import discord
from discord import app_commands
from discord.ext import commands

from config import config
from utils.database import q, one, now
from utils.helpers import embed, ok_embed, err_embed, perm_check, log_to_channel


def _to_ts(text: str) -> float | None:
    """Accepte 'YYYY-MM-DD' ou un timestamp Discord <t:...>."""
    text = text.strip().strip("<>").split(":")[0] if text.startswith("<t:") else text.strip()
    try:
        d = dt.datetime.fromisoformat(text)
        return d.replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        return None


class Absences(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ---------------- Slash ---------------- #
    @app_commands.command(name="absence", description="Gérer les absences du staff")
    @app_commands.describe(action="Action à effectuer", date="Date de retour (AAAA-MM-JJ)", raison="Raison de l'absence")
    @app_commands.choices(action=[
        app_commands.Choice(name="set", value="set"),
        app_commands.Choice(name="reset", value="reset"),
    ])
    @perm_check("PERM_ABSENCE")
    async def absence_slash(self, inter: discord.Interaction, action: str, date: str = None, *, raison: str = "Non précisé"):
        if action == "reset":
            r = one("SELECT * FROM absences WHERE guild_id=? AND user_id=? AND active=1", (inter.guild.id, inter.user.id))
            if not r:
                return await inter.response.send_message(embed=err_embed("Tu n'as aucune absence en cours."), ephemeral=True)
            q("UPDATE absences SET active=0 WHERE id=?", (r["id"],))
            return await inter.response.send_message(embed=ok_embed("Ton absence a été annulée."))
        if not date:
            return await inter.response.send_message(embed=err_embed("Indique une date de retour (`AAAA-MM-JJ`)."), ephemeral=True)
        end = _to_ts(date)
        if not end:
            return await inter.response.send_message(embed=err_embed("Date invalide. Format : `2027-01-15`"), ephemeral=True)
        days = int((end - now()) // 86400) + 1
        if days < 1 or days > config.ABSENCE_MAX_DAYS:
            return await inter.response.send_message(
                embed=err_embed(f"Durée invalide (max {config.ABSENCE_MAX_DAYS} jours)."), ephemeral=True)
        q("INSERT INTO absences (guild_id,user_id,start_ts,end_ts,reason) VALUES (?,?,?,?,?)",
          (inter.guild.id, inter.user.id, now(), end, raison))
        await log_to_channel(self.bot, config.ABSENCE_LOG_CHANNEL_ID,
                             title=":calendar: Absence déposée",
                             fields={"Staff": str(inter.user), "Retour": f"<t:{int(end)}:D>", "Raison": raison})
        await inter.response.send_message(embed=ok_embed(f"Absence enregistrée jusqu'au **<t:{int(end)}:D>**."))

    @app_commands.command(name="absences", description="Consulter l'historique d'absences d'un staff")
    @perm_check("PERM_ABSENCE")
    async def absences_slash(self, inter: discord.Interaction, membre: discord.Member = None):
        await self._show_absences(inter, membre or inter.user)

    async def _show_absences(self, ctx_or_inter, member: discord.Member):
        gid = ctx_or_inter.guild.id
        rows = q("SELECT * FROM absences WHERE guild_id=? AND user_id=? ORDER BY start_ts DESC LIMIT 10", (gid, member.id))
        current = one("SELECT * FROM absences WHERE guild_id=? AND user_id=? AND active=1 AND end_ts>?", (gid, member.id, now()))
        if not rows:
            msg = f"**{member.display_name}** n'a aucune absence enregistrée."
        else:
            lines = []
            for r in rows:
                status = "🟢 en cours" if (current and r["id"] == current["id"]) else ("✅ terminée" if r["end_ts"] < now() else "⏳ planifiée")
                lines.append(f"• <t:{int(r['start_ts'])}:D> → <t:{int(r['end_ts'])}:D> — {r['reason']} [{status}]")
            msg = "\n".join(lines)
        e = embed(f":calendar_days: Absences — {member.display_name}", msg[:3800], thumb=str(member.display_avatar))
        if isinstance(ctx_or_inter, discord.Interaction):
            await ctx_or_inter.response.send_message(embed=e)
        else:
            await ctx_or_inter.reply(embed=e)

    # ---------------- Prefix ---------------- #
    @commands.group(name="absence", invoke_without_command=True)
    @perm_check("PERM_ABSENCE")
    async def absence(self, ctx):
        await ctx.reply(embed=err_embed(
            f"Utilise `{config.PREFIX}absence set <AAAA-MM-JJ> [raison]` ou `{config.PREFIX}absence reset`."))

    @absence.command(name="set")
    @perm_check("PERM_ABSENCE")
    async def absence_set(self, ctx, date: str, *, raison: str = "Non précisé"):
        end = _to_ts(date)
        if not end:
            return await ctx.reply(embed=err_embed("Date invalide. Format : `2027-01-15`"))
        days = int((end - now()) // 86400) + 1
        if days < 1 or days > config.ABSENCE_MAX_DAYS:
            return await ctx.reply(embed=err_embed(f"Durée invalide (max {config.ABSENCE_MAX_DAYS} jours)."))
        q("INSERT INTO absences (guild_id,user_id,start_ts,end_ts,reason) VALUES (?,?,?,?,?)",
          (ctx.guild.id, ctx.author.id, now(), end, raison))
        await log_to_channel(self.bot, config.ABSENCE_LOG_CHANNEL_ID,
                             title=":calendar: Absence déposée",
                             fields={"Staff": str(ctx.author), "Retour": f"<t:{int(end)}:D>", "Raison": raison})
        await ctx.reply(embed=ok_embed(f"Absence enregistrée jusqu'au **<t:{int(end)}:D>**."))

    @absence.command(name="reset")
    @perm_check("PERM_ABSENCE")
    async def absence_reset(self, ctx):
        r = one("SELECT * FROM absences WHERE guild_id=? AND user_id=? AND active=1", (ctx.guild.id, ctx.author.id))
        if not r:
            return await ctx.reply(embed=err_embed("Tu n'as aucune absence en cours."))
        q("UPDATE absences SET active=0 WHERE id=?", (r["id"],))
        await ctx.reply(embed=ok_embed("Ton absence a été annulée."))

    @commands.command(name="absences")
    @perm_check("PERM_ABSENCE")
    async def absences(self, ctx, membre: discord.Member = None):
        await self._show_absences(ctx, membre or ctx.author)


async def setup(bot: commands.Bot):
    # NB : la synchronisation des slash commands est faite dans on_ready (bot.py)
    await bot.add_cog(Absences(bot))
