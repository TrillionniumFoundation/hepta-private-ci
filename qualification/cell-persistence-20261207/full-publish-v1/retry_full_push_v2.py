"""Reconcile and retry one exact research ref without changing credentials."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback


ROOT = Path('/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v1')
REPO = ROOT/'repo.git'
HEAD = '341777be94de28c67fd006a30d1afc5a482cebfb'
BASE = 'd15fcc8df8e74ce363ef34378a3eef0b84d0b3c5'
REF = 'refs/heads/work/cell-continuation-ca1a-checkpoint-20261207-v1'
PRIOR_SHA = '73d366f3cd5e80aea06f8b82d791cb42a8ca273f9a0ace374be7ee80a570cfda'
BUNDLE_SHA = '8670db4c173e1e7f99a602b7611995f11aa37115c48b87363bab589db0e8abdc'
PATTERNS = [r'GH\d{3}', r'HTTP[/0-9. ]*\b[45]\d\d\b', r'curl \d+',
    r'RPC failed', r'failed to push some refs', r'remote rejected',
    r'pre-receive hook declined', r'Repository rule violations',
    r'large files detected', r'exceeds GitHub.s file size limit',
    r'Authentication failed', r'could not read Username', r'non-fast-forward',
    r'Permission denied', r'unexpected disconnect', r'remote end hung up',
    r'Connection timed out', r'Connection reset', r'Broken pipe',
    r'pack exceeds maximum allowed size', r'HTTP/2 stream', r'unpack failed',
    r'failed to write', r'No space left on device', r'push declined',
    r'secret scanning', r'blocked by repository protection', r'protected branch']


def main():
    os.umask(0o077)
    output = ROOT/'FULL_PUBLICATION_RETRY.v2.json'
    if output.exists():
        raise ValueError('inspect existing fixed retry receipt')
    began = time.monotonic()
    record = dict(schema='hepta.full-fixed-publication-retry.v1', status='STARTED',
        target_ref=REF, expected_commit=HEAD, base_commit=BASE,
        prior_receipt_sha256=PRIOR_SHA, force_used=False, main_modified=False,
        authentication_modified=False, steps=[])
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_TRACE='0', GIT_CURL_VERBOSE='0')

    def git(*args):
        print(json.dumps(dict(stage=args[0])), flush=True)
        started = time.monotonic()
        run = subprocess.run(['/usr/bin/git', '--git-dir', str(REPO),
            '-c', 'credential.interactive=false', '-c', 'gc.auto=0', *args],
            capture_output=True, env=env, timeout=600 if args[0] == 'push' else 120)
        combined = run.stdout.decode(errors='replace')+'\n'+run.stderr.decode(errors='replace')
        step = dict(operation=args[0], returncode=run.returncode,
            wall_seconds=time.monotonic()-started,
            stdout_bytes=len(run.stdout), stderr_bytes=len(run.stderr),
            stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),
            stderr_sha256=hashlib.sha256(run.stderr).hexdigest(),
            diagnostic_categories=sorted(set(match.group(0)
                for pattern in PATTERNS for match in re.finditer(pattern, combined, re.I))))
        record['steps'].append(step)
        print(json.dumps(step), flush=True)
        if run.returncode:
            raise RuntimeError('git '+args[0]+' exited '+str(run.returncode))
        return run.stdout.decode().strip()

    try:
        previous = (ROOT/'FULL_PUBLICATION_RECEIPT.v1.json').read_bytes()
        if hashlib.sha256(previous).hexdigest() != PRIOR_SHA:
            raise ValueError('original failure receipt changed')
        prior = json.loads(previous)
        if (len(prior['verified_parts']) != 558 or prior['bundle']['sha256'] != BUNDLE_SHA
                or prior['expected_commit'] != HEAD or prior['target_ref'] != REF):
            raise ValueError('original verified source identity differs')
        bundle = ROOT/'hepta-cell-continuation-ca1a-v1.bundle'
        with bundle.open('rb') as stream:
            bundle_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        if bundle.stat().st_size != 143880272 or bundle_sha != BUNDLE_SHA:
            raise ValueError('original full bundle bytes changed')
        if git('rev-parse', REF) != HEAD:
            raise ValueError('local fixed research ref differs')
        git('merge-base', '--is-ancestor', BASE, HEAD)
        before = git('ls-remote', '--heads', 'origin', REF)
        if before:
            if before.split() != [HEAD, REF]:
                raise ValueError('existing remote research ref differs')
            record['push_status'] = 'ALREADY_PRESENT_EXACT'
        else:
            git('push', '--porcelain', 'origin', REF+':'+REF)
            record['push_status'] = 'PUSHED_NEW_RESEARCH_REF'
        if git('ls-remote', '--heads', 'origin', REF).split() != [HEAD, REF]:
            raise ValueError('final remote exact readback differs')
        record.update(status='PUBLISHED_FULL_FIXED_INTEGRATED_CHECKPOINT',
            remote_readback_commit=HEAD, bundle_sha256=BUNDLE_SHA)
    except BaseException as error:
        record.update(status='FAILED_OR_UNCONFIRMED', error=dict(
            type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        record['wall_seconds'] = time.monotonic()-began
        body = (json.dumps(record, sort_keys=True, indent=2)+'\n').encode()
        with output.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(dict(status=record['status'], receipt=str(output), bytes=len(body),
            sha256=hashlib.sha256(body).hexdigest())), flush=True)
    if record['status'] != 'PUBLISHED_FULL_FIXED_INTEGRATED_CHECKPOINT':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
