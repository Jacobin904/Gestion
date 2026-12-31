# -*- coding: utf-8 -*-
"""Cog Rôles : addrole, removerole, rank, derank, autorôle, anti-grades blacklistés."""
import discord
from discord.ext import commands

from config import config
from utils.database import q, one
from utils.helpers import embed, ok_embed, err_embed, perm_check, staff_or_perm


class Roles(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="addrole", aliases=["give"])
    @perm_check("PERM_ROLES")
    async def addrole(self, ctx, member: discord.Member, *, role: discord.Role):
        if role.position >= ctx.author.top_role.position or role >= ctx.me.top_role:
            return await ctx.reply(embed=err_embed("Tu ne peux pas donner un rôle supérieur au tien ou au mien."))
        if one("SELECT * FROM blrank WHERE guild_id=? AND rank_name=?", (ctx.guild.id, role.name)):
            return await ctx.reply(embed=err_embed(f"Le grade **{role.name}** est blacklisté (`blrank`)."))
        await member.add_roles(role, reason=f"Donné par {ctx.author}")
        await ctx.reply(embed=ok_embed(f"**{role.name}** ajouté à {member}."))

    @commands.command(name="removerole", aliases=["takeroles", "takerole"])
    @perm_check("PERM_ROLES")
    async def removerole(self, ctx, member: discord.Member, *, role: discord.Role):
        if role not in member.roles:
            return await ctx.reply(embed=err_embed(f"{member} n'a pas ce rôle."))
        if role.position >= ctx.author.top_role.position or role >= ctx.me.top_role:
            return await ctx.reply(embed=err_embed("Hiérarchie de rôles insuffisante."))
        await member.remove_roles(role, reason=f"Retiré par {ctx.author}")
        await ctx.reply(embed=ok_embed(f"**{role.name}** retiré de {member}."))

    @commands.command(name="rank")
    @perm_check("PERM_RANK")
    async def rank(self, ctx, member: discord.Member, *, role: discord.Role):
        """Promouvoir : retire les anciens grades RANK_ROLE_IDS puis ajoute le nouveau."""
        if role.id not in config.RANK_ROLE_IDS:
            return await ctx.reply(embed=err_embed("Ce rôle ne fait pas partie des grades configurés (`RANK_ROLE_IDS`)."))
        for rid in config.RANK_ROLE_IDS:
            r = ctx.guild.get_role(rid)
            if r and r in member.roles and r.id != role.id:
                await member.remove_roles(r, reason="Changement de grade")
        await member.add_roles(role, reason=f"Promu par {ctx.author}")
        await ctx.reply(embed=ok_embed(f"{member} est maintenant **{role.name}**."))

    @commands.command(name="derank")
    @perm_check("PERM_RANK")
    async def derank(self, ctx, member: discord.Member):
        removed = []
        for rid in config.RANK_ROLE_IDS:
            r = ctx.guild.get_role(rid)
            if r and r in member.roles:
                await member.remove_roles(r, reason=f"Derank par {ctx.author}")
                removed.append(r.name)
        if not removed:
            return await ctx.reply(embed=err_embed(f"{member} n'a aucun grade."))
        await ctx.reply(embed=ok_embed(f"Grades retirés à {member} : {', '.join(removed)}"))

    # ---------------- Autorôle + contrôle blrank à l'arrivée ---------------- #
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        # bloquer les grades blacklistés déjà présents via liens/nitro etc.
        blocked = one("SELECT * FROM blrank WHERE guild_id=? AND rank_name=?", (member.guild.id, ""))
        for rid in config.AUTOROLE_IDS:
            role = member.guild.get_role(rid)
            if role:
                try:
                    await member.add_roles(role, reason="Autorôle")
                except discord.Forbidden:
                    pass

    # ---------------- Clear rôles ---------------- #
    @commands.command(name="clear")
    @perm_check("PERM_RANK")
    async def clear_roles(self, ctx, member: discord.Member):
        removable = [r for r in member.roles
                     if r.is_assignable() and r.position < ctx.me.top_role.position and r != member.guild.default_role]
        if not removable:
            return await ctx.reply(embed=err_embed("Aucun rôle retirable."))
        await member.remove_roles(*removable, reason=f"Clear par {ctx.author}")
        await ctx.reply(embed=ok_embed(f"{len(removable)} rôle(s) retiré(s) à {member}."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Roles(bot))
