"""Stable GitHub releases for Jumbo Cut Downloader on Windows."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from urllib.request import Request, urlopen

from localization import tr_text

VERSION = "1.6.1"
REPO = "Andyrud/JumboCutDownloader"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"


def version_key(version):
    if not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}(?:\.[0-9]{1,6})?", version):
        raise ValueError(tr_text("Unexpected release version."))
    return tuple(map(int, (version + ".0").split(".")[:3]))


def select_release(data, current=VERSION):
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = data["tag_name"]
    if not tag.startswith("v"):
        raise ValueError(tr_text("Unexpected release version."))
    version = tag[1:]
    if version_key(version) <= version_key(current):
        return None
    filename = f"JumboCutDownloader-{version}-Setup.exe"
    url = f"{RELEASES}/download/{tag}/{filename}"
    for asset in data["assets"]:
        if (asset.get("name") == filename and asset.get("state") == "uploaded"
                and asset.get("browser_download_url") == url
                and re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or "")
                and 0 < asset["size"] <= 512 * 1024**2):
            return version, url, asset["size"], asset["digest"][7:]
    raise ValueError(tr_text("No verifiable Windows installer was found in the release."))


def remove_old_installers():
    # Windows locks the installer during setup. Retry cleanup on later checks.
    cache = Path(tempfile.gettempdir()) / "JCD-installers"
    for path in cache.glob("JCD-*-Setup.exe"):
        match = re.fullmatch(r"JCD-([0-9.]+)-[a-z0-9_]{8}-Setup.exe", path.name)
        if match:
            try:
                if version_key(match[1]) <= version_key(VERSION):
                    path.unlink(missing_ok=True)
            except (OSError, ValueError):
                pass


def fetch_release():
    remove_old_installers()
    request = Request(API, headers={"Accept": "application/vnd.github+json",
                                    "User-Agent": "JumboCutDownloader/" + VERSION})
    with urlopen(request, timeout=12) as response:
        return select_release(json.loads(response.read(2 * 1024**2)))


def download(release, cancelled, progress):
    version, url, size, expected = release
    digest = hashlib.sha256()
    received = 0
    cache = Path(tempfile.gettempdir()) / "JCD-installers"
    cache.mkdir(exist_ok=True)
    target = tempfile.NamedTemporaryFile(dir=cache, prefix=f"JCD-{version}-",
                                         suffix="-Setup.exe", delete=False)
    path = Path(target.name)
    try:
        with target, urlopen(url, timeout=25) as response:
            if not response.geturl().startswith("https://"):
                raise ValueError(tr_text("The installer could not be verified."))
            while not cancelled.is_set():
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                received += len(chunk)
                if received > size:
                    raise ValueError(tr_text("The installer could not be verified."))
                target.write(chunk)
                digest.update(chunk)
                progress(received * 100 // size)
        if cancelled.is_set():
            raise InterruptedError()
        if received != size or digest.hexdigest() != expected:
            raise ValueError(tr_text("The installer could not be verified."))
        return path
    except Exception:
        path.unlink(missing_ok=True)
        raise


def setup_command(path, lang):
    return [str(path), "/SILENT", "/NORESTART", "/JCDUPDATE=1",
            "/LANG=" + lang, "/DIR=" + str(Path(sys.executable).parent)]
