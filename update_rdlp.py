"""Install the GitHub release dependency before the server starts."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

BUNDLED = Path('/usr/local/bin/r-dlp')
CACHED = Path('/cache/tools/r-dlp')
REPO = 'https://github.com/glyphmusic/r-dlp'
VERSION = re.compile(r'v?(\d+\.\d+\.\d+)')
# Public half of the Glyph release key (glyph_protocol::release).
RELEASE_KEY = Path('/usr/local/lib/glyph/release-key.pub')


def version(path):
    result = subprocess.run([str(path), '--version'], capture_output=True,
                            text=True, timeout=5, check=True)
    value = result.stdout.strip()
    if not VERSION.fullmatch(value):
        raise ValueError('Invalid executable version')
    return value.removeprefix('v')


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                return digest.hexdigest()
            digest.update(chunk)


def _remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError('Dependency download budget exhausted')
    return min(6, seconds)


def fetch(url, limit, deadline):
    request = urllib.request.Request(url, headers={'User-Agent': 'glyph-companion-rdlp-updater'})
    with urllib.request.urlopen(request, timeout=_remaining(deadline)) as response:
        chunks = bytearray()
        while True:
            _remaining(deadline)
            chunk = response.read(min(65536, limit + 1 - len(chunks)))
            chunks.extend(chunk)
            if len(chunks) > limit:
                raise ValueError('Dependency download too large')
            if not chunk:
                return bytes(chunks)


def latest_tag(deadline):
    """Resolve the latest stable release tag via GitHub's redirect without
    spending unauthenticated REST API quota (60 req/hr per IP)."""
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(
        f'{REPO}/releases/latest',
        method='HEAD',
        headers={'User-Agent': 'glyph-companion-rdlp-updater'},
    )
    try:
        opener.open(request, timeout=_remaining(deadline))
    except urllib.error.HTTPError as err:
        if err.code in (301, 302, 303, 307, 308):
            location = err.headers.get('Location', '')
            marker = '/releases/tag/'
            if marker in location:
                return location.rsplit(marker, 1)[1].split('?', 1)[0].strip('/')
        raise
    raise ValueError('Expected a redirect to the latest stable release')


def verify_signature(checksums, signature, tag, key=None):
    """minisign must accept the checksum list with the Glyph release key, and
    its trusted comment must name r-dlp and this tag."""
    expected = f'glyph-release repo=glyphmusic/r-dlp tag={tag}'
    key = key or RELEASE_KEY
    with tempfile.TemporaryDirectory() as staging:
        listing = Path(staging) / 'SHA256SUMS.txt'
        listing.write_bytes(checksums)
        (Path(staging) / 'SHA256SUMS.txt.minisig').write_bytes(signature)
        result = subprocess.run(['minisign', '-V', '-p', str(key), '-m', str(listing), '-Q'],
                                capture_output=True, text=True, timeout=10)
    if result.returncode != 0 or result.stdout.strip() != expected:
        raise ValueError('Dependency checksums are not signed by the Glyph release key (GX-CMP-003)')


def target():
    arch = {'x86_64': 'x86_64', 'amd64': 'x86_64', 'aarch64': 'aarch64', 'arm64': 'aarch64'}.get(platform.machine().lower())
    if platform.system() != 'Linux' or not arch:
        raise ValueError('Unsupported dependency platform')
    return arch + '-unknown-linux-gnu'


def unpack(archive):
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as package:
        files = [member for member in package.getmembers() if member.name in ('r-dlp', './r-dlp')]
        if len(files) != 1 or not files[0].isfile() or not 0 < files[0].size <= 32 * 1024 * 1024:
            raise ValueError('Invalid dependency archive')
        # Read only the named regular file; never extract paths or links.
        return package.extractfile(files[0]).read()


def atomic_write(path, data, executable=False):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
        try:
            staged.write(data)
            staged.flush()
            if executable:
                os.chmod(temporary, 0o755)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def install(binary, destination, expected):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        candidate = Path(staging) / 'r-dlp'
        candidate.write_bytes(binary)
        candidate.chmod(0o755)
        if version(candidate) != expected:
            raise ValueError('Dependency executable version mismatch')
        metadata = {'version': expected, 'sha256': hashlib.sha256(binary).hexdigest()}
        # A crash between these replacements leaves an invalid cache, which
        # the next startup replaces with the trusted bundled fallback.
        atomic_write(destination.with_suffix('.json'), json.dumps(metadata).encode())
        os.replace(candidate, destination)


def cached_version(destination):
    try:
        metadata = json.loads(destination.with_suffix('.json').read_text())
        if sha256_file(destination) != metadata['sha256']:
            return None
        actual = version(destination)
        return actual if actual == metadata['version'] else None
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None


def update(destination=CACHED, bundled=BUNDLED, verified_cache=None):
    current = cached_version(destination)
    if not current:
        current = version(bundled)
        install(bundled.read_bytes(), destination, current)
    if verified_cache is not None:
        verified_cache.append(current)
    if os.environ.get('GLYPH_RDLP_AUTO_UPDATE', '1') == '0':
        return current
    deadline = time.monotonic() + 20
    requested = os.environ.get('GLYPH_RDLP_VERSION', 'latest')
    latest = requested == 'latest'
    if latest:
        requested = latest_tag(deadline)
    match = VERSION.fullmatch(requested)
    if not match:
        raise ValueError('Invalid dependency release version')
    desired = match.group(1)
    if desired == current:
        return current
    if latest:
        if tuple(map(int, desired.split('.'))) < tuple(map(int, current.split('.'))):
            return current
    asset = f'r-dlp-{desired}-{target()}.tar.gz'
    base = f'{REPO}/releases/download/v{desired}'
    with ThreadPoolExecutor(max_workers=2) as pool:
        listing_fut = pool.submit(fetch, base + '/SHA256SUMS.txt', 65536, deadline)
        sig_fut = pool.submit(fetch, base + '/SHA256SUMS.txt.minisig', 4096, deadline)
        listing = listing_fut.result()
        signature = sig_fut.result()
    verify_signature(listing, signature, f'v{desired}')
    checksums = listing.decode('ascii')
    expected = [line.split()[0] for line in checksums.splitlines()
                if len(line.split()) == 2 and line.split()[1].lstrip('*') == asset]
    if len(expected) != 1 or not re.fullmatch('[0-9a-fA-F]{64}', expected[0]):
        raise ValueError('Missing dependency checksum')
    archive = fetch(base + '/' + asset, 20 * 1024 * 1024, deadline)
    if hashlib.sha256(archive).hexdigest() != expected[0].lower():
        raise ValueError('Dependency archive checksum mismatch (GX-CMP-003)')
    install(unpack(archive), destination, desired)
    return desired


def main():
    configured = os.environ.get('GLYPH_RDLP_PATH', str(CACHED))
    if configured != str(CACHED):
        return 0  # Respect custom executables and the empty Python-backend override.
    verified_cache = []
    try:
        selected = update(verified_cache=verified_cache)
        print(f'r-dlp dependency ready: {selected}', file=sys.stderr)
        return 0
    except Exception as error:
        # Do not log request URLs or tokens. Offline startup uses verified cache.
        if verified_cache or cached_version(CACHED):
            print(f'r-dlp update unavailable ({type(error).__name__}); using verified cache (GX-CMP-001)', file=sys.stderr)
            return 0
        print(f'r-dlp cache unavailable ({type(error).__name__}); using bundled resolver (GX-CMP-002)', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
