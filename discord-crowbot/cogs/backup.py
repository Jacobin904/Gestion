# -*- coding: utf-8 -*-
"""Cog Backup : sauvegarde/restauration de structure de serveur (salons, rôles, perms)."""
import json
import os
import time
import discord
from discord.ext import commands

from config import config
from utils.database import q, one
from utils.helpers import embed, ok_embed, err_embed

BACKUP_DIR = "data/backups"


def _guild_snapshot(guild: discord.Guild) -> dict:
    channels = []
    for ch in guild.channels:
        data = {"id": ch.id, "name": ch.name, "type": str(ch.type)}
        if isinstance(ch, (discord.TextChannel, discord.VoiceChannel, discord.StageChannel)):
            data["category"] = ch.category.name if ch.category else None
            data["topic"] = getattr(ch, "topic", None)
            data["position"] = ch.position
            data["nsfw"] = getattr(ch, "nsfw", False)
            data["bitrate"] = getattr(ch, "bitrate", None)
            data["user_limit"] = getattr(ch, "user_limit", None)
            data["overwrites"] = [
                {"target": o.id, "type": str(o.type),
                 "allow": int(o.allow), "deny": int(o.deny)}
                for o in ch.overwrites.values()
            ]
        channels.append(data)
    roles = [{"name": r.name, "id": r.id, "color": r.color.value,
              "hoist": r.hoist, "mentionable": r.mentionable,
              "permissions": int(r.permissions), "position": r.position}
             for r in guild.roles if not r.managed]
    return {"name": guild.name, "icon_url": str(guild.icon.url) if guild.icon else None,
            "created_at": time.time(), "channels": channels, "roles": roles}


class Backup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="backup")
    @commands.has_permissions(administrator=True)
    async def backup(self, ctx, *, name: str = None):
        if not config.BACKUP_ENABLED:
            return await ctx.reply(embed=err_embed("Module backup désactivé dans le `.env`."))
        os.makedirs(BACKUP_DIR, exist_ok=True)
        snap = _guild_snapshot(ctx.guild)
        fname = f"{int(time.time())}_{ctx.guild.id}.json"
        path = os.path.join(BACKUP_DIR, fname)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=2)
        size_kb = os.path.getsize(path) // 1024
        label = name or f"Backup {time.strftime('%d/%m/%Y %H:%M')}"
        q("INSERT INTO backups (guild_id,name,path,created_at,size_kb) VALUES (?,?,?,?,?)",
          (ctx.guild.id, label, path, time.time(), size_kb))
        # purge des vieux backups
        old = q("SELECT * FROM backups WHERE guild_id=? ORDER BY created_at DESC LIMIT -1 OFFSET ?",
                (ctx.guild.id, config.BACKUP_MAX_KEEP))
        for o in old:
            if os.path.exists(o["path"]):
                os.remove(o["path"])
            q("DELETE FROM backups WHERE id=?", (o["id"],))
        file = discord.File(path, filename=fname)
        await ctx.reply(embed=ok_embed(f"Backup **{label}** créé ({snap['channels'].__len__()} salons, "
                                       f"{len(snap['roles'])} rôles — {size_kb} Ko)."), file=file)

    @commands.command(name="backups")
    @commands.has_permissions(administrator=True)
    async def list_backups(self, ctx):
        rows = q("SELECT * FROM backups WHERE guild_id=? ORDER BY created_at DESC LIMIT 10", (ctx.guild.id,))
        if not rows:
            return await ctx.reply(embed=ok_embed("Aucun backup."))
        lines = [f"`#{r['id']}` • **{r['name']}** — <t:{int(r['created_at'])}:R> ({r['size_kb']} Ko)" for r in rows]
        await ctx.reply(embed=embed(":floppy_disk: Sauvegardes", "\n".join(lines)))

    @commands.command(name="restore")
    @commands.has_permissions(administrator=True)
    async def restore(self, ctx, backup_id: int):
        r = one("SELECT * FROM backups WHERE id=? AND guild_id=?", (backup_id, ctx.guild.id))
        if not r or not os.path.exists(r["path"]):
            return await ctx.reply(embed=err_embed("Backup introuvable."))
        with open(r["path"], encoding="utf-8") as f:
            snap = json.load(f)
        confirm_msg = await ctx.reply(embed=embed(
            ":warning: Confirmation",
            f"Restaurer **{r['name']}** ? Réactions : ✅ oui / ❌ non"))

        def check(reaction, user):
            return user.id == ctx.author.id and reaction.message.id == confirm_msg.id \
                and str(reaction.emoji) in ("✅", "❌")

        try:
            reaction, _ = await self.bot.wait_for("reaction_add", timeout=30, check=check)
        except TimeoutError:
            return await confirm_msg.edit(embed=err_embed("Annulé (timeout)."))
        if str(reaction.emoji) == "❌":
            return await confirm_msg.edit(embed=err_embed("Restauration annulée."))

        created_roles = {}
        for role_data in snap["roles"]:
            perms = discord.Permissions(role_data["permissions"])
            nr = await ctx.guild.create_role(
                name=role_data["name"], colour=discord.Colour(role_data["color"]),
                hoist=role_data["hoist"], mentionable=role_data["mentionable"], permissions=perms,
                reason=f"Restore #{backup_id}")
            created_roles[role_data["id"]] = nr

        for ch_data in snap["channels"]:
            t = ch_data["type"]
            try:
                if "text" in t:
                    await ctx.guild.create_text_channel(ch_data["name"], reason="Restore")
                elif "voice" in t:
                    await ctx.guild.create_voice_channel(ch_data["name"], reason="Restore")
            except discord.HTTPException:
                pass
        await ctx.send(embed=ok_embed(f"Structure restaurée depuis **{r['name']}** "
                                      f"(⚠️ restauration partielle : salons & rôles)."))


async def setup(bot: commands.Bot):
    await bot.add_cog(Backup(bot))
