"""Verify and publish one fixed full integrated checkpoint through existing Git."""

from pathlib import Path
import hashlib
import json
import os
import stat
import subprocess
import time
import traceback


ROOT = Path('/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v1')
REPO = ROOT/'repo.git'
MANIFEST_SHA = '9321736b2527a1a6a07c1dc86cb07a33c847533a886f183c6a68cb6b2138c46a'
BUNDLE_SHA = '8670db4c173e1e7f99a602b7611995f11aa37115c48b87363bab589db0e8abdc'
HEAD = '341777be94de28c67fd006a30d1afc5a482cebfb'
BASE = 'd15fcc8df8e74ce363ef34378a3eef0b84d0b3c5'
REF = 'refs/heads/work/cell-continuation-ca1a-checkpoint-20261207-v1'
FINAL = ROOT/'hepta-cell-continuation-ca1a-v1.bundle'
RECEIPT = ROOT/'FULL_PUBLICATION_RECEIPT.v1.json'


def checked_bytes(path, expected_size, expected_sha):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        if (not stat.S_ISREG(a.st_mode) or a.st_uid != os.geteuid()
                or a.st_nlink != 1 or a.st_size != expected_size or a.st_mode & 0o022):
            raise ValueError('part identity, owner, mode, or size differs')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            body = stream.read()
        b = os.fstat(fd)
        version = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if version(a) != version(b) or len(body) != expected_size:
            raise ValueError('part changed while reading')
        if hashlib.sha256(body).hexdigest() != expected_sha:
            raise ValueError('part SHA differs from original manifest')
        return body, dict(path=str(path), bytes=len(body), sha256=expected_sha,
                          version=list(version(a)), uid=a.st_uid,
                          mode=stat.S_IMODE(a.st_mode))
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    if RECEIPT.exists():
        raise ValueError('original publication receipt already exists; inspect it')
    env = dict(os.environ)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_TRACE='0', GIT_CURL_VERBOSE='0')
    record = dict(schema='hepta.full-fixed-integrated-publication.v1', status='STARTED',
        publication_scope='FULL_FIXED_INTEGRATED_CHECKPOINT_SINCE_EXISTING_BASE',
        expected_commit=HEAD, base_commit=BASE, target_ref=REF,
        main_modified=False, force_used=False, scientific_acceptance_claimed=False,
        unrelated_parallel_branch_histories_claimed=False, steps=[])
    started = time.monotonic()

    def git(*args):
        print(json.dumps(dict(stage='git', operation=args[0])), flush=True)
        run = subprocess.run(['/usr/bin/git', '--git-dir', str(REPO),
            '-c', 'credential.interactive=false', '-c', 'gc.auto=0', *args],
            env=env, capture_output=True, timeout=600 if args[0] == 'push' else 180)
        step = dict(operation=args[0], returncode=run.returncode,
            stdout_sha256=hashlib.sha256(run.stdout).hexdigest(),
            stderr_sha256=hashlib.sha256(run.stderr).hexdigest())
        record['steps'].append(step)
        if run.returncode:
            known = ['Authentication failed', 'could not read Username', 'non-fast-forward',
                     'Repository not found', 'Permission denied', 'Connection timed out']
            step['recognized_failure'] = [x for x in known if x.encode() in run.stderr]
            raise RuntimeError('git '+args[0]+' failed with '+str(run.returncode))
        return run.stdout

    try:
        manifest_path = ROOT/'MANIFEST.v2.json'
        raw, manifest_identity = checked_bytes(manifest_path, 92180, MANIFEST_SHA)
        manifest = json.loads(raw)
        if (manifest['bundle_sha256'] != BUNDLE_SHA or manifest['bundle_size'] != 143880272
                or len(manifest['parts']) != 558):
            raise ValueError('original fixed bundle commitment differs')
        offset, verified = 0, []
        for index, part in enumerate(manifest['parts']):
            if part['index'] != index or part['offset'] != offset:
                raise ValueError('original part coverage is not contiguous')
            _, check = checked_bytes(ROOT/'parts'/f'{index:06d}.part', part['size'], part['sha256'])
            verified.append(dict(index=index, offset=offset, **check))
            offset += part['size']
        if offset != manifest['bundle_size']:
            raise ValueError('original byte coverage differs')
        record['manifest'] = manifest_identity
        record['verified_parts'] = verified
        print(json.dumps(dict(stage='all_parts_verified', parts=len(verified), bytes=offset)), flush=True)
        if not FINAL.exists():
            temporary = ROOT/'full-bundle-assembly.create-only.tmp'
            total = hashlib.sha256()
            with temporary.open('xb') as stream:
                for part in manifest['parts']:
                    data, _ = checked_bytes(ROOT/'parts'/f"{part['index']:06d}.part", part['size'], part['sha256'])
                    stream.write(data)
                    total.update(data)
                stream.flush()
                os.fsync(stream.fileno())
            if temporary.stat().st_size != manifest['bundle_size'] or total.hexdigest() != BUNDLE_SHA:
                raise ValueError('assembled original full bundle hash differs')
            os.link(temporary, FINAL)
            temporary.unlink()
        with FINAL.open('rb') as stream:
            whole = hashlib.file_digest(stream, 'sha256').hexdigest()
        if FINAL.stat().st_size != manifest['bundle_size'] or whole != BUNDLE_SHA:
            raise ValueError('published local full bundle differs')
        record['bundle'] = dict(path=str(FINAL), bytes=manifest['bundle_size'], sha256=whole)
        git('bundle', 'verify', str(FINAL))
        if git('bundle', 'list-heads', str(FINAL)).decode().strip() != HEAD+' '+REF:
            raise ValueError('bundle head or ref differs')
        git('fetch', '--no-tags', str(FINAL), REF+':'+REF)
        if git('rev-parse', REF).decode().strip() != HEAD:
            raise ValueError('fetched fixed commit differs')
        git('merge-base', '--is-ancestor', BASE, HEAD)
        record['fixed_interval_commits'] = int(git('rev-list', '--count', BASE+'..'+HEAD))
        before = git('ls-remote', '--heads', 'origin', REF).decode().strip()
        if before:
            if before.split() != [HEAD, REF]:
                raise ValueError('target remote research ref already differs')
            record['push_status'] = 'ALREADY_PRESENT_SAME_COMMIT'
        else:
            git('push', '--porcelain', 'origin', REF+':'+REF)
            record['push_status'] = 'PUSHED_NEW_RESEARCH_BRANCH'
        after = git('ls-remote', '--heads', 'origin', REF).decode().strip()
        if after.split() != [HEAD, REF]:
            raise ValueError('exact remote readback did not match')
        record['remote_readback_commit'] = HEAD
        record['status'] = 'PUBLISHED_FULL_FIXED_INTEGRATED_CHECKPOINT'
    except BaseException as error:
        record['status'] = 'FAILED_OR_UNCONFIRMED'
        record['error'] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    finally:
        record['wall_seconds'] = time.monotonic()-started
        body = (json.dumps(record, sort_keys=True, indent=2)+'\n').encode()
        with RECEIPT.open('xb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({k:v for k,v in record.items() if k not in ('steps', 'verified_parts')}, sort_keys=True), flush=True)
        print(json.dumps(dict(receipt=str(RECEIPT), bytes=len(body), sha256=hashlib.sha256(body).hexdigest())), flush=True)
    if record['status'] != 'PUBLISHED_FULL_FIXED_INTEGRATED_CHECKPOINT':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
