# -*- coding: utf-8 -*-
"""Cog Protection : anti-raid, anti-spam, anti-link/invite, antinuke, lockdown, whitelist staff."""
import re
import time
from collections import defaultdict, deque
from urllib.parse import urlparse

import discord
from discord.ext import commands, tasks

from config import config
from utils.database import q, one
from utils.helpers import embed, ok_embed, err_embed, perm_check, log_to_channel

INVITE_RE = re.compile(r"(?:discord\.(?:gg|io|me|li)|discord(?:app)?\.com\/invite)\/(\w+)", re.I)
URL_RE = re.compile(r"https?://\S+", re.I)


class Protect(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.join_times: deque = deque(maxlen=100)
        self.msg_times: dict[int, deque] = defaultdict(lambda: deque(maxlen=10))
        self.locked = False
        if config.PROTECT_ENABLED:
            self.raid_watch.start()

    def cog_unload(self):
        if config.PROTECT_ENABLED:
            self.raid_watch.cancel()

    # ---------------- ANTI-RAID (joins massifs) ---------------- #
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if not config.PROTECT_ENABLED:
            return
        ts = time.time()
        self.join_times.append(ts)
        window = [t for t in self.join_times if ts - t <= config.ANTI_RAID_WINDOW_SECONDS]
        if len(window) >= config.ANTI_RAID_JOIN_RATE:
            await self._lockdown(member.guild, f"Anti-raid : {len(window)} joins en {config.ANTI_RAID_WINDOW_SECONDS}s")

    async def _lockdown(self, guild: discord.Guild, reason: str):
        if self.locked or not config.LOCKDOWN_ON_NUKE:
            return
        self.locked = True
        await log_to_channel(self.bot, config.PROTECT_LOG_CHANNEL_ID,
                             title="🚨 LOCKDOWN", description=reason, color=0xED4245)
        for ch in list(guild.text_channels)[:50]:
            try:
                await ch.set_permissions(guild.default_role, send_messages=False)
            except discord.Forbidden:
                pass

    @commands.command(name="unlockall")
    @commands.has_permissions(administrator=True)
    async def unlockall(self, ctx):
        self.locked = False
        for ch in list(ctx.guild.text_channels)[:50]:
            try:
                await ch.set_permissions(ctx.guild.default_role, send_messages=None)
            except discord.Forbidden:
                pass
        await ctx.reply(embed=ok_embed("Serveur déverrouillé."))

    @tasks.loop(seconds=30)
    async def raid_watch(self):
        # auto-unlock si plus d'activité suspecte depuis 5 min
        cutoff = time.time() - 300
        if self.locked and not any(t > cutoff for t in self.join_times):
            self.locked = False

    # ---------------- ANTI-SPAM / ANTI-LINK ---------------- #
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if not config.PROTECT_ENABLED or message.author.bot or not message.guild:
            return
        member: discord.Member = message.author
        if member.id in config.STAFF_WHITELIST_IDS or member.id == config.OWNER_DISCORD_ID:
            return
        role_ids = {r.id for r in member.roles}
        if role_ids & {config.ADMIN_ROLE_ID, config.MANAGER_ROLE_ID, config.MOD_ROLE_ID}:
            return

        # spam flood
        ts = time.time()
        dq = self.msg_times[member.id]
        dq.append(ts)
        recent = sum(1 for t in dq if ts - t <= 5)
        if recent >= config.ANTI_SPAM_MESSAGES_PER_5S:
            await self._auto_mute(message.guild, member, config.ANTI_SPAM_MUTE_MINUTES * 60, "Anti-spam (flood)")
            try:
                await message.delete()
            except discord.Forbidden:
                pass
            return

        # invitations externes
        if config.ANTI_INVITE_ENABLED:
            m = INVITE_RE.search(message.content)
            if m and m.group(1).lower() != (message.guild.vanity_invite_code or "").lower():
                try:
                    await message.delete()
                except discord.Forbidden:
                    pass
                await self._auto_mute(message.guild, member, 600, "Anti-invite (pub Discord)")
                return

        # liens hors whitelist
        if config.ANTI_LINK_ENABLED and config.WHITELIST_DOMAINS:
            for url in URL_RE.findall(message.content):
                host = urlparse(url).netloc.lower()
                if host and not any(host == d or host.endswith("." + d) for d in config.WHITELIST_DOMAINS):
                    try:
                        await message.delete()
                        await message.reply(embed=err_embed("Lien hors whitelist supprimé."), delete_after=6)
                    except discord.Forbidden:
                        pass
                    return

    async def _auto_mute(self, guild: discord.Guild, member: discord.Member, seconds: int, reason: str):
        role = guild.get_role(config.MUTE_ROLE_ID)
        if not role:
            return
        try:
            await member.add_roles(role, reason=reason)
            q("INSERT OR REPLACE INTO mutes (guild_id,user_id,until_ts,reason) VALUES (?,?,?,?)",
              (guild.id, member.id, time.time() + seconds, reason))
            await log_to_channel(self.bot, config.PROTECT_LOG_CHANNEL_ID,
                                 title=":shield: Auto-mute",
                                 fields={"Membre": str(member), "Raison": reason})
        except discord.Forbidden:
            pass

    # ---------------- ANTINUKE (suppressions massives) ---------------- #
    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.TextChannel):
        if not config.ANTINUKE_ENABLED:
            return
        key = f"nuke_{channel.guild.id}"
        rows = q("SELECT value FROM settings WHERE guild_id=? AND key='nuke_ts'", (channel.guild.id,))
        times = [float(x) for x in (rows[0]["value"].split(",") if rows else [])]
        times = [t for t in times if time.time() - t < 20] + [time.time()]
        q("INSERT OR REPLACE INTO settings (guild_id,key,value) VALUES (?,?,?)",
          (channel.guild.id, "nuke_ts", ",".join(map(str, times))))
        if len(times) >= 4:
            await self._lockdown(channel.guild, "Anti-nuke : suppressions massives de salons détectées")

    # ---------------- WHITELIST ADMIN ---------------- #
    @commands.command(name="whitelist")
    @commands.has_permissions(administrator=True)
    async def whitelist(self, ctx, user_id: int = None):
        if user_id is None:
            ids = ", ".join(f"`{i}`" for i in config.STAFF_WHITELIST_IDS) or "—"
            return await ctx.reply(embed=embed(":white_check_mark: Whitelist staff", ids))
        await ctx.reply(embed=ok_embed("Pour ajouter un membre à la whitelist, ajoute son ID dans "
                                       "`STAFF_WHITELIST_IDS` du `.env` puis redémarre le bot."))

    # ---------------- LOCK / UNLOCK salon ---------------- #
    @commands.command(name="lock")
    @perm_check("PERM_LOCK")
    async def lock(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ch.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.reply(embed=ok_embed(f"*#{ch.name}* verrouillé."))

    @commands.command(name="unlock")
    @perm_check("PERM_LOCK")
    async def unlock(self, ctx, channel: discord.TextChannel = None):
        ch = channel or ctx.channel
        await ch.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.reply(embed=ok_embed(f"*#{ch.name}* déverrouillé."))

    # ---------------- RENEW (relance invitation / vanity) ---------------- #
    @commands.command(name="renew")
    @perm_check("PERM_RENEW")
    async def renew(self, ctx):
        try:
            inv = await ctx.channel.create_invite(max_age=0, max_uses=0, reason="Renew")
            await ctx.reply(embed=ok_embed(f"Nouvelle invitation : {inv.url}"))
        except discord.Forbidden:
            await ctx.reply(embed=err_embed("Je ne peux pas créer d'invitation ici."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Protect(bot))
