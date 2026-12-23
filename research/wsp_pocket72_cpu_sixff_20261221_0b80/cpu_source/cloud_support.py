"""Fixed small private packs and one pinned public snapshot; no model import."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import time
import urllib.parse
import urllib.request
import zipfile

BASE_REPO = 'convaiinnovations/laya-multilingual'
BASE_REVISION = 'e4e9ddf21a7b1903b7acffd8814ad4307bf63a67'
BASE_FILES = {'encoder/config.json', 'model.safetensors', 'rl_agent_config.json',
              'tokenizer/tokenizer.json', 'tokenizer/tokenizer_config.json'}
BASE_TOTAL = 678201614


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jb(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + bytes([10])


def unique_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'DUPLICATE_JSON_KEY'); result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))


def read_bound(path, pin, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == pin['bytes'] <= cap, 'SMALL_REGULAR_PINNED_FILE')
        raw = f.read(cap + 1); after = os.fstat(f.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, k) == getattr(after, k) for k in fields), 'INPUT_CHANGED_DURING_READ')
    need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'INPUT_BYTE_IDENTITY')
    return raw


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def new_file(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fsync_dir(path.parent)


def unpack_exact(archive_path, destination, inventory, *, total_cap):
    """Inventory is frozen separately. No execute/import occurs in this function."""
    need(len(inventory) <= 64 and sum(x['bytes'] for x in inventory) <= total_cap,
         'PACK_DECLARED_CAP')
    expected = {x['name']: x for x in inventory}
    need(len(expected) == len(inventory), 'PACK_DUPLICATE_INVENTORY')
    destination.mkdir(mode=0o700, exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        rows = archive.infolist()
        need(len(rows) == len(expected) and {r.filename for r in rows} == set(expected)
             and not archive.comment, 'PACK_EXACT_NAMESPACE')
        need(sum(r.file_size for r in rows) <= total_cap, 'PACK_EXPANSION_CAP')
        for row in rows:
            rel = PurePosixPath(row.filename); pin = expected[row.filename]
            need(not rel.is_absolute() and '..' not in rel.parts and '\\' not in row.filename
                 and 1 <= len(rel.parts) <= 3 and not row.is_dir()
                 and stat.S_ISREG(row.external_attr >> 16) and not row.flag_bits & 1
                 and row.compress_type == zipfile.ZIP_STORED and row.file_size == pin['bytes'],
                 'PACK_MEMBER_CONTRACT')
            body = archive.read(row)
            need(len(body) == pin['bytes'] and sha(body) == pin['sha256'], 'PACK_MEMBER_SHA')
            target = destination.joinpath(*rel.parts)
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            new_file(target, body)


class Writer:
    def __init__(self, root):
        self.root = root; root.mkdir(mode=0o700, exist_ok=False)
        self.bytes = 0; self.files = []; self.names = set()

    def blob(self, name, raw, emergency=False):
        need(Path(name).name == name and name not in self.names, 'OUTPUT_BASENAME_AND_ONCE')
        need(type(raw) is bytes and len(raw) <= 256 << 10, 'OUTPUT_INDIVIDUAL_CAP')
        # Reserve room before writing; ordinary output is smaller than 2 MiB.
        cap = (2 << 20) if emergency else (1792 << 10)
        need(self.bytes + len(raw) <= cap and len(self.files) < 128, 'OUTPUT_AGGREGATE_CAP')
        self.bytes += len(raw); self.names.add(name)
        new_file(self.root / name, raw)
        item = {'name': name, 'bytes': len(raw), 'sha256': sha(raw)}
        self.files.append(item); return item

    def json(self, name, value, emergency=False):
        return self.blob(name, jb(value), emergency=emergency)

    def seal(self, target):
        manifest = self.json('OUTPUT_MANIFEST.json', {'schema': 'hepta-pocket72-cloud-output-v1',
                                                     'files': list(self.files)})
        need(not target.exists(), 'BUNDLE_ALREADY_EXISTS')
        with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_STORED) as archive:
            for pin in self.files:
                body = read_bound(self.root / pin['name'], pin, 256 << 10)
                row = zipfile.ZipInfo(pin['name'], (2026, 12, 21, 0, 0, 0))
                row.create_system = 3; row.external_attr = 0o100600 << 16
                archive.writestr(row, body)
        need(target.stat().st_size <= 2 << 20, 'BUNDLE_FINAL_CAP')
        with target.open('rb') as f: os.fsync(f.fileno())
        fsync_dir(target.parent)
        return manifest


def acquire_base(destination, manifest, ledger, writer):
    """No retries or model/API token. Exactly the five declared public files.

    A preexisting public Hub snapshot may be read, but this event never claims
    any cache was observed before it owns the runtime. Cache corruption fails.
    """
    need(manifest['repository'] == BASE_REPO and manifest['revision'] == BASE_REVISION
         and set(manifest['files']) == BASE_FILES
         and sum(x['size'] for x in manifest['files'].values()) == BASE_TOTAL,
         'PINNED_FIVE_FILE_BASE_SCOPE')
    destination.mkdir(mode=0o700, exist_ok=False)
    cache = Path.home() / '.cache/huggingface/hub/models--convaiinnovations--laya-multilingual'
    records = []
    class Redirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            p = urllib.parse.urlsplit(newurl); host = p.hostname or ''
            allowed = host == 'huggingface.co' or host.endswith(('.huggingface.co', '.hf.co', '.amazonaws.com', '.cloudfront.net'))
            need(p.scheme == 'https' and allowed and p.username is None and p.password is None,
                 'PUBLIC_DOWNLOAD_REDIRECT_SCOPE')
            ledger['public_redirects'] += 1
            need(ledger['public_redirects'] <= 40, 'PUBLIC_REDIRECT_CAP')
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    opener = urllib.request.build_opener(Redirects())
    for name, pin in sorted(manifest['files'].items()):
        target = destination / name; target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        cached = cache / 'snapshots' / BASE_REVISION / name
        record = {'name': name, 'expected_bytes': pin['size'], 'expected_sha256': pin['sha256'],
                  'read_bytes': 0, 'mode': None, 'complete': False}
        records.append(record)
        writer.json('PUBLIC_FILE_' + str(len(records)-1) + '_INTENT.json', dict(record))
        if cached.exists():
            resolved = cached.resolve(strict=True)
            need(resolved.is_relative_to(cache.resolve(strict=True)) and resolved.is_file()
                 and resolved.stat().st_size == pin['size'], 'PUBLIC_CACHE_FIXED_SCOPE')
            stream = resolved.open('rb'); record['mode'] = 'existing_public_cache'
            ledger['public_cache_files_opened'] += 1
        else:
            url = 'https://huggingface.co/' + BASE_REPO + '/resolve/' + BASE_REVISION + '/' + name
            ledger['public_download_attempts'] += 1
            stream = opener.open(urllib.request.Request(url, headers={'Accept-Encoding': 'identity'}), timeout=15)
            record['mode'] = 'one_public_https_attempt'
        h = hashlib.sha256()
        try:
            if record['mode'] == 'one_public_https_attempt':
                need(stream.status == 200 and stream.headers.get('Content-Encoding', 'identity') == 'identity',
                     'PUBLIC_DOWNLOAD_HTTP_FORMAT')
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as f:
                while True:
                    chunk = stream.read(min(1 << 20, pin['size'] - record['read_bytes'] + 1))
                    if not chunk: break
                    record['read_bytes'] += len(chunk); ledger['public_snapshot_bytes_read'] += len(chunk)
                    need(record['read_bytes'] <= pin['size'], 'PUBLIC_FILE_OVERSIZE')
                    h.update(chunk); f.write(chunk)
                f.flush(); os.fsync(f.fileno())
            need(record['read_bytes'] == pin['size'] and h.hexdigest() == pin['sha256'], 'PUBLIC_FILE_IDENTITY')
            record['complete'] = True; record['observed_sha256'] = h.hexdigest(); fsync_dir(target.parent)
        finally:
            stream.close()
            writer.json('PUBLIC_FILE_' + str(len(records)-1) + '_OBSERVED.json', dict(record))
    return records
