# syntax=docker/dockerfile:1.7
# glyph-server as the Worker's yt-dlp companion: the native server plus
# yt-dlp, ffmpeg and Deno (yt-dlp needs a JS runtime for YouTube).
# Server sources come from the public repo; r-dlp uses checked release assets.
FROM rust:1-slim-trixie AS build
ARG SERVER_REF=v0.17.1
ARG RDLP_REF=v0.3.2
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates binutils && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git init glyph-server \
    && git -C glyph-server fetch --depth 1 https://github.com/glyphmusic/server.git "$SERVER_REF" \
    && git -C glyph-server checkout --detach FETCH_HEAD
WORKDIR /src/glyph-server
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/usr/local/cargo/git \
    --mount=type=cache,target=/src/glyph-server/target \
    cargo build --release -p glyph-server-native \
    && cp target/release/glyph-server /usr/local/bin/glyph-server \
    && strip /usr/local/bin/glyph-server

FROM debian:trixie-slim AS rdlp-build
ARG RDLP_VERSION=0.3.2
# The bundled fallback is pinned by hash: GitHub alone cannot change it.
# Raise these together with RDLP_VERSION (values from its SHA256SUMS.txt,
# after `minisign -Vm SHA256SUMS.txt -p release-key.pub` accepted it).
ARG RDLP_SHA256_X86_64=d9ace890f9e2e9fcadba864fdc0421918a2ccb291b02ac0d20f0a38c3e4841ab
ARG RDLP_SHA256_AARCH64=45acbb4773980954eea99e200f9b1d16532bc48ec10c1f14c5895d9d4ef0bbdb
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /rdlp
RUN set -eu; \
    case "$(dpkg --print-architecture)" in amd64) arch=x86_64; sum="$RDLP_SHA256_X86_64";; arm64) arch=aarch64; sum="$RDLP_SHA256_AARCH64";; *) exit 1;; esac; \
    asset="r-dlp-${RDLP_VERSION}-${arch}-unknown-linux-gnu.tar.gz"; \
    base="https://github.com/glyphmusic/r-dlp/releases/download/v${RDLP_VERSION}"; \
    curl --connect-timeout 10 --max-time 60 --retry 2 -fsSL "$base/$asset" -o "$asset"; \
    echo "$sum  $asset" | sha256sum -c -; \
    tar -xzf "$asset" ./r-dlp; \
    test "$(./r-dlp --version)" = "$RDLP_VERSION"

FROM debian:trixie-slim
ARG SERVER_REF
ARG RDLP_REF
LABEL io.glyph.server-revision=$SERVER_REF io.glyph.rdlp-revision=$RDLP_REF
RUN set -eu; \
    case "$(dpkg --print-architecture)" in amd64) deno_arch=x86_64;; arm64) deno_arch=aarch64;; *) exit 1;; esac; \
    apt-get update && apt-get install -y --no-install-recommends ca-certificates ffmpeg python3 curl unzip minisign; \
    curl --connect-timeout 10 --max-time 60 --retry 2 -fsSL https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp; \
    curl --connect-timeout 10 --max-time 60 --retry 2 -fsSL "https://github.com/denoland/deno/releases/latest/download/deno-${deno_arch}-unknown-linux-gnu.zip" -o /tmp/deno.zip; \
    unzip -q /tmp/deno.zip -d /usr/local/bin && rm /tmp/deno.zip; \
    chmod a+rx /usr/local/bin/yt-dlp /usr/local/bin/deno; \
    apt-get purge -y unzip && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*; \
    useradd -r -u 10001 -m glyph && chown glyph /usr/local/bin/yt-dlp && mkdir /cache && chown glyph /cache
COPY --from=build /usr/local/bin/glyph-server /usr/local/bin/glyph-server
COPY --from=rdlp-build /rdlp/r-dlp /usr/local/bin/r-dlp
COPY update_rdlp.py /usr/local/lib/glyph/update_rdlp.py
COPY entrypoint.sh /usr/local/lib/glyph/entrypoint.sh
# r-dlp updates at startup must carry a signature by this key.
COPY release-key.pub /usr/local/lib/glyph/release-key.pub
USER glyph
EXPOSE 8787
ENV GLYPH_BIND=0.0.0.0:8787
ENV GLYPH_RDLP_PATH=/cache/tools/r-dlp
# server.toml and bans.json live in the writable cache volume.
ENV GLYPH_CONFIG=/cache/server.toml
HEALTHCHECK --start-period=30s --start-interval=2s --interval=30s --timeout=5s CMD curl -fsS http://127.0.0.1:8787/v1/health >/dev/null || exit 1
# Resolve the latest checked release dependency before starting native workers.
# Offline startup uses a verified persistent copy or the bundled resolver.
ENTRYPOINT ["sh", "/usr/local/lib/glyph/entrypoint.sh"]
