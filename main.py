import discord
from discord.ext import commands
from discord import app_commands
import os
from datetime import datetime
import asyncio

# Configuration du bot
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ID de la catégorie où les tickets seront créés (à configurer)
TICKET_CATEGORY_ID = None
# ID du rôle staff qui peut voir les tickets (à configurer)
STAFF_ROLE_ID = None
# Compteur de tickets
ticket_counter = {}

@bot.event
async def on_ready():
    print(f"✅ Bot connecté en tant que {bot.user}")
    print(f"📊 Connecté à {len(bot.guilds)} serveur(s)")
    try:
        synced = await bot.tree.sync()
        print(f"✅ {len(synced)} commande(s) synchronisée(s)")
    except Exception as e:
        print(f"❌ Erreur lors de la synchronisation: {e}")

# Vue avec le bouton pour créer un ticket
class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="📩 Créer un Ticket", style=discord.ButtonStyle.green, custom_id="create_ticket")
    async def create_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Vérifier si l'utilisateur a déjà un ticket ouvert
        guild = interaction.guild
        existing_ticket = discord.utils.get(guild.text_channels, topic=f"Ticket de {interaction.user.id}")
        
        if existing_ticket:
            await interaction.response.send_message(
                f"❌ Vous avez déjà un ticket ouvert : {existing_ticket.mention}",
                ephemeral=True
            )
            return
        
        # Créer le ticket
        await interaction.response.defer(ephemeral=True)
        
        # Obtenir le numéro du ticket
        guild_id = str(guild.id)
        if guild_id not in ticket_counter:
            ticket_counter[guild_id] = 0
        ticket_counter[guild_id] += 1
        ticket_number = ticket_counter[guild_id]
        
        # Permissions du canal
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        
        # Ajouter le rôle staff si configuré
        if STAFF_ROLE_ID:
            staff_role = guild.get_role(STAFF_ROLE_ID)
            if staff_role:
                overwrites[staff_role] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
        
        # Obtenir la catégorie
        category = None
        if TICKET_CATEGORY_ID:
            category = guild.get_channel(TICKET_CATEGORY_ID)
        
        # Créer le canal
        ticket_channel = await guild.create_text_channel(
            name=f"ticket-{ticket_number}",
            category=category,
            topic=f"Ticket de {interaction.user.id}",
            overwrites=overwrites
        )
        
        # Embed de bienvenue dans le ticket
        embed = discord.Embed(
            title=f"🎫 Ticket #{ticket_number}",
            description=f"Bienvenue {interaction.user.mention} !\n\nUn membre du staff va vous répondre sous peu.\n\nMerci de décrire votre problème ou votre demande.",
            color=discord.Color.blue(),
            timestamp=datetime.utcnow()
        )
        embed.set_footer(text=f"Créé par {interaction.user}", icon_url=interaction.user.display_avatar.url)
        
        # Vue pour fermer le ticket
        close_view = CloseTicketView()
        await ticket_channel.send(embed=embed, view=close_view)
        
        # Confirmer la création
        await interaction.followup.send(
            f"✅ Votre ticket a été créé : {ticket_channel.mention}",
            ephemeral=True
        )

# Vue pour fermer un ticket
class CloseTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.button(label="🔒 Fermer le Ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Vérifier que c'est bien un canal de ticket
        if not interaction.channel.topic or "Ticket de" not in interaction.channel.topic:
            await interaction.response.send_message("❌ Cette commande ne peut être utilisée que dans un ticket.", ephemeral=True)
            return
        
        embed = discord.Embed(
            title="🔒 Fermeture du ticket",
            description=f"Ticket fermé par {interaction.user.mention}\nLe salon sera supprimé dans 5 secondes...",
            color=discord.Color.red(),
            timestamp=datetime.utcnow()
        )
        
        await interaction.response.send_message(embed=embed)
        
        # Attendre 5 secondes puis supprimer
        await asyncio.sleep(5)
        await interaction.channel.delete(reason=f"Ticket fermé par {interaction.user}")

# Commande pour envoyer le panneau de tickets
@bot.tree.command(name="setup-ticket", description="Configurer le système de tickets (Admin uniquement)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_ticket(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🎫 Système de Support",
        description="Besoin d'aide ? Créez un ticket en cliquant sur le bouton ci-dessous.\n\n"
                    "**Comment ça marche ?**\n"
                    "1️⃣ Cliquez sur le bouton\n"
                    "2️⃣ Un salon privé sera créé\n"
                    "3️⃣ Expliquez votre demande\n"
                    "4️⃣ Le staff vous répondra rapidement",
        color=discord.Color.green()
    )
    embed.set_footer(text="Merci de ne créer qu'un seul ticket à la fois")
    
    view = TicketView()
    await interaction.response.send_message(embed=embed, view=view)

# Commande pour configurer la catégorie des tickets
@bot.tree.command(name="set-ticket-category", description="Définir la catégorie pour les tickets")
@app_commands.checks.has_permissions(administrator=True)
async def set_category(interaction: discord.Interaction, category: discord.CategoryChannel):
    global TICKET_CATEGORY_ID
    TICKET_CATEGORY_ID = category.id
    await interaction.response.send_message(
        f"✅ Catégorie des tickets définie sur : {category.name}",
        ephemeral=True
    )

# Commande pour configurer le rôle staff
@bot.tree.command(name="set-staff-role", description="Définir le rôle staff pour les tickets")
@app_commands.checks.has_permissions(administrator=True)
async def set_staff(interaction: discord.Interaction, role: discord.Role):
    global STAFF_ROLE_ID
    STAFF_ROLE_ID = role.id
    await interaction.response.send_message(
        f"✅ Rôle staff défini sur : {role.name}",
        ephemeral=True
    )

# Commande d'information
@bot.tree.command(name="info", description="Informations sur le bot")
async def info(interaction: discord.Interaction):
    embed = discord.Embed(
        title="ℹ️ Informations sur le Bot",
        description="Bot de gestion de tickets/support",
        color=discord.Color.blue()
    )
    embed.add_field(name="📊 Serveurs", value=f"{len(bot.guilds)}", inline=True)
    embed.add_field(name="🏓 Latence", value=f"{round(bot.latency * 1000)}ms", inline=True)
    embed.add_field(name="🐍 Version", value="Python 3.11+", inline=True)
    
    await interaction.response.send_message(embed=embed)

# Gestion des erreurs
@bot.event
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message("❌ Vous n'avez pas les permissions nécessaires.", ephemeral=True)
    else:
        await interaction.response.send_message(f"❌ Une erreur est survenue: {str(error)}", ephemeral=True)

# Récupération du token depuis les variables d'environnement
TOKEN = os.getenv('DISCORD_TOKEN')

if not TOKEN:
    print("❌ ERREUR: Le token Discord n'est pas défini dans les variables d'environnement!")
    print("Veuillez définir la variable DISCORD_TOKEN")
    exit(1)

# Démarrage du bot
if __name__ == "__main__":
    bot.run(TOKEN)
