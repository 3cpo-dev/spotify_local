#!/usr/bin/env python3
"""Download Spotify tracks, albums and playlists as MP3 using spotdl.

Usage:
    python spotify_downloader.py                      # uses SPOTIFY_URL from .env
    python spotify_downloader.py URL [URL ...]        # one or more links
    python spotify_downloader.py --file links.txt     # one link per line
    python spotify_downloader.py --update             # upgrade spotdl + yt-dlp
"""
import argparse
import dataclasses
import os
import re
import subprocess
import sys

from dotenv import load_dotenv

load_dotenv()

SPOTIFY_CLIENT_ID = (os.getenv("SPOTIFY_CLIENT_ID") or "").strip()
SPOTIFY_CLIENT_SECRET = (os.getenv("SPOTIFY_CLIENT_SECRET") or "").strip()
SPOTIFY_URL = os.getenv("SPOTIFY_URL", "").strip()
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./Songs")

SPOTIFY_LINK = re.compile(r"open\.spotify\.com/(?:intl-\w+/)?(track|album|playlist|artist)/([A-Za-z0-9]+)")
CREDENTIAL = re.compile(r"^[0-9a-f]{32}$")
# Playlists made by Spotify (Daily Mix, Radio, Discover Weekly, editorial lists)
# all have IDs starting with this prefix, and Spotify's API refuses them.
SPOTIFY_GENERATED_PREFIX = "37i9dQZF"
# DJ-mix compilations tag tracks like "Song (Remix) - Mixed"; YouTube rarely has
# that exact title, so failed songs are retried with the tag removed.
MIX_TAG = re.compile(r"\s*(?:-\s*|[(\[]\s*)(?:mixed|mix cut)(?:\s+version)?\s*[)\]]?\s*$", re.IGNORECASE)


def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def update_dependencies():
    """Upgrade the tools that break when YouTube or Spotify change something."""
    print("Upgrading spotdl and yt-dlp...")
    cmd = [sys.executable, "-m", "pip", "install", "-U", "spotdl", "yt-dlp[default]"]
    sys.exit(subprocess.call(cmd))


def check_credentials():
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        fail("Spotify credentials not found.\n"
             "  1. cp .env.example .env\n"
             "  2. Add SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET from "
             "https://developer.spotify.com/dashboard")
    for name, value in (("SPOTIFY_CLIENT_ID", SPOTIFY_CLIENT_ID),
                        ("SPOTIFY_CLIENT_SECRET", SPOTIFY_CLIENT_SECRET)):
        if not CREDENTIAL.match(value):
            fail(f"{name} in .env looks wrong: it should be exactly 32 characters "
                 f"(0-9, a-f), but it is {len(value)}. Copy it again from the Spotify dashboard.")


def collect_urls(args):
    urls = list(args.urls)
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as f:
                urls += [line.strip() for line in f
                         if line.strip() and not line.lstrip().startswith("#")]
        except OSError as e:
            fail(f"Cannot read {args.file}: {e.strerror}")
    if not urls and SPOTIFY_URL:
        urls = [SPOTIFY_URL]
    if not urls:
        fail("No Spotify link given. Pass one on the command line or set SPOTIFY_URL in .env.")

    valid = []
    for url in urls:
        match = SPOTIFY_LINK.search(url)
        if not match:
            print(f"Skipping (not a Spotify link): {url}")
        elif match.group(1) == "playlist" and match.group(2).startswith(SPOTIFY_GENERATED_PREFIX):
            print(f"Skipping Spotify-generated playlist: {url}\n"
                  "  Spotify's API blocks Daily Mix / Radio / Discover Weekly / editorial playlists.\n"
                  "  Workaround: in Spotify open it, choose ⋯ > Add to other playlist > New playlist,\n"
                  "  then use the new playlist's link.")
        else:
            valid.append(url)
    if not valid:
        fail("Nothing to download.")
    return valid


def explain(error):
    """Turn common spotdl/spotipy errors into actionable advice."""
    text = str(error)
    if "invalid_client" in text:
        return "Spotify rejected your credentials. Copy the Client ID and Secret again from the dashboard."
    if "429" in text or "rate" in text.lower():
        return "Spotify is rate-limiting this app. Wait a few minutes (sometimes hours) and try again."
    if "404" in text:
        return "Spotify couldn't find that link. Check it is public and not a Spotify-generated playlist."
    if "blocked" in text.lower() or "403" in text or "YT-DLP" in text:
        return "YouTube refused the download. Run: python spotify_downloader.py --update"
    return text


def download(urls, threads):
    from spotdl import Spotdl
    from spotdl.types.options import DownloaderOptions

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    spotdl = Spotdl(
        client_id=SPOTIFY_CLIENT_ID,
        client_secret=SPOTIFY_CLIENT_SECRET,
        downloader_settings=DownloaderOptions(
            output=os.path.join(OUTPUT_DIR, "{artists} - {title}.{output-ext}"),
            format="mp3",
            bitrate="320k",
            overwrite="skip",   # songs already in the folder are not downloaded again
            threads=threads,
        ),
    )

    songs = []
    for url in urls:
        print(f"Looking up: {url}")
        try:
            found = spotdl.search([url])
        except Exception as e:
            print(f"  FAILED: {explain(e)}")
            continue
        print(f"  Found {len(found)} song(s)")
        songs += found
    if not songs:
        fail("No songs found.")

    print(f"\nDownloading {len(songs)} song(s) with {threads} parallel downloads...")
    results = spotdl.download_songs(songs)
    saved = [path for _, path in results if path]
    failed = [song for song, path in results if not path]

    retry = [dataclasses.replace(song, name=MIX_TAG.sub("", song.name))
             for song in failed if MIX_TAG.search(song.name)]
    if retry:
        print(f"\nRetrying {len(retry)} song(s) without the 'Mixed' tag...")
        spotdl.downloader.errors.clear()
        retried = {song.url: path for song, path in spotdl.download_songs(retry)}
        saved += [path for path in retried.values() if path]
        failed = [song for song in failed if not retried.get(song.url)]
    for song in failed:
        print(f"FAILED: {song.display_name}")
    if failed:
        print(f"  Hint: {explain(' '.join(map(str, spotdl.downloader.errors)) or 'YT-DLP')}")

    print(f"\n{len(saved)} ready, {len(failed)} failed. Folder: {os.path.abspath(OUTPUT_DIR)}")
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description="Download Spotify tracks, albums and playlists as MP3.")
    parser.add_argument("urls", nargs="*", help="Spotify track/album/playlist links (default: SPOTIFY_URL from .env)")
    parser.add_argument("-f", "--file", help="text file with one Spotify link per line")
    parser.add_argument("-t", "--threads", type=int, default=4, help="parallel downloads (default: 4)")
    parser.add_argument("--update", action="store_true", help="upgrade spotdl and yt-dlp, then exit")
    args = parser.parse_args()

    if args.update:
        update_dependencies()
    check_credentials()
    urls = collect_urls(args)
    try:
        sys.exit(download(urls, max(1, args.threads)))
    except KeyboardInterrupt:
        fail("Cancelled.")
    except Exception as e:
        fail(explain(e))


if __name__ == "__main__":
    main()
