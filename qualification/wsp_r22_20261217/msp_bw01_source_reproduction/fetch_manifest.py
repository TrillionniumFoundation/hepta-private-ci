"""Bounded public Hugging Face repo/manifest metadata intake, with no credentials."""
from pathlib import Path
import hashlib
import json
import os
import re
import resource
import signal
import ssl
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path('/home/alex/work/wsp-r22-msp-hf-manifest-ef7f2d66edc9-v1')
REPO = 'dengzhe-hou/Model-Space-Programming'
KEY = 'wsp-r22-msp-hf-manifest-ef7f2d66edc9-v1'
START = time.monotonic()
CPU = time.process_time()
FETCHES = []
ROOT.mkdir(mode=0o700)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(name, b):
    with (ROOT / name).open('xb') as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return dict(path=name, bytes=len(b), sha256=sha(b))


def json_save(name, value):
    return save(name, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode())


def permitted(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'https' or u.hostname != 'huggingface.co' or u.port not in (None, 443) or u.username is not None or u.password is not None:
        raise ValueError('redirect/URL outside fixed public HTTPS host')
    if not (u.path == '/api/datasets/' + REPO or
            re.fullmatch('/datasets/' + re.escape(REPO) + '/resolve/[0-9a-f]{40}/manifest.json', u.path) or
            re.fullmatch('/api/resolve-cache/datasets/' + re.escape(REPO) + '/[0-9a-f]{40}/manifest.json', u.path)):
        raise ValueError('URL path is not repo metadata or the pinned manifest')


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, record):
        self.record = record
        self.count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.count += 1
        if self.count > 2:
            raise ValueError('redirect count exceeds two')
        permitted(newurl)
        self.record['redirects'].append({'status': code, 'from': req.full_url, 'to': newurl})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, name, cap):
    if len(FETCHES) >= 2:
        raise RuntimeError('logical HTTP request budget exhausted')
    permitted(url)
    record = dict(url=url, byte_cap=cap, redirects=[], request_headers={'Accept': 'application/json', 'User-Agent': 'Hepta-WSP-R22-manifest-audit/1'})
    FETCHES.append(record)
    # Suppress credential-bearing proxy/auth/cookie facilities. System TLS trust is retained.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(record),
                                        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    request = urllib.request.Request(url, headers=record['request_headers'], method='GET')
    started = time.monotonic()
    try:
        with opener.open(request, timeout=15) as response:
            record['status'] = response.status
            record['final_url'] = response.url
            permitted(response.url)
            record['response_headers'] = {k: response.headers.get(k) for k in ('Content-Type', 'Content-Length', 'ETag', 'X-Repo-Commit')}
            declared = response.headers.get('Content-Length')
            if declared is not None and int(declared) > cap:
                raise ValueError('declared body exceeds byte cap')
            body = response.read(cap + 1)
            if len(body) > cap:
                raise ValueError('actual body exceeds byte cap')
            value = json.loads(body)
            record['artifact'] = save(name, body)
            return value
    except BaseException as error:
        record['error_type'] = type(error).__name__
        record['error'] = str(error)
        raise
    finally:
        record['wall_seconds'] = time.monotonic() - started


def alarm(signum, frame):
    raise TimeoutError('metadata intake total deadline')


signal.signal(signal.SIGALRM, alarm)
signal.alarm(60)
try:
    json_save('STARTED.json', {'schema': 'msp-manifest-started-v1', 'idempotency_key': KEY, 'pid': os.getpid(),
                              'started_epoch_ns': time.time_ns(), 'scope': 'two public metadata GETs only'})
    info = fetch('https://huggingface.co/api/datasets/' + REPO, 'repo_info.raw.json', 524288)
    revision = info.get('sha')
    if info.get('id') != REPO or not isinstance(revision, str) or re.fullmatch('[0-9a-f]{40}', revision) is None:
        raise ValueError('dataset identity or immutable revision missing')
    siblings = [item.get('rfilename') for item in info.get('siblings', [])]
    if 'manifest.json' not in siblings:
        raise ValueError('exact advertised manifest.json absent in API siblings; no guessed file requested')
    manifest = fetch('https://huggingface.co/datasets/' + REPO + '/resolve/' + revision + '/manifest.json', 'manifest.raw.json', 2097152)
    result = {'schema': 'msp-official-manifest-intake-result-v1', 'status': 'COMPLETE_METADATA_ONLY',
              'repository': REPO, 'revision': revision, 'idempotency_key': KEY,
              'manifest_top_level_type': type(manifest).__name__,
              'manifest_top_level_keys': list(manifest) if isinstance(manifest, dict) else None,
              'sibling_count': len(siblings), 'fetches': FETCHES, 'checkpoint_or_target_downloaded': False,
              'python': sys.version, 'executable': sys.executable,
              'wall_seconds': time.monotonic() - START, 'process_cpu_seconds': time.process_time() - CPU,
              'ru_maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    artifact = json_save('RESULT.json', result)
    print(json.dumps({'status': result['status'], 'revision': revision, 'result': artifact,
                      'fetch_artifacts': [f['artifact'] for f in FETCHES]}, sort_keys=True), flush=True)
except BaseException as error:
    failed = {'schema': 'msp-official-manifest-intake-failure-v1', 'status': 'FAILED_METADATA_ONLY',
              'idempotency_key': KEY, 'fetches': FETCHES, 'exception_type': type(error).__name__,
              'message': str(error), 'traceback': traceback.format_exc(),
              'wall_seconds': time.monotonic() - START, 'checkpoint_or_target_downloaded': False}
    artifact = json_save('FAILURE.json', failed)
    print(json.dumps({'status': failed['status'], 'failure': artifact, 'message': str(error)}, sort_keys=True), flush=True)
    raise
finally:
    signal.alarm(0)
