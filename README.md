# Glyph companion

Runs [glyph-server](https://github.com/glyphmusic/server) with
[r-dlp](https://github.com/glyphmusic/r-dlp) as its native audio resolver and yt-dlp
companion of the Glyph Cloudflare Worker. A Worker cannot start programs, so
YouTube search and audio go from the Worker to this machine:

```
app -> Worker (api.glyph.my) -> Cloudflare Tunnel -> companion (yt-dlp) -> YouTube
```

Best on a machine at home: YouTube blocks data-centre IPs far more often than
home connections. No port has to be opened; the tunnel connects out.

## What is in here

- `Dockerfile`: glyph-server built from the public repos, plus yt-dlp, ffmpeg
  and Deno. yt-dlp updates itself on every start.
- `docker-compose.yml`: the companion, `cloudflared` and Watchtower (pulls new
  images).
- `.github/workflows/image.yml`: checks upstream source commits every 15 minutes,
  builds changed sources, and refreshes the runtime every Monday. Images pass a
  smoke test before publication. Watchtower checks for new images every hour.

## Setup

1. **Tunnel.** Cloudflare dashboard > Networking > Tunnels > Create a tunnel
   (cloudflared). Copy its token. Under Routes add a published application,
   e.g. `ytdlp.glyph.my`, service `http://companion:8787`.
2. **Tokens.** Make two different random secrets of at least 32 characters,
   e.g. `openssl rand -hex 32` twice: `YTDLP_SERVICE_TOKEN` for search and
   audio, `COMPANION_ADMIN_TOKEN` for status and updates.
3. **This machine** (Docker installed, starts with the system):
   ```bash
   git clone https://github.com/glyphmusic/companion.git
   cd companion
   cp .env.example .env   # fill in both tokens and TUNNEL_TOKEN
   docker compose up -d
   ```
4. **Worker** (in `glyph-server/crates/glyph-server-worker`):
   ```bash
   npx wrangler secret put YTDLP_SERVICE_URL       # https://ytdlp.glyph.my
   npx wrangler secret put YTDLP_SERVICE_TOKEN     # the same secret as in .env
   npx wrangler secret put COMPANION_ADMIN_TOKEN   # the same secret as in .env
   ```
5. **Check:** `https://ytdlp.glyph.my/v1/health` answers; a YouTube search in
   the app returns YouTube results.

## How the Worker reaches it

The Worker signs every request with `YTDLP_SERVICE_TOKEN` (HMAC over method,
path, timestamp and body) instead of sending it. The companion refuses changed
requests, requests more than a minute old and signatures it has already seen.
Status and updates need `COMPANION_ADMIN_TOKEN`; without it they are off.
Older Workers still send the plain token; set `GLYPH_COMPANION_SIGNED_ONLY=1`
in `.env` once the Worker is updated (update this machine first, then the
Worker). For more, put the tunnel hostname behind a Cloudflare Access service
token and give the Worker `COMPANION_ACCESS_CLIENT_ID` and
`COMPANION_ACCESS_CLIENT_SECRET`.

## r-dlp updates

The companion installs r-dlp as a release dependency on every startup: it checks
the latest stable GitHub release, selects the Linux asset for the CPU, checks the
signature of `SHA256SUMS.txt` against the Glyph release key (`release-key.pub`,
for exactly that r-dlp version), validates SHA-256 and the executable version,
then atomically installs it in
`/cache/tools/r-dlp`. The cache volume retains it across container replacements.
Offline startup uses the verified cached executable or the bundled v0.3.4 copy,
which the image build pins by its SHA-256. Releases without a valid signature are
not installed; the verified copy stays.
Restart only the companion to pick up a new r-dlp release:
`docker compose restart companion`. Set `GLYPH_RDLP_VERSION=0.3.4` to pin a
version or `GLYPH_RDLP_AUTO_UPDATE=0` to keep the verified local copy without
checking GitHub. An explicit `GLYPH_RDLP_PATH` override bypasses this updater.

A persistent native r-dlp process is started in advance, multiplexes concurrent
lookups over HTTP/2, and reuses connections and visitor context (older r-dlp
binaries fall back to a worker pool). Searches ask YouTube's web search
directly. yt-dlp remains installed for metadata and as the fallback for
searches and extraction. To temporarily use the original Python worker
backend, override `GLYPH_RDLP_PATH` with an empty value in Compose and recreate
the companion service.

The companion keeps a bounded cache of resolved YouTube URLs in memory and
streams audio ranges without keeping a persistent audio library here. Duplicate
requests for the same video share one lookup. Audio and metadata work have
separate capacity limits.

The Worker caches search results and can keep audio in the R2 bucket
`glyph-covers` (prefix `audio/`). Cached audio can play while this machine is
off; uncached YouTube requests still need the companion.

If the machine is off, only YouTube is missing: the Worker answers 503 for it
and every other source keeps working.

## YouTube recovery with Cloudflare One

The companion tries the normal connection first. If YouTube rejects a media
link, it requests a fresh one. If access is still denied or extraction fails,
it can retry through Cloudflare One (WARP). It runs yt-dlp and fetches the
media through the same local HTTP proxy because YouTube can bind a link to
the requesting IP. Seeks reuse the proxy link for up to five minutes.
Interrupted transfers resume at the first missing byte when the format,
revision and file size still match.

On Docker Desktop, connect Cloudflare One in **Local proxy** mode on the host.
The default is `http://host.docker.internal:40000`. To verify reachability
from the container, run
`docker compose exec companion curl -fsS --max-time 8 -x http://host.docker.internal:40000 https://www.cloudflare.com/cdn-cgi/trace`
and check for `warp=on` or `warp=plus`. The output contains your public IP.
Set `GLYPH_WARP_PROXY` in `.env` to a different reachable HTTP proxy or leave
its value empty to disable fallback. Recreate the companion after changes.
On Linux, the host's loopback address is usually unreachable from a bridge
network. Keep the proxy private and use an endpoint reachable from the
container. A missing proxy does not prevent normal playback.

This leaves the host connection and Cloudflare Tunnel alone. WARP chooses
the egress IP and may reuse it. Post-quantum encryption protects the tunnel
and does not control IP assignment.

## Switch it off and on

From any computer, through the Worker's admin API (needs the Worker secret
`ADMIN_PASSWORD_HASH`):

```bash
glyph-server remote login https://api.glyph.my
glyph-server remote companion off
glyph-server remote companion on
```

The Worker then stops calling the companion at once. Directly on this
machine instead:

YouTube can be paused without stopping anything: while the companion is off
it answers every Worker request with 403 Forbidden, and the app simply shows
no YouTube results. It takes effect at once and survives restarts (the switch
is a file in the cache volume).

```bash
docker compose exec companion glyph-server companion status
docker compose exec companion glyph-server companion off
docker compose exec companion glyph-server companion on
```

Run them inside your companion Compose directory.

## Update

Nothing to do: Watchtower pulls the weekly image. By hand:
`docker compose pull && docker compose up -d`.
