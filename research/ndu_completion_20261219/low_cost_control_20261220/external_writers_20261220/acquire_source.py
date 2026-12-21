"""Retain official UCI Dataset 80 bytes without parsing labels or running a model.

Run only after the external evaluation source, models and selection are frozen.
The download link is resolved from the official dataset page. This program does
not install packages, retry requests, extract ZIP members or modify old data.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path, PurePosixPath
import sys
import urllib.parse
import urllib.request
import zipfile

PAGE = "https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits"
HOSTS = {"archive.ics.uci.edu", "www.archive.ics.uci.edu"}
MEMBERS = ("optdigits.tra", "optdigits.tes")
SOURCE_NAMES = ("PROTOCOL.md", "contract.py", "prepare_cohort.py", "law_codec.py",
                "export_laws.py", "metrics.py", "score_laws.py", "run_paths.py",
                "analyze.py", "acquire_source.py")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_freeze():
    """Require the complete published source set before any network request."""
    directory = Path(__file__).resolve().parent
    raw = (directory / "SOURCE_FREEZE.json").read_bytes()
    fixed = json.loads(raw)
    if (fixed.get("schema") != "hepta.external-writers.freeze.v1"
            or set(fixed.get("source_sha256", {})) != set(SOURCE_NAMES)):
        raise ValueError("Missing or incomplete external source freeze")
    for key in ("parent_sha256", "model_bundle_sha256", "training_sha256"):
        if not isinstance(fixed.get(key), dict) or not fixed[key]:
            raise ValueError("Missing frozen parent/model identity group: " + key)
    if len(fixed.get("selection_sha256", "")) != 64:
        raise ValueError("Missing frozen validation selection identity")
    for name in SOURCE_NAMES:
        if digest((directory / name).read_bytes()) != fixed["source_sha256"][name]:
            raise ValueError("External source changed before acquisition: " + name)
    return digest(raw), fixed["source_sha256"]["acquire_source.py"]


def checked_url(url):
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS
            or parsed.port not in (None, 443) or parsed.username or parsed.password):
        raise ValueError("Only the official UCI HTTPS host is permitted")
    return url


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, target):
        target = checked_url(urllib.parse.urljoin(request.full_url, target))
        return super().redirect_request(request, response, code, message, headers, target)


class DownloadLinks(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base, self.links = base, set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        url = urllib.parse.urljoin(self.base, href)
        parsed = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(parsed.path)
        if (parsed.hostname in HOSTS and path.startswith("/static/public/80/")
                and path.endswith(".zip")):
            self.links.add(checked_url(url))


def fetch(url, maximum_bytes):
    opener = urllib.request.build_opener(OfficialRedirect())
    request = urllib.request.Request(checked_url(url), headers={
        "User-Agent": "Hepta-NDU-fixed-model-evaluation/1.0",
        "Accept-Encoding": "identity"})
    chunks, total = [], 0
    with opener.open(request, timeout=30) as response:
        final_url = checked_url(response.geturl())
        if response.status != 200:
            raise ValueError("Expected an HTTP 200 response")
        while True:
            chunk = response.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > maximum_bytes:
                raise ValueError("Official response exceeds the declared byte limit")
            chunks.append(chunk)
        metadata = dict(request_url=url, final_url=final_url, status=response.status,
                        content_type=response.headers.get("Content-Type"),
                        bytes=total, retrieved_utc=datetime.now(timezone.utc).isoformat())
    content = b"".join(chunks)
    metadata["sha256"] = digest(content)
    return content, metadata


def run(destination):
    freeze_sha, source_sha = source_freeze()
    started = datetime.now(timezone.utc).isoformat()
    html, page = fetch(PAGE, 2 * 1024 * 1024)
    (destination / "official_page.html").write_bytes(html)
    parser = DownloadLinks(page["final_url"])
    parser.feed(html.decode("utf-8"))
    if len(parser.links) != 1:
        raise ValueError("Expected one official Dataset 80 ZIP link, with no fallback source")
    archive, download = fetch(next(iter(parser.links)), 4 * 1024 * 1024)
    (destination / "source.zip").write_bytes(archive)
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        infos = package.infolist()
        if (len(infos) > 32 or len({item.filename for item in infos}) != len(infos)
                or sum(item.file_size for item in infos) > 8 * 1024 * 1024):
            raise ValueError("Unexpected archive layout or declared expanded size")
        for item in infos:
            name = PurePosixPath(item.filename)
            if name.is_absolute() or ".." in name.parts or item.file_size > 4 * 1024 * 1024:
                raise ValueError("Archive member fails the bounded layout check")
        names = {item.filename for item in infos if not item.is_dir()}
        if not set(MEMBERS).issubset(names):
            raise ValueError("Expected the two exact official optdigits member names")
        layout = [dict(name=item.filename, bytes=item.file_size, crc32=item.CRC)
                  for item in infos]
    if source_freeze() != (freeze_sha, source_sha):
        raise ValueError("Source freeze changed during acquisition")
    result = dict(schema="hepta.ndu.external-writers.acquisition.v1", completed=True,
                  source_sha256=source_sha, source_freeze_sha256=freeze_sha,
                  started_utc=started,
                  completed_utc=datetime.now(timezone.utc).isoformat(),
                  dataset_page=PAGE, archive_sha256=download["sha256"],
                  resolved_download_url=download["final_url"],
                  page=page, download=download, layout=layout,
                  dataset_doi="10.24432/C50P49", license="CC BY 4.0",
                  creators=["E. Alpaydin", "C. Kaynak"], publication_year=1998,
                  labels_parsed=False, model_executed=False, automatic_retry=False)
    (destination / "acquisition.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(completed=True, source_sha256=source_sha,
                          archive_sha256=download["sha256"], archive_bytes=len(archive))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    try:
        run(output)
    except Exception as error:
        result = dict(completed=False, error_type=type(error).__name__, error=str(error),
                      source_sha256=digest(Path(__file__).read_bytes()),
                      labels_parsed=False, model_executed=False, automatic_retry=False)
        (output / "failure.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result), file=sys.stderr)
        raise SystemExit(2)
