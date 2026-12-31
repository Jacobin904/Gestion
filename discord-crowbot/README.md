# 🐦‍⬛ CROWBOT — Bot Discord complet pour serveur communauté

Bot type **crowbot** : modération, sanctions, absences staff, permissions par rôles
custom (« Permission 1…16 »), protection anti-raid/anti-nuke, vocaux temporaires,
sauvegardes de serveur, utilitaires. **Slash (`/`) + préfixe (`-` par défaut).**

> ⚙️ **Tout ce qui est spécifique à ton bot / ton serveur est externalisé dans un
> fichier secret `.env`** (token, IDs de salons, IDs de rôles, noms des permissions,
> seuils de sanctions, whitelist…). Ne partage jamais ton `.env`.

## 🚀 Installation

```bash
cd discord-crowbot
python -m venv venv && source venv/bin/activate   # (Windows : venv\Scripts\activate)
pip install -r requirements.txt
cp .env.example .env        # ⬅ puis remplis TOUTES les valeurs
python bot.py
```

### Prérequis côté Discord Developer Portal
1. Crée l'app sur https://discord.com/developers/applications → **Bot**.
2. Active les **Privileged Gateway Intents** : `SERVER MEMBERS INTENT` + `MESSAGE CONTENT INTENT`.
3. Copie le **token** → `DISCORD_TOKEN` dans le `.env`.
4. Invite le bot avec ces permissions : `ADMINISTRATOR` (ou au minimum : gérer rôles,
   bannir, kicker, gérer les salons, déplacer les membres, gérer les messages).

## 🔑 Secrets / config (fichier `.env`)

| Clé | Rôle |
|---|---|
| `DISCORD_TOKEN`, `CLIENT_ID`, `GUILD_ID` | Identité & serveur du bot |
| `BOT_NAME`, `BOT_AVATAR_URL`, `BOT_BANNER_URL`, `BOT_STATUS_TEXT` | Nom / image / arrière-plan du bot |
| `GUILD_NAME`, `EMBED_COLOR`, `PREFIX` | Branding & préfixe des commandes |
| `*_CHANNEL_ID` | Salons (logs, sanctions, absences, welcome, backup…) |
| `*_ROLE_ID`, `AUTOROLE_IDS`, `RANK_ROLE_IDS` | Rôles (mute, blacklist, grades, autorôle) |
| `PERM_*` | Noms des rôles de permission custom du serveur |
| `WARN_*`, `ANTI_*`, `WHITELIST_DOMAINS`, `STAFF_WHITELIST_IDS` | Seuils & protection |

## 📦 Modules (cogs)

| Cog | Commandes |
|---|---|
| `sanctions` | `-avert`, `-remove_avert`, `-avertissements`, `-tempmute`, `-mute`, `-unmute`, `-mutelist`, `-ban`, `-unban`, `-baninfo`, `-sanctions`, `-bl info/add/remove`, `-blrank list/add/remove` |
| `absences` | `/absence set`, `/absence reset`, `/absences` (+ version préfixe) |
| `utils_cog` | `-find`, `-pic`, `-serveur info/banner/pic`, `-snipe`, `-vc`, `-nick`, `-mv`, `-user`, `-rolemembers` |
| `roles` | `-addrole`, `-removerole`, `-rank`, `-derank`, `-clear`, autorôle |
| `protect` | Anti-raid (lockdown), anti-spam, anti-invite, anti-link whitelist, antinuke, `-lock`, `-unlock`, `-renew`, `-whitelist` |
| `voice` | Vocaux temporaires + salon de stats vocales auto-update |
| `backup` | `-backup`, `-backups`, `-restore` (structure du serveur) |
| `help` | `-help`, `-helpall`, `-perms` |

Les commandes sont verrouillées par **permission custom** exactement comme le modèle
« Permissions liées aux commandes » (Permission 1 → absence set, absences, avertissements…
Permission 15 → blrank remove, clear, derank, rank, etc.). Tout est remappable dans le `.env`.

## 🗂 Structure

```
discord-crowbot/
├── bot.py              # point d'entrée
├── config.py           # lecture centralisée du .env
├── .env.example        # modèle de secrets (à copier en .env)
├── requirements.txt
├── cogs/               # modules (sanctions, absences, protect, …)
├── utils/              # helpers + base SQLite
└── data/               # base de données & backups (ignorés par git)
```

## ⚠️ Notes
- Les sanctions automatiques aux seuils (`WARN_KICK/MUTE/BAN_THRESHOLD`) sont actives.
- `restore` reconstruit la **structure** (salons/rôles), pas les messages.
- Pense à remplir `OWNER_DISCORD_ID` pour les commandes owner-only (`-helpall`).
