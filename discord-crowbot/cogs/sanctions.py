# -*- coding: utf-8 -*-
"""Cog Sanctions : avertissements, mute/tempmute/unmute, ban, blacklist, blrank, historique."""
import time
import discord
from discord.ext import commands, tasks

from config import config
from utils.database import q, one, now
from utils.helpers import embed, ok_embed, err_embed, perm_check, staff_or_perm, log_to_channel, parse_duration, humanize_seconds


class Sanctions(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.unmute_loop.start()

    def cog_unload(self):
        self.unmute_loop.cancel()

    # ------------------------------------------------------------------ #
    #  AVERTISSEMENTS
    # ------------------------------------------------------------------ #
    @commands.command(name="avert", aliases=["warn"])
    @staff_or_perm("PERM_WARN")
    async def warn(self, ctx, member: discord.Member, *, reason: str = "Non précisé"):
        if member.id == ctx.author.id:
            return await ctx.reply(embed=err_embed("Tu ne peux pas t'avertir toi-même."))
        ts = now()
        expires = ts + config.WARN_EXPIRE_DAYS * 86400
        q("INSERT INTO warnings (guild_id,user_id,mod_id,reason,created_at,expires_at) VALUES (?,?,?,?,?,?)",
          (ctx.guild.id, member.id, ctx.author.id, reason, ts, expires))
        count = one("SELECT COUNT(*) c FROM warnings WHERE guild_id=? AND user_id=? AND active=1 AND expires_at>?",
                    (ctx.guild.id, member.id, ts))["c"]
        await log_to_channel(self.bot, config.SANCTION_LOG_CHANNEL_ID,
                             title=":warning: Avertissement",
                             fields={"Membre": str(member), "Modo": str(ctx.author),
                                     "Raison": reason, "Total": f"{count} avertissement(s)"})
        e = ok_embed(f"**{member}** a reçu un avertissement.\nRaison : {reason}\nTotal : **{count}**")
        await ctx.reply(embed=e)
        try:
            await member.send(embed=embed(":warning: Avertissement",
                                          f"Tu as été averti sur **{ctx.guild.name}**\nRaison : {reason}",
                                          color=0xFEE75C))
        except discord.Forbidden:
            pass
        # seuils automatiques
        if count == config.WARN_MUTE_THRESHOLD:
            await self._apply_mute(ctx.guild, member, 3600, "Seuil d'avertissements atteint")
        elif count == config.WARN_BAN_THRESHOLD:
            await member.ban(reason=f"Seuil d'avertissements atteint ({count})")
            await log_to_channel(self.bot, config.SANCTION_LOG_CHANNEL_ID,
                                 title=":hammer: Ban automatique (seuil)", fields={"Membre": str(member)})

    @commands.command(name="remove_avert", aliases=["delwarn", "unwarn"])
    @staff_or_perm("PERM_WARN")
    async def remove_warn(self, ctx, member: discord.Member, warn_id: int):
        r = one("SELECT * FROM warnings WHERE id=? AND guild_id=? AND user_id=?", (warn_id, ctx.guild.id, member.id))
        if not r:
            return await ctx.reply(embed=err_embed(f"Aucun avertissement **#{warn_id}** pour {member}."))
        q("UPDATE warnings SET active=0 WHERE id=?", (warn_id,))
        await ctx.reply(embed=ok_embed(f"Avertissement #{warn_id} de **{member}** retiré."))

    @commands.command(name="avertissements", aliases=["warnings"])
    @perm_check("PERM_ABSENCE")
    async def list_warnings(self, ctx, member: discord.Member):
        rows = q("SELECT * FROM warnings WHERE guild_id=? AND user_id=? AND active=1 AND expires_at>? ORDER BY created_at DESC",
                 (ctx.guild.id, member.id, now()))
        if not rows:
            return await ctx.reply(embed=ok_embed(f"**{member}** n'a aucun avertissement actif."))
        lines = [f"`#{r['id']}` • <t:{int(r['created_at'])}:R> — {r['reason']} (par <@{r['mod_id']}>)" for r in rows[:10]]
        await ctx.reply(embed=embed(f":clipboard: Avertissements de {member.display_name}", "\n".join(lines)))

    # ------------------------------------------------------------------ #
    #  MUTE / UNMUTE
    # ------------------------------------------------------------------ #
    async def _apply_mute(self, guild: discord.Guild, member: discord.Member, seconds: int, reason: str):
        role = guild.get_role(config.MUTE_ROLE_ID)
        if not role:
            return False
        await member.add_roles(role, reason=f"Mute {humanize_seconds(seconds)} — {reason}")
        until = now() + seconds
        q("INSERT OR REPLACE INTO mutes (guild_id,user_id,until_ts,reason) VALUES (?,?,?,?)",
          (guild.id, member.id, until, reason))
        return True

    @commands.command(name="tempmute", aliases=["tmute"])
    @staff_or_perm("PERM_MODLIGHT")
    async def tempmute(self, ctx, member: discord.Member, duration: str = None, *, reason: str = "Non précisé"):
        secs = parse_duration(duration) if duration else config.DEFAULT_TEMPDMUTE_HOURS * 3600
        if not secs:
            return await ctx.reply(embed=err_embed("Durée invalide. Exemples : `30m`, `2h`, `3j`"))
        if not await self._apply_mute(ctx.guild, member, secs, reason):
            return await ctx.reply(embed=err_embed(f"Rôle mute introuvable (ID `{config.MUTE_ROLE_ID}`) — vérifie le `.env`."))
        await log_to_channel(self.bot, config.SANCTION_LOG_CHANNEL_ID,
                             title=":mic_off: Mute",
                             fields={"Membre": str(member), "Modo": str(ctx.author),
                                     "Durée": humanize_seconds(secs), "Raison": reason})
        await ctx.reply(embed=ok_embed(f"**{member}** est mute pour **{humanize_seconds(secs)}**.\nRaison : {reason}"))

    @commands.command(name="mute")
    @staff_or_perm("PERM_MODLIGHT")
    async def mute(self, ctx, member: discord.Member, *, reason: str = "Non précisé"):
        await self.tempmute(ctx, member, "9999j", reason=reason)

    @commands.command(name="unmute")
    @staff_or_perm("PERM_MODLIGHT")
    async def unmute(self, ctx, member: discord.Member):
        role = ctx.guild.get_role(config.MUTE_ROLE_ID)
        if role and role in member.roles:
            await member.remove_roles(role, reason=f"Unmute par {ctx.author}")
        q("DELETE FROM mutes WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await ctx.reply(embed=ok_embed(f"**{member}** n'est plus mute."))

    @commands.command(name="mutelist")
    @perm_check("PERM_FIND")
    async def mutelist(self, ctx):
        rows = q("SELECT * FROM mutes WHERE guild_id=? AND until_ts>?", (ctx.guild.id, now()))
        if not rows:
            return await ctx.reply(embed=ok_embed("Aucun membre mute actuellement."))
        lines = [f"<@{r['user_id']}> • reste **{humanize_seconds(r['until_ts'] - now())}** — {r['reason']}" for r in rows]
        await ctx.reply(embed=embed(":mic_off: Mutes actifs", "\n".join(lines)[:4000]))

    @tasks.loop(minutes=1)
    async def unmute_loop(self):
        rows = q("SELECT * FROM mutes WHERE until_ts<=?", (now(),))
        for r in rows:
            guild = self.bot.get_guild(r["guild_id"])
            if not guild:
                continue
            member = guild.get_member(r["user_id"])
            role = guild.get_role(config.MUTE_ROLE_ID)
            if member and role and role in member.roles:
                await member.remove_roles(role, reason="Mute expiré")
            q("DELETE FROM mutes WHERE guild_id=? AND user_id=?", (r["guild_id"], r["user_id"]))

    # ------------------------------------------------------------------ #
    #  BAN / BANINFO / SANCTIONS
    # ------------------------------------------------------------------ #
    @commands.command(name="ban")
    @staff_or_perm("PERM_SANCTIONS")
    async def ban(self, ctx, member: discord.Member, *, reason: str = "Non précisé"):
        entry = await ctx.guild.fetch_ban(member)  # vérifie que le bot peut voir le ban
        await member.ban(reason=f"{reason} | par {ctx.author}", delete_message_days=1)
        q("INSERT INTO sanctions (guild_id,user_id,mod_id,action,reason,duration,created_at) VALUES (?,?,?,?,?,?,?)",
          (ctx.guild.id, member.id, ctx.author.id, "ban", reason, "permanent", now()))
        await log_to_channel(self.bot, config.SANCTION_LOG_CHANNEL_ID,
                             title=":hammer: Ban",
                             fields={"Membre": str(member), "Modo": str(ctx.author), "Raison": reason})
        await ctx.reply(embed=ok_embed(f"**{member}** a été banni. Raison : {reason}"))

    @commands.command(name="unban")
    @staff_or_perm("PERM_SANCTIONS")
    async def unban(self, ctx, user_id: int, *, reason: str = "Non précisé"):
        try:
            await ctx.guild.unban(discord.Object(id=user_id), reason=f"{reason} | par {ctx.author}")
            await ctx.reply(embed=ok_embed(f"<@{user_id}> a été débanni. Raison : {reason}"))
        except discord.NotFound:
            await ctx.reply(embed=err_embed("Cet utilisateur n'est pas banni."))

    @commands.command(name="baninfo")
    @perm_check("PERM_SANCTIONS")
    async def baninfo(self, ctx, user_id: int):
        try:
            entry = await ctx.guild.fetch_ban(discord.Object(id=user_id))
        except discord.NotFound:
            return await ctx.reply(embed=err_embed("Ce membre n'est pas banni."))
        row = one("SELECT * FROM sanctions WHERE guild_id=? AND user_id=? AND action='ban' ORDER BY created_at DESC LIMIT 1",
                  (ctx.guild.id, user_id))
        desc = (f"**Modérateur :** {entry.user if entry.user else 'Inconnu'}\n"
                f"**Raison du ban Discord :** {entry.reason or 'Non précisée'}")
        if row:
            desc += f"\n**Sanction enregistrée :** <@{row['mod_id']}> — {row['reason']} (<t:{int(row['created_at'])}:R>)"
        await ctx.reply(embed=embed(f":file_folder: Infos ban — {user_id}", desc))

    @commands.command(name="sanctions")
    @perm_check("PERM_SANCTIONS")
    async def sanctions(self, ctx, member: discord.Member):
        rows = q("SELECT * FROM sanctions WHERE guild_id=? AND user_id=? ORDER BY created_at DESC LIMIT 15",
                 (ctx.guild.id, member.id))
        if not rows:
            return await ctx.reply(embed=ok_embed(f"Aucune sanction pour **{member}**."))
        lines = [f"`{r['action']}` • <t:{int(r['created_at'])}:R> — {r['reason']} (par <@{r['mod_id']}>)" for r in rows]
        await ctx.reply(embed=embed(f":clock: Historique sanctions — {member.display_name}", "\n".join(lines)[:4000]))

    # ------------------------------------------------------------------ #
    #  BLACKLIST
    # ------------------------------------------------------------------ #
    @commands.group(name="bl", invoke_without_command=True)
    @perm_check("PERM_BLACKLIST")
    async def bl(self, ctx):
        await ctx.reply(embed=err_embed("Utilise `/bl info <membre>` ou `-bl info <membre>`."))

    @bl.command(name="info")
    @perm_check("PERM_BLACKLIST")
    async def bl_info(self, ctx, user_id: int):
        r = one("SELECT * FROM blacklist WHERE guild_id=? AND user_id=?", (ctx.guild.id, user_id))
        if not r:
            return await ctx.reply(embed=ok_embed(f"<@{user_id}> n'est pas blacklisté."))
        await ctx.reply(embed=embed(":no_entry_sign: Blacklist",
                                    f"**Utilisateur :** <@{user_id}> (`{user_id}`)\n"
                                    f"**Par :** <@{r['mod_id']}>\n**Raison :** {r['reason']}\n"
                                    f"**Depuis :** <t:{int(r['created_at'])}:F>"))

    @bl.command(name="add")
    @staff_or_perm("PERM_BLACKLIST")
    async def bl_add(self, ctx, user_id: int, *, reason: str = "Non précisé"):
        q("INSERT OR REPLACE INTO blacklist (guild_id,user_id,mod_id,reason,created_at) VALUES (?,?,?,?,?)",
          (ctx.guild.id, user_id, ctx.author.id, reason, now()))
        role = ctx.guild.get_role(config.BLACKLIST_ROLE_ID)
        member = ctx.guild.get_member(user_id)
        if member and role:
            await member.add_roles(role, reason="Blacklist")
            try:
                await member.ban(reason=f"Blacklist : {reason}")
            except discord.Forbidden:
                pass
        await log_to_channel(self.bot, config.SANCTION_LOG_CHANNEL_ID,
                             title=":no_entry_sign: Blacklist",
                             fields={"Utilisateur": str(user_id), "Par": str(ctx.author), "Raison": reason})
        await ctx.reply(embed=ok_embed(f"`{user_id}` blacklisté. Raison : {reason}"))

    @bl.command(name="remove")
    @staff_or_perm("PERM_BLACKLIST")
    async def bl_remove(self, ctx, user_id: int):
        r = one("SELECT * FROM blacklist WHERE guild_id=? AND user_id=?", (ctx.guild.id, user_id))
        if not r:
            return await ctx.reply(embed=err_embed("Cet utilisateur n'est pas blacklisté."))
        q("DELETE FROM blacklist WHERE guild_id=? AND user_id=?", (ctx.guild.id, user_id))
        await ctx.reply(embed=ok_embed(f"`{user_id}` retiré de la blacklist."))

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        r = one("SELECT * FROM blacklist WHERE guild_id=? AND user_id=?", (member.guild.id, member.id))
        if r:
            try:
                await member.ban(reason=f"Blacklist : {r['reason']}")
            except discord.Forbidden:
                pass

    # ------------------------------------------------------------------ #
    #  BLRANK (grades blacklistés)
    # ------------------------------------------------------------------ #
    @commands.group(name="blrank", invoke_without_command=True)
    @perm_check("PERM_BLRANK")
    async def blrank(self, ctx):
        await ctx.reply(embed=err_embed("Sous-commandes : `list`, `add`, `remove`."))

    @blrank.command(name="list")
    @perm_check("PERM_BLRANK")
    async def blrank_list(self, ctx):
        rows = q("SELECT rank_name FROM blrank WHERE guild_id=?", (ctx.guild.id,))
        if not rows:
            return await ctx.reply(embed=ok_embed("Aucun grade blacklisté."))
        await ctx.reply(embed=embed(":scroll: Grades blacklistés", ", ".join(f"**{r['rank_name']}**" for r in rows)))

    @blrank.command(name="add")
    @perm_check("PERM_BLRANK_ADD")
    async def blrank_add(self, ctx, *, rank: discord.Role):
        q("INSERT OR REPLACE INTO blrank (guild_id,rank_name) VALUES (?,?)", (ctx.guild.id, rank.name))
        await ctx.reply(embed=ok_embed(f"Grade **{rank.name}** blacklisté."))

    @blrank.command(name="remove")
    @perm_check("PERM_RANK")
    async def blrank_remove(self, ctx, *, rank: discord.Role):
        q("DELETE FROM blrank WHERE guild_id=? AND rank_name=?", (ctx.guild.id, rank.name))
        await ctx.reply(embed=ok_embed(f"Grade **{rank.name}** retiré de la blrank."))

    # ------------------------------------------------------------------ #
    #  HISTORIQUE GLOBAL
    # ------------------------------------------------------------------ #
    @commands.command(name="clearsanctions")
    @commands.has_permissions(administrator=True)
    async def clearsanctions(self, ctx, member: discord.Member):
        q("UPDATE warnings SET active=0 WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        q("DELETE FROM mutes WHERE guild_id=? AND user_id=?", (ctx.guild.id, member.id))
        await ctx.reply(embed=ok_embed(f"Sanctions actives effacées pour **{member}**."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Sanctions(bot))
