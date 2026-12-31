# -*- coding: utf-8 -*-
"""Cog Vocal : salons vocaux temporaires + salon de stats vocales dynamique."""
import discord
from discord.ext import commands, tasks

from config import config
from utils.helpers import embed, ok_embed, err_embed


class Voice(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.temp_vcs: set[int] = set()
        if config.VC_STATS_CHANNEL_ID:
            self.vc_stats_loop.start()

    def cog_unload(self):
        self.vc_stats_loop.cancel()

    # ---------------- VC temporaires ---------------- #
    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState,
                                    after: discord.VoiceState):
        if not config.TEMPVC_CATEGORY_ID:
            return
        cat = member.guild.get_channel(config.TEMPVC_CATEGORY_ID)
        if not isinstance(cat, discord.CategoryChannel):
            return

        # création quand un membre rejoint un salon '➕ Créer' dans la catégorie
        joined = after.channel
        if joined and joined.category_id == cat.id and "créer" in joined.name.lower():
            overwrites = {
                member.guild.default_role: discord.PermissionOverwrite(view_channel=True),
                member: discord.PermissionOverwrite(view_channel=True, connect=True,
                                                    speak=True, mute_members=True,
                                                    deafen_members=True, move_members=True),
            }
            vc = await member.guild.create_voice_channel(
                name=f"┃ {member.display_name}", category=cat, overwrites=overwrites)
            self.temp_vcs.add(vc.id)
            await member.move_to(vc)

        # suppression du temp vc vide
        left = before.channel
        if left and left.id in self.temp_vcs and not left.members:
            try:
                await left.delete(reason="Salon temporaire vide")
                self.temp_vcs.discard(left.id)
            except discord.Forbidden:
                pass

    # ---------------- Stats vocales dynamiques ---------------- #
    @tasks.loop(minutes=5)
    async def vc_stats_loop(self):
        chan = self.bot.get_channel(config.VC_STATS_CHANNEL_ID)
        if chan is None or not isinstance(chan, (discord.TextChannel, discord.Thread)):
            return
        guild = chan.guild
        members = [m for c in guild.voice_channels for m in c.members]
        e = embed(":loud_sound: Membres en vocal",
                  f"**{len(members)}** personne(s) en vocal\n" +
                  "\n".join(f"*{c.name}* : {len(c.members)}" for c in guild.voice_channels if c.members)[:1000])
        try:
            msgs = [m async for m in chan.history(limit=1)]
            if msgs and msgs[0].author == self.bot.user:
                await msgs[0].edit(embed=e)
            else:
                await chan.send(embed=e)
        except discord.Forbidden:
            pass

    @vc_stats_loop.before_loop
    async def _wait_ready(self):
        await self.bot.wait_until_ready()


async def setup(bot: commands.Bot):
    await bot.add_cog(Voice(bot))
