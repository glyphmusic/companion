# Glyph Companion 0.5.3

- Includes Glyph Server 0.15.6, apps protocol 0.17.6 and r-dlp 0.3.1.
- r-dlp 0.3.1 handles several lookups at once and can cancel a running one; the bundled fallback is now 0.3.1.
- Faster startup (yt-dlp updates in the background), rotated container logs, and hourly update checks.
- r-dlp updates itself at startup as before; restart the companion to pick up a new release.
