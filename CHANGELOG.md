# Changelog

## 0.6.9 - 2026-12-25

- Songs start faster while YouTube refuses this network: after the first refusal all songs use WARP right away for five minutes.
- Videos that YouTube no longer has are not looked up again for ten minutes.
- Every request is logged with its kind, status and time, without videos, addresses or accounts.
- Bundles Glyph Server 0.20.1 and r-dlp 0.3.4.

## 0.6.8 - 2026-12-24

- Searches on YouTube answer in about half a second instead of several seconds. They use one request to YouTube's web search, and yt-dlp only starts when that fails.
- Bundles Glyph Server 0.20.0 and r-dlp 0.3.4.

## 0.6.7 - 2026-12-22

- Bundles Glyph Server 0.19.0 and r-dlp 0.3.4.
- Includes faster song lookups.

## 0.6.6 - 2026-12-20

- Bundles Glyph Server 0.18.6 and r-dlp 0.3.3.
- Includes faster artist lookups, more complete credits and personalized mixes.

## 0.6.0 - 2026-12-17

- Bundles Glyph Server 0.18.0 and r-dlp 0.3.3.

- Use the Cloudflare One local proxy on the Docker Desktop host when YouTube rejects a refreshed media link or lookup fails. Set `GLYPH_WARP_PROXY` to change the endpoint or disable the fallback.
- Resume interrupted YouTube transfers from the first missing byte and report the cause if recovery fails.

## 0.5.9 - 2026-12-15

- Bundles Glyph Server 0.17.5, the Glyph 0.19.4 protocol and r-dlp 0.3.3. Includes Taste Match share links, artist fans in charts, and recommendation feedback from removals and early skips.

## 0.5.8 - 2026-12-14

- Bundles Glyph Server 0.17.4, the Glyph 0.19.3 protocol and r-dlp 0.3.3. Includes the follow activity feed, private profile flags for admins, and last seen times kept after a device sign-out.

## 0.5.7 - 2026-12-14

- Bundles Glyph Server 0.17.3, the Glyph 0.19.2 protocol and r-dlp 0.3.3. Includes playlist save counts and the new 12-hour chart.

## 0.5.6 - 2026-12-14

- Bundles Glyph Server 0.17.2, the Glyph 0.19.1 protocol and r-dlp 0.3.3. Includes playlist check feedback and profile search corrections.

## 0.5.5 - 2026-12-14

- Bundles Glyph Server 0.17.1, the Glyph 0.19.0 protocol and r-dlp 0.3.2. The server supports profile setup and discovery through public music preferences.

## 0.5.4 - 2026-12-13

- Includes Glyph Server 0.16.4, apps protocol 0.18.3 and r-dlp 0.3.1. The bundled server now has Taste Match, account blocks, owner sessions that survive restarts and the plugin download counts, with the security fixes from 0.16.1.

## 0.5.3 - 2026-12-10

### Changed

- Includes Glyph Server 0.15.6, apps protocol 0.17.6 and r-dlp 0.3.1. r-dlp 0.3.1 serves lookups concurrently and can cancel one that is still running, and the bundled r-dlp fallback is now 0.3.1.
- A single persistent r-dlp process now handles all lookups (older r-dlp binaries fall back to a worker pool). The image no longer needs the apps repo to build.
- Container logs are rotated (10 MB, 3 files), the companion starts with an init process, and yt-dlp updates in the background so startup is not delayed by up to 20 seconds. The updater checks for new images every hour.

## 0.5.2 - 2026-12-09

### Changed

- Includes Glyph Server 0.15.4, apps protocol 0.17.4 and r-dlp 0.3.0. The bundled r-dlp fallback is now 0.3.0, so even an offline start has the fast surround check.

## 0.5.1 - 2026-12-04

### Changed

- **Glyph error codes**: the r-dlp updater's messages now end with the matching Glyph error code (`GX-CMP-001`, `GX-CMP-002`, `GX-CMP-003`), so a log line or support report maps straight to the docs entry.
- **Tunnel over http2**: the Cloudflare tunnel now uses `--protocol http2` instead of QUIC, because home routers and Docker Desktop drop idle UDP and QUIC then hangs for seconds. The updater checks once an hour instead of every 5 minutes and also updates `cloudflared`.

## 0.5.0 - 2026-10-23

### Changed

- Includes Glyph Server and apps protocol 0.8.0 and signed r-dlp 0.2.0.
- Server configuration and bans use the writable cache volume.

### Changed

- **Signed requests**: the companion accepts requests the Worker signs with `YTDLP_SERVICE_TOKEN`, so the secret no longer travels with each request; changed, old or repeated requests are refused. Plain-token requests from older Workers still work until you set `GLYPH_COMPANION_SIGNED_ONLY=1`.
- **Separate management secret**: status and updates through the Worker need `COMPANION_ADMIN_TOKEN` (empty: off). The search-and-audio secret can no longer start an update.
- r-dlp updates at startup are installed only with a valid signature by the Glyph release key; the bundled fallback is pinned by its SHA-256.

## 0.4.0 - 2026-10-21

### Changed

- Includes Glyph Server 0.5.0: live jams, device control between your apps and lighter jam updates.
- Builds from the renamed `glyphmusic/apps` repository.
- `docker-compose.yml` uses a fixed project name, so the data volume stays the same whatever the folder is called.

## 0.3.0 - 2026-10-19

### Added

- r-dlp is downloaded and checked automatically at startup, with an offline fallback built in.
- You can pin versions or turn off automatic update checks without rebuilding the container.

### Changed

- Includes everything from Glyph Server 0.3.0: faster streaming and secure management commands.
- Faster YouTube lookups thanks to HTTP/2.

## 0.2.5 - 2026-10-19

### Fixed

- Lyrics broke when the lyrics service rate-limited the server. Your companion now fetches them instead.

## 0.2.4 - 2026-10-19

### Changed

- r-dlp is now the default YouTube resolver; yt-dlp stays as a fallback.
- Includes the "Only YouTube" option and server-side downloads from Glyph Server 0.2.5.

## 0.2.3 - 2026-10-19

### Fixed

- Songs stuck on a 30-second preview, and searches that gave up after a temporary YouTube error.
- Wrong artists for videos uploaded by a different channel.

## 0.2.2 - 2026-10-18

### Added

- Automatic updates: new images are built, tested and published on their own, and Watchtower installs them within five minutes.

### Changed

- Several songs are looked up in parallel, and seeking reuses what was already found.
