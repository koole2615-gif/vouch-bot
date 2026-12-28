import os, sqlite3
import discord
from discord import ui, app_commands

SELLER_ROLE_ID = 1586923923369361408
BUYER_ROLE_ID = 1586923867744510014
VOUCH_CHANNEL_ID = 1586943630549979257

db = sqlite3.connect("vouches.db")
db.execute("""CREATE TABLE IF NOT EXISTS shop_vouches
    (guild INTEGER, buyer INTEGER, seller INTEGER, items TEXT, stars INTEGER)""")


class VouchForm(ui.Modal, title="Leave a vouch"):
    seller = ui.Label(text="Seller", component=ui.UserSelect())
    items = ui.Label(text="Items bought", component=ui.TextInput(max_length=300))
    rating = ui.Label(text="Rate the service", component=ui.Select(options=[
        discord.SelectOption(label="⭐" * n, value=str(n)) for n in range(5, 0, -1)]))
    image = ui.Label(text="Proof image", component=ui.FileUpload(max_values=1))

    async def on_submit(self, interaction: discord.Interaction):
        seller = self.seller.component.values[0]
        proof = self.image.component.values[0]
        stars = int(self.rating.component.values[0])

        if seller.id == interaction.user.id or seller.bot:
            return await interaction.response.send_message(
                "You can't vouch for that user.", ephemeral=True)
        if not any(r.id == SELLER_ROLE_ID for r in getattr(seller, "roles", [])):
            return await interaction.response.send_message(
                "That user isn't a seller.", ephemeral=True)
        if not (proof.content_type or "").startswith("image/"):
            return await interaction.response.send_message(
                "The upload has to be an image.", ephemeral=True)

        await interaction.response.defer(ephemeral=True, thinking=True)
        file = await proof.to_file()

        embed = discord.Embed(title="New vouch", color=0x2B2D31)
        embed.add_field(name="Seller", value=seller.mention)
        embed.add_field(name="Buyer", value=interaction.user.mention)
        embed.add_field(name="Rating", value="⭐" * stars)
        embed.add_field(name="Items bought",
                        value=self.items.component.value, inline=False)
        embed.set_image(url=f"attachment://{file.filename}")

        try:
            channel = await interaction.guild.fetch_channel(VOUCH_CHANNEL_ID)
            await channel.send(embed=embed, file=file)
        except discord.HTTPException as error:
            print("Could not post vouch:", error)
            return await interaction.followup.send(
                "I can't post in the vouch channel. Check my permissions there.",
                ephemeral=True)
        with db:
            db.execute("INSERT INTO shop_vouches VALUES (?,?,?,?,?)",
                       (interaction.guild_id, interaction.user.id, seller.id,
                        self.items.component.value, stars))
        await interaction.followup.send("Vouch posted!", ephemeral=True)


class VouchPanel(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="Leave a vouch", emoji="🤍",
               style=discord.ButtonStyle.success, custom_id="vouch:open")
    async def open_form(self, interaction: discord.Interaction, button: ui.Button):
        if not any(r.id == BUYER_ROLE_ID for r in interaction.user.roles):
            return await interaction.response.send_message(
                "You don't have the role needed to vouch.", ephemeral=True)
        await interaction.response.send_modal(VouchForm())


class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(VouchPanel())  # button keeps working after restarts
        await self.tree.sync()


bot = Bot()


@bot.tree.command(description="Open the vouch panel")
@app_commands.guild_only()
async def vouch(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Vouches",
        description="Bought something? Click below to leave a vouch.",
        color=0x2B2D31)
    await interaction.response.send_message(embed=embed, view=VouchPanel())


bot.run(os.environ["DISCORD_TOKEN"])
