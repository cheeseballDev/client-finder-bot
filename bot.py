"""
Lead Watcher — Discord bot (main entry point).

Posts each lead as an embed in a channel, checked every N minutes, with
"Contacted" / "Not a lead" buttons and slash commands:
    /check  /keywords  /addkeyword  /removekeyword  /stats

Run:  python bot.py   (keep it running; it checks on a timer)
"""

import asyncio
import os

import discord
from discord import app_commands
from discord.ext import tasks

from leadwatcher.config import TIERS, get_weights, load_config, save_config
from leadwatcher.pipeline import fetch_all, triage
from leadwatcher.storage import Database

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
GUILD_ID = int(os.environ["DISCORD_GUILD_ID"])        # your server's ID
CHANNEL_ID = int(os.environ["DISCORD_CHANNEL_ID"])    # where leads are posted
CHECK_MINUTES = int(os.environ.get("CHECK_MINUTES", "15"))

COLOR_NEW = 0x2ECC71        # green
COLOR_CONTACTED = 0x3498DB  # blue
COLOR_IGNORED = 0x95A5A6    # grey


# ---------------------------------------------------------------- lead message
def lead_embed(lead):
    p = lead.post
    who = f" · @{p.author}" if p.author else ""
    embed = discord.Embed(
        title=(p.title or "New lead")[:256],
        url=p.url or None,
        description=p.text[:1500] or "(no text)",
        color=COLOR_NEW,
    )
    embed.add_field(name="Source", value=f"{p.source}{who}", inline=True)
    embed.add_field(name="Score", value=str(lead.score), inline=True)
    embed.add_field(name="Matched", value=", ".join(lead.matched)[:1024] or "-", inline=False)
    if p.url:
        embed.add_field(name="Link", value=p.url[:1024], inline=False)
    return embed


class LeadView(discord.ui.View):
    """Buttons under each lead. Fixed custom_ids + timeout=None keep them
    working after the bot restarts (registered again in setup_hook).
    The "Open post" link button needs no custom_id, so it stays persistent."""

    def __init__(self, url=None):
        super().__init__(timeout=None)
        if url:
            self.add_item(discord.ui.Button(label="Open post", style=discord.ButtonStyle.link, url=url))

    async def _set_status(self, interaction, status, color, label):
        interaction.client.db.set_status(interaction.message.id, status)
        embed = interaction.message.embeds[0]
        embed.color = color
        embed.set_footer(text=f"{label} by {interaction.user.display_name}")
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Contacted", style=discord.ButtonStyle.success, custom_id="lead:contacted")
    async def contacted(self, interaction, button):
        await self._set_status(interaction, "contacted", COLOR_CONTACTED, "Contacted")

    @discord.ui.button(label="Not a lead", style=discord.ButtonStyle.secondary, custom_id="lead:ignored")
    async def ignored(self, interaction, button):
        await self._set_status(interaction, "ignored", COLOR_IGNORED, "Not a lead")


# ---------------------------------------------------------------- the bot
class LeadBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())  # no privileged intents needed
        self.tree = app_commands.CommandTree(self)
        self.lock = asyncio.Lock()   # stops /check and the timer running at once
        self.db = None

    async def setup_hook(self):
        self.db = Database()          # ONE connection for the bot's whole life
        self.add_view(LeadView())
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)    # server-only sync shows commands instantly
        self.check_loop.start()

    async def close(self):
        if self.db:
            self.db.close()
        await super().close()

    async def on_ready(self):
        print(f"Logged in as {self.user} — checking every {CHECK_MINUTES} min", flush=True)

    @tasks.loop(minutes=CHECK_MINUTES)
    async def check_loop(self):
        await self.run_check()

    @check_loop.before_loop
    async def before_check(self):
        await self.wait_until_ready()

    async def run_check(self):
        async with self.lock:
            cfg = load_config()
            posts = await asyncio.to_thread(fetch_all, cfg)
            leads = triage(posts, cfg, self.db)
            channel = self.get_channel(CHANNEL_ID) or await self.fetch_channel(CHANNEL_ID)

            for lead in leads:
                msg = await channel.send(embed=lead_embed(lead), view=LeadView(lead.post.url))
                self.db.record(lead.post, lead.score, message_id=msg.id)

            print(f"Checked {len(posts)} posts, posted {len(leads)} leads.", flush=True)
            return len(posts), len(leads)


bot = LeadBot()
admin_only = app_commands.default_permissions(manage_guild=True)


# ---------------------------------------------------------------- slash commands
@bot.tree.command(description="Check for new leads right now")
@admin_only
async def check(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True, thinking=True)
    checked, sent = await bot.run_check()
    await interaction.followup.send(f"Checked {checked} posts, posted {sent} new leads.", ephemeral=True)


@bot.tree.command(description="Show the current keywords")
@admin_only
async def keywords(interaction: discord.Interaction):
    cfg = load_config()
    weights = get_weights(cfg)
    kw = cfg.get("keywords", {})
    embed = discord.Embed(title="Keywords", color=COLOR_NEW)
    embed.description = f"Alert threshold: **{cfg.get('min_score', 3)}** points"
    for tier in TIERS:
        embed.add_field(
            name=f"{tier} ({weights[tier]:+d})",
            value="\n".join(kw.get(tier) or [])[:1024] or "-",
            inline=False,
        )
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(description="Add a keyword")
@app_commands.describe(term="Word or phrase to match", tier="How much it counts")
@app_commands.choices(tier=[app_commands.Choice(name=t, value=t) for t in TIERS])
@admin_only
async def addkeyword(interaction: discord.Interaction, term: str, tier: app_commands.Choice[str]):
    cfg = load_config()
    terms = cfg.setdefault("keywords", {}).setdefault(tier.value, []) or []
    cfg["keywords"][tier.value] = terms
    if term.lower() in (t.lower() for t in terms):
        await interaction.response.send_message(f"`{term}` is already in {tier.value}.", ephemeral=True)
        return
    terms.append(term)
    save_config(cfg)
    await interaction.response.send_message(f"Added `{term}` to {tier.value}.", ephemeral=True)


@bot.tree.command(description="Remove a keyword from every tier")
@admin_only
async def removekeyword(interaction: discord.Interaction, term: str):
    cfg = load_config()
    removed = []
    for tier in TIERS:
        before = cfg.get("keywords", {}).get(tier) or []
        after = [t for t in before if t.lower() != term.lower()]
        if len(after) != len(before):
            cfg["keywords"][tier] = after
            removed.append(tier)
    if removed:
        save_config(cfg)
        await interaction.response.send_message(f"Removed `{term}` from {', '.join(removed)}.", ephemeral=True)
    else:
        await interaction.response.send_message(f"`{term}` wasn't found.", ephemeral=True)


@bot.tree.command(description="Lead counts by status")
@admin_only
async def stats(interaction: discord.Interaction):
    counts = bot.db.status_counts()
    text = (
        f"New: {counts.get('new', 0)}\n"
        f"Contacted: {counts.get('contacted', 0)}\n"
        f"Not a lead: {counts.get('ignored', 0)}"
    )
    await interaction.response.send_message(text, ephemeral=True)


if __name__ == "__main__":
    bot.run(TOKEN)
