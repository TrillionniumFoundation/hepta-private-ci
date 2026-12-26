"""Fixed-revision public metadata plus two B-W01 calibration-stage artifacts."""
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
import urllib.parse
import urllib.request

REPO = 'dengzhe-hou/Model-Space-Programming'
REVISION = '469f8c659c5e67ebb6b9e70118fbad80e5a056ea'
MANIFEST = Path('/home/alex/work/wsp-r22-msp-hf-manifest-ef7f2d66edc9-v1/manifest.raw.json')
MANIFEST_SHA = '043bea6ba5149a2bbe0c65c4ae5923b8e335ce61543c9b36a16a59b20f59aeec'
ROOT = Path('/home/alex/work/wsp-r22-msp-bw01-core-ef7f2d66edc9-v1')
KEY = 'wsp-r22-msp-bw01-cal-intake-ef7f2d66edc9-v1'
SELECTED = {'track_b/B-W01/checkpoint/original.npz': ('original.npz', 762),
            'track_b/B-W01/calibration.pt': ('calibration.pt', 3952)}
HOSTS = {'huggingface.co', 'cas-bridge.xethub.hf.co', 'cdn-lfs.huggingface.co',
         'cdn-lfs-us-1.huggingface.co', 'cdn-lfs-eu-1.huggingface.co',
         'us.aws.cdn.hf.co', 'eu.aws.cdn.hf.co'}
START, CPU = time.monotonic(), time.process_time()
FETCHES = []
ROOT.mkdir(mode=0o700)
(ROOT / 'assets').mkdir(mode=0o700)


def sha(b): return hashlib.sha256(b).hexdigest()


def save(name, b):
    with (ROOT / name).open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    fd = os.open((ROOT / name).parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path': name, 'bytes': len(b), 'sha256': sha(b)}


def jsave(name, obj):
    return save(name, (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n').encode())


def permitted(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme != 'https' or u.hostname not in HOSTS or u.port not in (None, 443) or u.username is not None or u.password is not None:
        raise ValueError('URL is not on the fixed public HTTPS metadata/artifact host set')


def public_url(url):
    u = urllib.parse.urlsplit(url)
    return {'origin_and_path': urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, '', '')),
            'query_sha256': sha(u.query.encode()) if u.query else None}


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, record): self.record, self.count = record, 0
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.count += 1
        if self.count > 3: raise ValueError('redirect limit')
        permitted(newurl)
        self.record['redirects'].append({'status': code, 'from': public_url(req.full_url), 'to': public_url(newurl)})
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, name, cap, exact_size=None, identity=None):
    if len(FETCHES) >= 3: raise RuntimeError('logical HTTP budget exhausted')
    permitted(url)
    rec = {'url': url, 'cap': cap, 'redirects': []}; FETCHES.append(rec)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirect(rec),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    begin = time.monotonic()
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Hepta-WSP-R22-BW01-intake/1'}, method='GET')
        with opener.open(req, timeout=15) as response:
            permitted(response.url)
            rec['status'] = response.status
            rec['final_url'] = public_url(response.url)
            rec['headers'] = {k: response.headers.get(k) for k in ('Content-Type', 'Content-Length', 'ETag', 'X-Repo-Commit')}
            length = response.headers.get('Content-Length')
            if length is not None and int(length) > cap: raise ValueError('declared body exceeds cap')
            body = response.read(cap + 1)
            if len(body) > cap or exact_size is not None and len(body) != exact_size: raise ValueError('body extent mismatch')
        if identity is not None:
            if identity.get('lfs'):
                match = sha(body) == identity['lfs']['oid']
                algorithm = 'sha256-lfs-object'
            else:
                match = hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == identity['oid']
                algorithm = 'sha1-git-blob'
            if not match: raise ValueError('pinned object identity mismatch')
            rec['upstream_identity_verified'] = algorithm
        rec['artifact'] = save(name, body)
        return body
    except BaseException as error:
        rec['exception_type'] = type(error).__name__
        rec['message'] = str(error)
        raise
    finally: rec['wall_seconds'] = time.monotonic() - begin


def timeout(signum, frame): raise TimeoutError('bounded intake deadline')


signal.signal(signal.SIGALRM, timeout); signal.alarm(90)
try:
    manifest_bytes = MANIFEST.read_bytes()
    if sha(manifest_bytes) != MANIFEST_SHA: raise ValueError('frozen upstream manifest identity differs')
    expected = {f['path']: f for f in json.loads(manifest_bytes)['tasks']['B-W01']['files']}
    tree_url = 'https://huggingface.co/api/datasets/' + REPO + '/tree/' + REVISION + '/track_b/B-W01?recursive=true&expand=false'
    tree_raw = get(tree_url, 'tree.raw.json', 524288)
    tree = json.loads(tree_raw)
    if not isinstance(tree, list): raise ValueError('tree metadata is not a list')
    entries = {f['path']: f for f in tree if f.get('type') == 'file'}
    if set(entries) != set(expected): raise ValueError('pinned subtree does not match all five manifest files')
    for path, info in entries.items():
        if info.get('size') != expected[path]['bytes']: raise ValueError('manifest/API extent differs: ' + path)
        if re.fullmatch('[0-9a-f]{40}', info.get('oid', '')) is None: raise ValueError('invalid Git object identity')
        if info.get('lfs') and (info['lfs'].get('size') != expected[path]['bytes'] or re.fullmatch('[0-9a-f]{64}', info['lfs'].get('oid', '')) is None):
            raise ValueError('invalid LFS object identity')
    index = {'schema': 'msp-bw01-pinned-asset-index-v1', 'repository': REPO, 'revision': REVISION,
             'manifest_sha256': MANIFEST_SHA, 'tree_sha256': sha(tree_raw), 'files': entries,
             'download_policy': 'Only checkpoint and calibration; evaluation/scoring not downloaded in this stage'}
    index_receipt = jsave('ASSET_INDEX.json', index)
    assets = []
    for path, (filename, size) in SELECTED.items():
        if size != expected[path]['bytes']: raise ValueError('selected extent differs from locked manifest')
        get('https://huggingface.co/datasets/' + REPO + '/resolve/' + REVISION + '/' + path,
            'assets/' + filename, size, exact_size=size, identity=entries[path])
        assets.append(FETCHES[-1]['artifact'])
    result = {'schema': 'msp-bw01-calibration-intake-result-v1', 'status': 'COMPLETE_CALIBRATION_ONLY',
              'idempotency_key': KEY, 'revision': REVISION, 'index': index_receipt, 'assets': assets,
              'fetches': FETCHES, 'evaluation_or_scoring_files_downloaded': False, 'deserialization_or_model_execution': False,
              'wall_seconds': time.monotonic() - START, 'process_cpu_seconds': time.process_time() - CPU,
              'ru_maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    receipt = jsave('DOWNLOAD_RESULT.json', result)
    print(json.dumps({'status': result['status'], 'result': receipt, 'index': index_receipt, 'assets': assets}, sort_keys=True), flush=True)
except BaseException as error:
    failed = {'status': 'FAILED_CALIBRATION_INTAKE', 'idempotency_key': KEY, 'fetches': FETCHES,
              'error_type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc(),
              'evaluation_or_scoring_files_downloaded': False, 'wall_seconds': time.monotonic() - START}
    receipt = jsave('DOWNLOAD_FAILURE.json', failed)
    print(json.dumps({'status': failed['status'], 'failure': receipt, 'message': str(error)}, sort_keys=True), flush=True)
    raise
finally: signal.alarm(0)
