## Spotify Playlist/Track Downloader using spotdl
Downloads audio from YouTube based on Spotify metadata

**⚠️ Disclaimer:** 

This project is for educational and testing purposes only. Please respect artists' rights and do not use this tool for copyright infringement. Support artists by purchasing their music or using legitimate streaming services.

## How it works

spotdl uses Spotify's API to fetch metadata (song name, artist, album) and then searches YouTube for the matching audio to download.

Downloaded files will be saved to the `./Songs` directory. You can change this in Output directory.

## Prerequisites

- Python 3.8 or higher
- ffmpeg (required for audio conversion)
- Deno (YouTube needs it to solve download challenges): `brew install deno` on macOS, or `spotdl --download-deno`

### Install ffmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt update
sudo apt install ffmpeg
```

**Windows:**
Download from https://ffmpeg.org/download.html or use:
```bash
choco install ffmpeg
```

## Setup

1. **Create a virtual environment:**
   ```bash
   python3 -m venv venv
   ```

2. **Activate the virtual environment:**
   - macOS/Linux:
     ```bash
     source venv/bin/activate
     ```
   - Windows:
     ```bash
     venv\Scripts\activate
     ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   
   Then edit `.env` and add your credentials:
   - Go to https://developer.spotify.com/dashboard
   - Create an app
   - Copy your Client ID and Client Secret
   - Paste them into `.env` file

5. **Run the script:**
   ```bash
   python spotify_downloader.py
   ```

## Deactivating

When you're done, deactivate the virtual environment:
```bash
deactivate
```

## Usage

```bash
# Use SPOTIFY_URL from .env
python spotify_downloader.py

# One or more links
python spotify_downloader.py https://open.spotify.com/track/... https://open.spotify.com/album/...

# A text file with one link per line (see links.example.txt)
python spotify_downloader.py --file links.txt

# More parallel downloads (default 4)
python spotify_downloader.py --threads 8 https://open.spotify.com/playlist/...
```

Songs already in the output folder are skipped, so re-running a playlist only downloads new tracks.
At the end the script lists every song that failed, and it exits with code 1 if any did.

`.env` settings:
- `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET`: from the Spotify dashboard (32 characters each)
- `SPOTIFY_URL`: default link when none is given on the command line
- `OUTPUT_DIR`: where to save files (default: `./Songs`)

Supported links: tracks, albums, and playlists you or other users created.

## Troubleshooting

- **Downloads fail / "blocked by YouTube" / 403 errors**: YouTube changed something. Run
  `python spotify_downloader.py --update` to upgrade spotdl and yt-dlp.
- **Daily Mix, Radio, Discover Weekly or Spotify editorial playlists** (IDs starting `37i9dQZF`):
  Spotify's API blocks these, so the script skips them. Copy the songs into a playlist of your own
  (⋯ > Add to other playlist > New playlist) and use that link.
- **"Some YouTube downloads require Deno"**: install Deno (see Prerequisites).
- **"No results found" for DJ-mix tracks ending in "- Mixed"**: the script retries automatically without the tag.
- **`invalid_client`**: the Client ID or Secret in `.env` is wrong. Copy them again.
- **Rate limit (429)**: wait a while before trying again.
