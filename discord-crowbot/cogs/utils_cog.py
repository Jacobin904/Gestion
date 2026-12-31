# -*- coding: utf-8 -*-
"""Cog Utilitaires : profils, find, pic, serveur, snipe, vc, nick, mv, user."""
import time
import discord
from discord.ext import commands

from config import config
from utils.database import q, one, now
from utils.helpers import embed, ok_embed, err_embed, perm_check, staff_or_perm


class Utils(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.snipes: dict[int, dict] = {}  # channel_id -> {user, content, ts}

    # ---------------- SNYPE ---------------- #
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        self.snipes[message.channel.id] = {
            "user": message.author,
            "content": message.content or "(contenu vide / attachement)",
            "ts": time.time(),
        }

    @commands.command(name="snipe")
    @perm_check("PERM_SNIPE")
    async def snipe(self, ctx):
        s = self.snipes.get(ctx.channel.id)
        if not s or time.time() - s["ts"] > config.SNIPE_TTL_SECONDS:
            return await ctx.reply(embed=err_embed("Aucun message supprimé récent ici."))
        e = embed(":crosshair: Snipe", f"**{s['user']}** a supprimé :\n> {s['content'][:1500]}",
                  footer=f"Il y a {int(time.time() - s['ts'])}s")
        await ctx.reply(embed=e)

    # ---------------- FIND (vocal) ---------------- #
    @commands.command(name="find")
    @perm_check("PERM_FIND")
    async def find(self, ctx, pseudo: str = None):
        vcs = [c for c in ctx.guild.voice_channels if c.members]
        if not vcs:
            return await ctx.reply(embed=ok_embed("Personne en vocal."))
        lines = []
        for vc in vcs:
            for m in vc.members:
                if pseudo and pseudo.lower() not in m.display_name.lower():
                    continue
                lines.append(f"• **{m.display_name}** dans *{vc.name}*")
        await ctx.reply(embed=embed(":mag: En vocal", "\n".join(lines)[:3900] or "Aucun résultat."))

    # ---------------- PIC / AVATAR ---------------- #
    @commands.command(name="pic", aliases=["avatar"])
    @perm_check("PERM_FIND")
    async def pic(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        await ctx.reply(embed=embed(f"Avatar — {m.display_name}", thumb=str(m.display_avatar),
                                    description=f"[Lien]({m.display_avatar.url})"))

    # ---------------- SERVEUR ---------------- #
    @commands.group(name="serveur", aliases=["server"], invoke_without_command=True)
    async def serveur(self, ctx):
        g = ctx.guild
        e = embed(f":crown: {g.name}",
                  f"**Membres :** {g.member_count}\n**Créé le :** <t:{int(g.created_at.timestamp())}:F>\n"
                  f"**Boosts :** {g.premium_subscription_count} (niveau {g.premium_tier})\n"
                  f"**Owner :** {g.owner.mention if g.owner else '?'}",
                  thumb=str(g.icon or ctx.me.display_avatar))
        await ctx.reply(embed=e)

    @serveur.command(name="info")
    @perm_check("PERM_MODLIGHT")
    async def serveur_info(self, ctx):
        g = ctx.guild
        text = sum(1 for c in g.text_channels)
        voice = sum(1 for c in g.voice_channels)
        roles = len(g.roles)
        online = sum(1 for m in g.members if m.status != discord.Status.offline)
        e = embed(f":information_source: {g.name} — Infos",
                  f"**ID :** `{g.id}`\n**Membres :** {g.member_count} ({online} en ligne)\n"
                  f"**Salons :** {text} textes / {voice} vocaux\n"
                  f"**Rôles :** {roles}\n**Boosts :** {g.premium_subscription_count} (Niv. {g.premium_tier})\n"
                  f"**Créé :** <t:{int(g.created_at.timestamp())}:F>")
        await ctx.reply(embed=e)

    @serveur.command(name="banner")
    @perm_check("PERM_FIND")
    async def serveur_banner(self, ctx):
        try:
            b = await ctx.guild.fetch_banner()
        except discord.NotFound:
            return await ctx.reply(embed=err_embed("Ce serveur n'a pas de bannière."))
        e = embed(f"Bannière — {ctx.guild.name}", description=f"[Lien]({b.url})", color=b.color.to_rgb())
        e.set_image(url=b.url)
        await ctx.reply(embed=e)

    @serveur.command(name="pic")
    @perm_check("PERM_ABSENCE")
    async def serveur_pic(self, ctx):
        if not ctx.guild.icon:
            return await ctx.reply(embed=err_embed("Pas d'icône."))
        await ctx.reply(embed=embed("Icône du serveur", thumb=str(ctx.guild.icon)))

    # ---------------- VC STATS ---------------- #
    @commands.command(name="vc", aliases=["vstats"])
    @perm_check("PERM_FIND")
    async def vc_stats(self, ctx):
        members = [m for c in ctx.guild.voice_channels for m in c.members]
        boosted = len([r for r in ctx.guild.roles if r.id == config.BOOSTER_ROLE_ID]) if config.BOOSTER_ROLE_ID else 0
        channels = [f"*{c.name}* : {len(c.members)}" for c in ctx.guild.voice_channels if c.members]
        e = embed(":loud_sound: Stats vocales",
                  f"**En vocal :** {len(members)}\n**Salons actifs :** {len(channels)}\n\n" + "\n".join(channels[:20]))
        await ctx.reply(embed=e)

    # ---------------- NICK ---------------- #
    @commands.command(name="nick")
    @perm_check("PERM_NICK")
    async def nick(self, ctx, member: discord.Member, *, new_nick: str):
        await member.edit(nick=new_nick[:32], reason=f"Nick par {ctx.author}")
        await ctx.reply(embed=ok_embed(f"Pseudo de **{member}** changé en `{new_nick[:32]}`."))

    # ---------------- MOVE ---------------- #
    @commands.command(name="mv")
    @perm_check("PERM_MOVE")
    async def move(self, ctx, member: discord.Member, *, channel: discord.VoiceChannel):
        if not member.voice or not member.voice.channel:
            return await ctx.reply(embed=err_embed("Ce membre n'est pas en vocal."))
        await member.move_to(channel)
        await ctx.reply(embed=ok_embed(f"**{member}** déplacé dans *{channel.name}*."))

    # ---------------- USER INFO ---------------- #
    @commands.command(name="user", aliases=["ui", "profil"])
    @perm_check("PERM_USER")
    async def user_info(self, ctx, member: discord.Member = None):
        m = member or ctx.author
        roles = " ".join(r.mention for r in sorted(m.roles, key=lambda r: r.position, reverse=True)[:6]) or "—"
        warns = one("SELECT COUNT(*) c FROM warnings WHERE guild_id=? AND user_id=? AND active=1 AND expires_at>?",
                    (ctx.guild.id, m.id, now()))["c"]
        e = embed(f":bust_in_silhouette: {m.display_name}",
                  f"**ID :** `{m.id}`\n**Compte :** <t:{int(m.created_at.timestamp())}:F>\n"
                  f"**Arrivé :** <t:{int(m.joined_at.timestamp())}:F>\n"
                  f"**Avertissements :** {warns}\n**Rôles :** {roles}",
                  thumb=str(m.display_avatar))
        await ctx.reply(embed=e)

    # ---------------- ROLE MEMBERS ---------------- #
    @commands.command(name="rolemembers", aliases=["rm"])
    @perm_check("PERM_ROLES")
    async def rolemembers(self, ctx, *, role: discord.Role):
        members = [m for m in ctx.guild.members if role in m.roles]
        names = ", ".join(m.mention for m in members[:40])
        await ctx.reply(embed=embed(f":busts: {role.name} ({len(members)})", names or "Aucun membre."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Utils(bot))
