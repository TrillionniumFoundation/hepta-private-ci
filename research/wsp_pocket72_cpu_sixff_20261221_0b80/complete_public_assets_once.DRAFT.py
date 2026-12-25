"""One fixed public download event. No package installation/import or model load."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import signal
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

EVENT = 'wsp0b80-pocket72-rog-cpu-public-completion-v1'
ROOT = Path('/home/qian-qi') / EVENT
PRIOR = Path('/home/qian-qi/wsp0b80-pocket72-rog-cpu-public-download-v1')
PRIOR_COMPLETE_BYTES = 689207395
NEW_BYTES = 25444744
BASE_REPO = 'convaiinnovations/laya-multilingual'
BASE_REV = 'e4e9ddf21a7b1903b7acffd8814ad4307bf63a67'
BASE_BYTES = 678201614
WHEEL_BYTES = 36450525
META_CAP = 4 << 20


def need(ok, code):
    if not ok: raise ValueError(code)


def sha(body): return hashlib.sha256(body).hexdigest()


def jb(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def unique(body):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'DUPLICATE_JSON_KEY'); out[key] = value
        return out
    return json.loads(body, object_pairs_hook=pairs)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


class Recorder:
    def __init__(self): self.bytes = 0; self.files = []
    def write(self, name, body):
        need(Path(name).name == name and len(body) <= 1 << 20, 'METADATA_FILE_CAP')
        need(self.bytes + len(body) <= META_CAP and len(self.files) < 100, 'METADATA_TOTAL_CAP')
        self.bytes += len(body)
        fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as out: out.write(body); out.flush(); os.fsync(out.fileno())
        pin = {'name': name, 'bytes': len(body), 'sha256': sha(body)}; self.files.append(pin)
        return pin
    def json(self, name, value): return self.write(name, jb(value))


def stop_alarm(*_): raise TimeoutError('DOWNLOAD_WALL_BUDGET')


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (650 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, stop_alarm); signal.alarm(180)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    need(os.geteuid() == 1000 and sys.flags.no_site and len(sys.argv) == 4, 'OPERATOR_NO_SITE_ARGV')
    source = sys.orig_argv[sys.orig_argv.index('-c') + 1].encode()
    protocol_raw, lock_raw, base_raw = [base64.b64decode(x, validate=True) for x in sys.argv[1:]]
    need(len(protocol_raw) <= 16384 and len(lock_raw) <= 128 << 10 and len(base_raw) <= 16384,
         'CONTROL_INPUT_CAP')
    p, lock, base = map(unique, (protocol_raw, lock_raw, base_raw))
    need(p['status'] == 'FROZEN_APPROVED_ONCE' and p['event'] == EVENT
         and p['source'] == {'bytes': len(source), 'sha256': sha(source)}, 'FROZEN_SOURCE')
    for name, body in [('DEPENDENCY_LOCK.json', lock_raw), ('BASE_MANIFEST.json', base_raw)]:
        need(p['inputs'][name] == {'bytes': len(body), 'sha256': sha(body)}, 'CONTROL_INPUT_PIN')
    need(base['repository'] == BASE_REPO and base['revision'] == BASE_REV
         and sum(x['size'] for x in base['files'].values()) == BASE_BYTES
         and set(base['files']) == {'encoder/config.json', 'model.safetensors', 'rl_agent_config.json',
                                  'tokenizer/tokenizer.json', 'tokenizer/tokenizer_config.json'}, 'FIVE_PUBLIC_BASE_FILES')
    need(lock['wheel_count'] == len(lock['wheels']) == 32
         and lock['wheel_bytes'] == sum(x['bytes'] for x in lock['wheels']) == WHEEL_BYTES, 'WHEEL_TOTAL')
    objects = []
    for name, pin in sorted(base['files'].items()):
        objects.append({'name': 'base/' + name, 'bytes': pin['size'], 'sha256': pin['sha256'],
                        'url': 'https://huggingface.co/' + BASE_REPO + '/resolve/' + BASE_REV + '/' + name,
                        'kind': 'public_base'})
    for row in lock['wheels']:
        url = urllib.parse.urlsplit(row['url'])
        need(url.scheme == 'https' and url.hostname == 'files.pythonhosted.org'
             and url.username is None and url.password is None and not url.query and not url.fragment
             and Path(row['filename']).name == row['filename'], 'PUBLIC_WHEEL_URL')
        objects.append({key: row[key] for key in ('bytes', 'sha256', 'url')} |
                       {'name': 'wheels/' + row['filename'], 'kind': 'public_wheel'})
    need(len(objects) == 37 and len({x['name'] for x in objects}) == 37, 'OBJECT_AXIS')
    os.umask(0o077); ROOT.mkdir(mode=0o700, exist_ok=False); fsync_dir(ROOT.parent)
    recorder = Recorder(); recorder.write('SOURCE.py', source); recorder.write('PROTOCOL.json', protocol_raw)
    recorder.write('DEPENDENCY_LOCK.json', lock_raw); recorder.write('BASE_MANIFEST.json', base_raw)
    ledger = {'object_attempts': 0, 'HTTP_open_attempts': 0, 'redirects': 0, 'body_bytes_received': 0,
              'body_bytes_written': 0, 'objects_completed': 0, 'network_automatic_retries': 0,
              'prior_files_verified': 0, 'prior_bytes_verified': 0}
    records = []; failure = None; prior_result = None
    recorder.json('START.json', {'event': EVENT, 'ledger': ledger, 'objects': objects,
                                'credentials_used': False, 'package_or_model_imports': 0})
    try:
        def verify_prior(path, pin, retain=False):
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            with os.fdopen(fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == 1000
                     and not before.st_mode & 0o022 and before.st_size == pin['bytes'], 'PRIOR_REGULAR_EXTENT')
                count = 0; digest = hashlib.sha256(); parts = []
                while True:
                    block = stream.read(min(65536, pin['bytes'] - count + 1))
                    if not block: break
                    count += len(block); need(count <= pin['bytes'], 'PRIOR_READ_CAP'); digest.update(block)
                    if retain: parts.append(block)
                after = os.fstat(stream.fileno())
            fields = ('st_dev','st_ino','st_size','st_mode','st_uid','st_gid','st_nlink','st_mtime_ns','st_ctime_ns')
            need(all(getattr(before,k)==getattr(after,k) for k in fields) and count == pin['bytes']
                 and digest.hexdigest() == pin['sha256'], 'PRIOR_COMPLETE_BYTE_IDENTITY')
            return b''.join(parts) if retain else count
        prior_raw = verify_prior(PRIOR / 'RESULT.json', p['prior_failed_result'], retain=True)
        prior_result = unique(prior_raw); recorder.write('PRIOR_FAILED_RESULT.json', prior_raw)
        need(prior_result['complete'] is False and prior_result['failure'] == {'class':'TimeoutError'}
             and prior_result['event'] == PRIOR.name and len(prior_result['objects']) == 26
             and prior_result['ledger']['objects_completed'] == 25, 'EXACT_PRIOR_FAILED_EVENT')
        need(all(prior_result['objects'][i]['complete'] is True
                 and all(prior_result['objects'][i][key] == objects[i][key] for key in ('name','bytes','sha256'))
                 for i in range(25)) and prior_result['objects'][25]['complete'] is False
             and prior_result['objects'][25]['received'] == prior_result['objects'][25]['written'] == 0,
             'FIXED_COMPLETE_PREFIX_AND_ZERO_BODY_LAST_ATTEMPT')
        free = os.statvfs(ROOT); need(free.f_bavail * free.f_frsize >= 2 << 30, 'DISK_RESERVE_2GIB')
        tls = ssl.create_default_context()
        need(tls.check_hostname and tls.verify_mode == ssl.CERT_REQUIRED, 'TLS_DEFAULT_VERIFICATION')
        class Redirects(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                parsed = urllib.parse.urlsplit(newurl); host = parsed.hostname or ''
                need(parsed.scheme == 'https' and parsed.username is None and parsed.password is None
                     and (host in ('huggingface.co', 'files.pythonhosted.org')
                          or host.endswith(('.huggingface.co', '.hf.co', '.amazonaws.com', '.cloudfront.net'))),
                     'FIXED_PUBLIC_REDIRECT_SCOPE')
                ledger['redirects'] += 1; need(ledger['redirects'] <= 40, 'REDIRECT_TOTAL_CAP')
                return super().redirect_request(req, fp, code, msg, headers, newurl)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                            urllib.request.HTTPSHandler(context=tls), Redirects())
        for i, item in enumerate(objects):
            rel = PurePosixPath(item['name']); need(not rel.is_absolute() and '..' not in rel.parts, 'FIXED_RELATIVE_PATH')
            target = (PRIOR if i < 25 else ROOT).joinpath(*rel.parts)
            if i >= 25: target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            row = {'index': i, 'name': item['name'], 'bytes': item['bytes'], 'sha256': item['sha256'],
                   'received': 0, 'written': 0, 'complete': False, 'path': str(target),
                   'origin': 'prior_verified_complete' if i < 25 else 'new_fixed_attempt'}; records.append(row)
            recorder.json('INTENT_' + str(i).zfill(2) + '.json', row)
            if i < 25:
                count = verify_prior(target, item)
                ledger['prior_files_verified'] += 1; ledger['prior_bytes_verified'] += count
                ledger['objects_completed'] += 1; row['complete'] = True; row['verified_bytes'] = count
                row['observed_sha256'] = item['sha256']
                recorder.json('OBSERVED_' + str(i).zfill(2) + '.json', row)
                continue
            need(ledger['prior_files_verified'] == 25 and ledger['prior_bytes_verified'] == PRIOR_COMPLETE_BYTES,
                 'ALL_PRIOR_BYTES_VERIFIED_BEFORE_ANY_NEW_REQUEST')
            ledger['object_attempts'] += 1; ledger['HTTP_open_attempts'] += 1
            h = hashlib.sha256()
            try:
                with opener.open(urllib.request.Request(item['url'], headers={'Accept-Encoding': 'identity'}), timeout=20) as stream:
                    need(stream.status == 200 and stream.headers.get('Content-Encoding', 'identity') == 'identity', 'HTTP_FORMAT')
                    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                    with os.fdopen(fd, 'wb') as out:
                        while True:
                            block = stream.read(min(1 << 20, item['bytes'] - row['received'] + 1))
                            if not block: break
                            row['received'] += len(block); ledger['body_bytes_received'] += len(block)
                            need(row['received'] <= item['bytes'], 'OBJECT_OVERSIZE')
                            out.write(block); h.update(block)
                            row['written'] += len(block); ledger['body_bytes_written'] += len(block)
                        out.flush(); os.fsync(out.fileno())
                row['observed_sha256'] = h.hexdigest()
                need(row['received'] == item['bytes'] and row['observed_sha256'] == item['sha256'], 'OBJECT_BYTE_IDENTITY')
                row['complete'] = True; ledger['objects_completed'] += 1; fsync_dir(target.parent)
            finally:
                recorder.json('OBSERVED_' + str(i).zfill(2) + '.json', row)
        need(ledger['objects_completed'] == 37 and ledger['body_bytes_written'] == NEW_BYTES
             and ledger['prior_files_verified'] == 25 and ledger['prior_bytes_verified'] == PRIOR_COMPLETE_BYTES,
             'ALL_PUBLIC_OBJECTS_COMPLETE')
    except BaseException as exc:
        failure = {'class': type(exc).__name__}
        if isinstance(exc, ValueError): failure['code'] = str(exc)[:128]
        if isinstance(exc, urllib.error.HTTPError): failure['http_status'] = exc.code; exc.close()
        if type(getattr(exc, 'errno', None)) is int: failure['errno'] = exc.errno
    result = {'schema': 'hepta-pocket72-cpu-public-download-result-v1', 'event': EVENT,
              'complete': failure is None, 'failure': failure, 'source_sha256': sha(source),
              'protocol_sha256': sha(protocol_raw), 'ledger': ledger, 'objects': records,
              'prior_failure_retained': True, 'prior_failed_result_pin': p['prior_failed_result'],
              'prior_event_stays_failed': PRIOR.name, 'closure_is_two_distinct_events': True,
              'model_calls': 0, 'package_imports': 0, 'installations': 0,
              'wire_headers_and_TLS_overhead_not_counted': True,
              'CPU_before_result': time.process_time(), 'wall_before_result': time.monotonic() - started}
    pin = recorder.json('RESULT.json', result); fsync_dir(ROOT); fsync_dir(ROOT.parent)
    print(json.dumps({'event': EVENT, 'result': pin, 'complete': result['complete'], 'failure': failure,
                      'ledger': ledger, 'metadata_bytes': recorder.bytes,
                      'CPU_after_fsync': time.process_time(), 'wall_after_fsync': time.monotonic() - started},
                     sort_keys=True), flush=True)
    need(failure is None and time.process_time() < 30 and time.monotonic() - started < 180,
         'TERMINAL_SUCCESS_AND_POSTFLUSH_BUDGET')


if __name__ == '__main__': main()
