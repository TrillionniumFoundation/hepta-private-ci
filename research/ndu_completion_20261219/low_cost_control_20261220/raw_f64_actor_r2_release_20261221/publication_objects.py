"""Transfer only the Git objects needed to read 21 exact published raw96 blobs."""
import argparse
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import time
import traceback


ROOT = Path('/home/qian-qi/hepta-raw96-282018167c22/r2')
FREEZE = 'research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_actor_native_20261221/SOURCE_FREEZE.json'
HEX = re.compile(r'[0-9a-f]{40}')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def write(path, data):
    require(not path.exists() and not path.is_symlink(), 'Create-only artifact: ' + str(path))
    with path.open('xb') as stream:
        require(stream.write(data) == len(data), 'Short artifact write')


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def git(repo, args, data=None, log=None):
    command = ['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.autocrlf=false', *args]
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null', GIT_TERMINAL_PROMPT='0')
    started = time.monotonic()
    try:
        result = subprocess.run(command, cwd=repo, env=env, input=data, capture_output=True, timeout=30, check=False)
        record = dict(command=command, actual_exit_code=result.returncode, stdout=digest(result.stdout),
                      stderr=digest(result.stderr), elapsed_seconds=time.monotonic() - started, timed_out=False)
    except subprocess.TimeoutExpired as error:
        if log is not None:
            index = len(list(log.glob('*.json')))
            write(log / (str(index) + '.stdout'), error.stdout or b'')
            write(log / (str(index) + '.stderr'), error.stderr or b'')
            write(log / (str(index) + '.json'), encoded(dict(command=command, actual_exit_code=None, timed_out=True)))
        raise
    if log is not None:
        index = len(list(log.glob('*.json')))
        write(log / (str(index) + '.stdout'), result.stdout)
        write(log / (str(index) + '.stderr'), result.stderr)
        write(log / (str(index) + '.json'), encoded(record))
    require(result.returncode == 0, 'Git byte operation failed: ' + ' '.join(args))
    return result.stdout


def object_id(kind, raw):
    return hashlib.sha1(kind.encode() + b' ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def fixed_paths(plan):
    paths = sorted(name[5:] for name in plan['members'] if name.startswith('repo/'))
    require(len(paths) == 20 and FREEZE not in paths, '20 transferred sources/helpers plus new freeze')
    paths.append(FREEZE)
    for name in paths:
        pure = PurePosixPath(name)
        require(not pure.is_absolute() and '..' not in pure.parts and str(pure) == name, 'Relative Git path')
    return sorted(paths)


def working_files(repo, paths, plan):
    result = {}
    for name in paths:
        path = repo / name
        require(path.is_file() and not path.is_symlink(), 'Regular published source')
        require(all(not p.is_symlink() for p in path.parents if p.is_relative_to(repo)), 'No symlinked parent')
        result[name] = digest(path.read_bytes())
        if name != FREEZE:
            row = plan['members']['repo/' + name]
            require(result[name] == {k: row[k] for k in ('bytes', 'sha256')}, 'Transferred source drift')
    return result


def prepare(args, plan, report):
    repo = args.repo.resolve()
    paths = fixed_paths(plan)
    before = working_files(repo, paths, plan)
    objects, files = {}, {}

    def keep(oid, kind):
        require(HEX.fullmatch(oid), 'Exact Git object ID')
        raw = git(repo, ['cat-file', kind, oid])
        require(object_id(kind, raw) == oid, 'Raw Git object mismatch')
        item = dict(type=kind, **digest(raw), data_base64=base64.b64encode(raw).decode())
        require(oid not in objects or objects[oid] == item, 'Object collision in byte inventory')
        objects[oid] = item
        return raw

    commit = keep(args.publication, 'commit')
    first = commit.splitlines()[0]
    require(first.startswith(b'tree '), 'Commit tree header')
    root_tree = first[5:].decode('ascii')
    for name in paths:
        oid = root_tree
        parts = PurePosixPath(name).parts
        for index, part in enumerate(parts):
            raw, cursor, entries = keep(oid, 'tree'), 0, {}
            while cursor < len(raw):
                space, nul = raw.index(b' ', cursor), raw.index(b'\0', cursor)
                mode, entry = raw[cursor:space], raw[space + 1:nul]
                require(nul + 21 <= len(raw) and entry not in entries, 'Well formed unique tree entry')
                entries[entry] = (mode, raw[nul + 1:nul + 21].hex())
                cursor = nul + 21
            mode, oid = entries[part.encode()]
            require(mode in ((b'100644', b'100755') if index == len(parts) - 1 else (b'40000',)), 'Expected tree/blob mode')
        blob = keep(oid, 'blob')
        require(digest(blob) == before[name], 'Publication source differs from working bytes')
        files[name] = dict(oid=oid, **before[name])
    require(working_files(repo, paths, plan) == before, 'Working source changed')
    capsule = dict(schema='hepta.raw96.publication-read-objects.v1', publication=args.publication,
                   plan=digest(args.plan.read_bytes()), files=files, objects=objects,
                   scope='Minimal commit/tree/blob read database; no parent history or complete repository claim')
    compressed = lzma.compress(encoded(capsule), preset=1, check=lzma.CHECK_CRC64)
    require(len(compressed) <= 2 * 1024**2 and shutil.disk_usage(args.capsule.parent).free >= 32 * 1024**2,
            'Bounded metadata capsule and local reserve')
    write(args.capsule, compressed)
    report.update(capsule=digest(compressed), files=files, objects=len(objects), source_files_unchanged=True)


def install(args, plan, report):
    require(plan['remote_root'] == str(ROOT) and args.repo.resolve() == ROOT / 'input/repo', 'Owned ROG repository')
    require(args.receipt.parent.resolve() == ROOT / 'transport', 'Owned receipt directory')
    marker = json.loads((ROOT / 'TASK.json').read_bytes())
    require(marker['plan_sha256'] == args.plan_sha256, 'Owned task plan binding')
    compressed = args.capsule.read_bytes()
    require(digest(compressed)['sha256'] == args.capsule_sha256 and len(compressed) <= 2 * 1024**2,
            'Bounded fixed capsule bytes')
    capsule = json.loads(lzma.decompress(compressed))
    require(capsule['schema'] == 'hepta.raw96.publication-read-objects.v1'
            and capsule['publication'] == args.publication and capsule['plan'] == digest(args.plan.read_bytes())
            and sorted(capsule['files']) == fixed_paths(plan), 'Publication capsule schema and membership')
    before = working_files(args.repo, fixed_paths(plan), plan)
    require(before == {name: {k: row[k] for k in ('bytes', 'sha256')} for name, row in capsule['files'].items()},
            'Remote working files differ from publication capsule')
    objects = {}
    for oid, row in capsule['objects'].items():
        require(HEX.fullmatch(oid) and row['type'] in ('commit', 'tree', 'blob'), 'Bounded Git object type')
        raw = base64.b64decode(row['data_base64'], validate=True)
        require(digest(raw) == {k: row[k] for k in ('bytes', 'sha256')}
                and object_id(row['type'], raw) == oid, 'Transferred raw object mismatch')
        objects[oid] = (row['type'], raw)
    require(args.publication in objects and objects[args.publication][0] == 'commit', 'Exact commit object')
    require(not (args.repo / '.git').exists() and not (args.repo / '.git').is_symlink(), 'Create-only object database')
    log = ROOT / 'transport/publication_object_logs'
    log.mkdir(mode=0o700)
    git(args.repo, ['init', '--quiet', '--template=', '--initial-branch=raw96-publication'], log=log)
    for oid, (kind, raw) in sorted(objects.items()):
        actual = git(args.repo, ['hash-object', '-w', '-t', kind, '--stdin'], raw, log).decode().strip()
        require(actual == oid, 'Stored Git object differs')
    for name, row in capsule['files'].items():
        actual = git(args.repo, ['cat-file', 'blob', args.publication + ':' + name], log=log)
        require(digest(actual) == before[name], 'Published Git blob differs from executed source')
    require(before == working_files(args.repo, fixed_paths(plan), plan)
            and args.capsule.read_bytes() == compressed, 'Publication inputs changed during install')
    report.update(capsule=digest(compressed), files=before, objects=len(objects), source_files_unchanged=True,
                  scope='21 exact Git blob reads only; no full private-ci checkout or history claim')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'install'))
    for name in ('plan', 'repo', 'capsule', 'receipt'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('plan-sha256', 'publication'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--capsule-sha256')
    args = parser.parse_args()
    require(HEX.fullmatch(args.publication) and digest(args.plan.read_bytes())['sha256'] == args.plan_sha256,
            'Exact publication and existing plan identity')
    plan = json.loads(args.plan.read_bytes())
    require(plan['schema'] == 'hepta.raw96.transport-plan.v1', 'Existing byte migration plan')
    started, code = time.monotonic(), 1
    report = dict(mode=args.mode, publication=args.publication, plan=digest(args.plan.read_bytes()),
                  source=digest(Path(__file__).read_bytes()), scientific_execution=False, automatic_retry=False)
    try:
        (prepare if args.mode == 'prepare' else install)(args, plan, report)
        code = 0
    except BaseException:
        report['failure'] = traceback.format_exc()
    report.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started)
    write(args.receipt, encoded(report))
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
