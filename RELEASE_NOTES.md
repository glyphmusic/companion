# Glyph Companion 0.5.1

- The r-dlp updater's messages end with the matching Glyph error code (GX-CMP-001, GX-CMP-002, GX-CMP-003).
- The Cloudflare tunnel uses http2 instead of QUIC, so idle connections no longer hang on home routers and Docker Desktop.
- The updater checks once an hour instead of every 5 minutes and also updates cloudflared.
