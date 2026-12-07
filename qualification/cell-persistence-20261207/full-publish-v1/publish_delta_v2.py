"""Publish the fixed original v2 delta after the original v1 is remote."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import time
import traceback


ROOT = Path('/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v2')
ORIGINAL = ROOT.parent/'git-checkpoint-ca1a-v1'
REPO = ORIGINAL/'repo.git'
MANIFEST_SHA = '6fb8974a87b76e3defc2141380816110eeef96298c4f87f451ec940b16c81b0d'
BUNDLE_SHA = 'defa9dee8f3882b05ad49c2f795d79e49f3ecf296d4b34ac46e6eebb9c21c3b4'
BUNDLE_BYTES = 2055937
HEAD = 'b4a7146efc07ef3ae507952d48ff617d2685c075'
BASE = '341777be94de28c67fd006a30d1afc5a482cebfb'
BASE_REF = 'refs/heads/work/cell-continuation-ca1a-checkpoint-20261207-v1'
REF = 'refs/heads/work/cell-continuation-ca1a-checkpoint-20261207-v2'
FINAL = ROOT/'hepta-cell-continuation-ca1a-v2-delta.bundle'


def read_checked(path, size, sha):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid()
                or before.st_nlink != 1 or before.st_size != size
                or before.st_mode & 0o022):
            raise ValueError('fixed file owner, mode, size, or type differs')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(size + 1)
        after = os.fstat(fd)
        version = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if version(before) != version(after) or len(raw) != size:
            raise ValueError('fixed file changed while reading')
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError('fixed file hash differs')
        return raw
    finally:
        os.close(fd)


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    os.umask(0o077)
    lock = (ORIGINAL/'object-transport-v2'/'run.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    env = dict(os.environ)
    for key in ('GIT_CURL_VERBOSE', 'GIT_TRACE', 'GIT_TRACE_CURL', 'GIT_TRACE_PACKET'):
        env.pop(key, None)
    env['GIT_TERMINAL_PROMPT'] = '0'
    result = dict(schema='hepta.fixed-delta-publication.v1', status='STARTED',
        original_commit=HEAD, original_base=BASE, target_ref=REF,
        bundle_sha256=BUNDLE_SHA, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        main_modified=False, force_used=False, authentication_modified=False,
        scientific_acceptance_claimed=False, steps=[])
    began = time.monotonic()

    def git(*args, permit_error=False):
        started = time.monotonic()
        run = subprocess.run(['/usr/bin/git', '--git-dir', str(REPO),
            '-c', 'credential.interactive=false', '-c', 'gc.auto=0', *args],
            env=env, capture_output=True, timeout=300 if args[0] == 'push' else 120)
        record = dict(operation=args[0], returncode=run.returncode,
            wall_seconds=time.monotonic()-started,
            stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),
            stderr_sha256=hashlib.sha256(run.stderr).hexdigest())
        if args[0] in ('push', 'ls-remote'):
            message = run.stdout.decode(errors='replace') + '\n' + run.stderr.decode(errors='replace')
            record['diagnostic_categories'] = sorted(set(re.findall(
                r'HTTP[/0-9. ]*\b[45]\d\d\b|GH\d{3}|RPC failed|curl \d+|remote end hung up|non-fast-forward|Repository rule violations',
                message, re.I)))
        result['steps'].append(record)
        print(json.dumps(record), flush=True)
        if run.returncode and not permit_error:
            raise RuntimeError('git operation failed; safe diagnostics retained')
        return run, record

    def remote(ref):
        run, _ = git('ls-remote', '--heads', 'origin', ref)
        fields = run.stdout.decode().strip().split()
        if not fields:
            return None
        if len(fields) != 2 or fields[1] != ref or not re.fullmatch('[0-9a-f]{40}', fields[0]):
            raise ValueError('exact remote ref response differs')
        return fields[0]

    try:
        manifest = json.loads(read_checked(ROOT/'MANIFEST.json', 1997, MANIFEST_SHA))
        expected = dict(base_commit=BASE, expected_commit=HEAD, ref=REF,
            bundle_sha256=BUNDLE_SHA, bundle_size=BUNDLE_BYTES, remote_root=str(ROOT))
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise ValueError('fixed delta manifest identity differs')
        if len(manifest['parts']) != 8:
            raise ValueError('fixed delta part count differs')
        if remote(BASE_REF) != BASE:
            raise ValueError('original base has not been published exactly')
        offset = 0
        assembled = bytearray()
        for index, part in enumerate(manifest['parts']):
            if part['index'] != index or part['offset'] != offset or not 0 < part['size'] <= 262144:
                raise ValueError('fixed delta coverage differs')
            assembled.extend(read_checked(ROOT/'parts'/f'{index:06d}.part', part['size'], part['sha256']))
            offset += part['size']
        if offset != BUNDLE_BYTES or hashlib.sha256(assembled).hexdigest() != BUNDLE_SHA:
            raise ValueError('fixed delta assembled hash differs')
        if FINAL.exists():
            read_checked(FINAL, BUNDLE_BYTES, BUNDLE_SHA)
        else:
            with FINAL.open('xb') as stream:
                stream.write(assembled)
                stream.flush()
                os.fsync(stream.fileno())
            read_checked(FINAL, BUNDLE_BYTES, BUNDLE_SHA)
        result['parts_verified'] = len(manifest['parts'])
        git('bundle', 'verify', str(FINAL))
        heads, _ = git('bundle', 'list-heads', str(FINAL))
        if heads.stdout.decode().strip() != HEAD + ' ' + REF:
            raise ValueError('fixed delta advertised head differs')
        git('fetch', '--no-tags', str(FINAL), REF + ':' + REF)
        actual, _ = git('rev-parse', REF)
        if actual.stdout.decode().strip() != HEAD:
            raise ValueError('fixed local delta head differs')
        git('merge-base', '--is-ancestor', BASE, HEAD)
        current = remote(REF)
        if current not in (None, HEAD):
            raise ValueError('remote research branch already differs')
        if current is None:
            for attempt in range(3):
                push, diagnostic = git('push', '--porcelain', 'origin', HEAD + ':' + REF, permit_error=True)
                diagnostic['same_original_commit_attempt'] = attempt+1
                observed = remote(REF)
                if observed == HEAD:
                    break
                if observed is not None or push.returncode == 0:
                    raise ValueError('remote readback does not match original push')
                if not any('408' in x for x in diagnostic['diagnostic_categories']) or attempt == 2:
                    raise RuntimeError('original delta remains unconfirmed after bounded transport')
        if remote(REF) != HEAD:
            raise ValueError('final exact delta readback differs')
        result.update(status='PUBLISHED_EXACT_ORIGINAL_DELTA', remote_readback_commit=HEAD)
    except BaseException as error:
        result.update(status='FAILED_OR_UNCONFIRMED', error=dict(type=type(error).__name__,
            message=str(error), traceback=traceback.format_exc()))
    finally:
        result['wall_seconds'] = time.monotonic()-began
        receipt = write_new(ROOT/('PUBLICATION-'+str(time.time_ns())+'.json'), result)
        print(json.dumps(dict(status=result['status'], **receipt)), flush=True)
    if result['status'] != 'PUBLISHED_EXACT_ORIGINAL_DELTA':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
