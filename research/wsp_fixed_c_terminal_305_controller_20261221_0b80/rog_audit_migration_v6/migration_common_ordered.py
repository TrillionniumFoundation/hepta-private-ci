"""Bounded metadata primitives for an explicitly local resource envelope."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parent
EVENT = 'fixed-c-remaining289-local-audit-v6'
OLD_ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-resource-continuation-v5-20261221')
EXPECTED_ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-rog-audit-migration-v6-20261221')
OLD_SOURCE_SHA = '37e2ff4ec03d86f81f29230f83af2e8819dc77d73ca5e3add4f9ea1cca76ae78'
PREPARED_SHA = '0be66ccf338d3369db340b26b7d300cf6d0920280ea5358e51ef314af559d60d'
SEAL_SHA = '86940341af9542823878b35fbce80941e3dbd4ad83f6e67ea8de79c7ebe969a7'
RETIREMENT_SHA = '832faa3743eede5fe8c5e4b4723e56de154c687ff73e2c339b896bfe8ba4f2ca'
ENTRY_SHA = 'ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714'
CODE_SHA = '730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd'
OFFICIAL_SHA = 'c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def unique(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            need(k not in out, 'duplicate JSON key')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'nonfinite JSON'))


def read(path, cap=4 << 20, expected=None):
    path = Path(path)
    need(path.is_absolute() and '..' not in path.parts, 'absolute input path')
    for parent in (path, *path.parents):
        need(not parent.is_symlink(), 'no symlink in input path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_uid == os.geteuid() and 0 <= before.st_size <= cap, 'owned bounded regular file')
    raw = path.read_bytes()
    after = path.lstat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_uid', 'st_mode', 'st_nlink')
    need(all(getattr(before, k) == getattr(after, k) for k in fields) and
         len(raw) == before.st_size, 'stable complete file read')
    if expected is not None:
        if type(expected) is str:
            need(pin(raw)['sha256'] == expected, 'fixed file SHA')
        else:
            need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'fixed file identity')
    return raw


def create(path, raw):
    path = Path(path)
    need(path.is_absolute() and len(raw) <= 16 << 20, 'bounded absolute output')
    for parent in path.parents:
        need(not parent.is_symlink(), 'no output parent symlink')
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def mkdir(path):
    Path(path).mkdir(mode=0o700)


def load_originals():
    source = ROOT / 'original_source'
    raw = read(source / 'SOURCE_MANIFEST_FROZEN.json', 1 << 20, OLD_SOURCE_SHA)
    manifest = unique(raw)
    for item in manifest['files']:
        read(source / item['name'], 1 << 20, item)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source))
    import controller_common as c
    import colab_private_protocol as official
    need(pin(read(source / 'colab_private_protocol.py'))['sha256'] == OFFICIAL_SHA,
         'unchanged pure profile/attestation helper')
    return c, official, manifest, raw


def frozen_protocol():
    need(ROOT == EXPECTED_ROOT, 'fixed new owned execution root')
    raw = read(ROOT / 'PROTOCOL_ORDERED_FROZEN.json', 1 << 20)
    protocol = unique(raw)
    need(protocol['event'] == EVENT and protocol['scientific_entry_sha256'] == ENTRY_SHA and
         protocol['original_audit_prepared_sha256'] == PREPARED_SHA and
         protocol['global_seal_sha256'] == SEAL_SHA and protocol['a01_retirement_sha256'] == RETIREMENT_SHA,
         'fixed local resource contract')
    for name, expected in protocol['source_files'].items():
        read(ROOT / name, 4 << 20, expected)
    ready_raw = read(ROOT / 'PREPARED_LOCAL.json', 4 << 20, protocol['prepared_local'])
    ready = unique(ready_raw)
    plan_raw = read(ROOT / 'PREPARE_PLAN.json', 1 << 20, ready['plan'])
    plan = unique(plan_raw)
    for item in plan['metadata_files']:
        read(ROOT / 'metadata' / item['name'], item['cap'], item)
    for name, expected in plan['source_files'].items():
        read(ROOT / name, 1 << 20, expected)
    need([b['batch_index'] for b in ready['batches']] == list(range(1, 20)) and
         len({b['local_execution_id'] for b in ready['batches']}) == 19 and
         ready['case_count'] == 289 and ready['scientific_execution_started'] is False,
         'exact 19 new local slots')
    return protocol, raw, ready


def verify_retirement(raw):
    need(pin(raw)['sha256'] == RETIREMENT_SHA, 'exact original a01 retirement')
    old = unique(raw)['result']
    observation = old['receipts']['provision_observation']
    need(old['request_id'] == 'wsp0b80-fixedc-305-v2-a01' and old['state'] == 'REJECTED' and
         observation['phase'] == 'allocation_absent' and observation['runtime_submit_attempts'] == 1 and
         observation['kernel_submit_attempts'] == 0 and not old.get('adapter_job_id') and
         old['outcome']['original_request_must_not_be_replayed'] is True and
         old['outcome']['historical_allocation_outcome'] == 'unknown',
         'current absence retirement does not rewrite history')
    return old


def owned_bytes():
    total, count = 0, 0
    for base, directories, files in os.walk(ROOT, followlinks=False):
        for name in directories:
            need(not (Path(base) / name).is_symlink(), 'no linked task directory')
        for name in files:
            path = Path(base) / name
            need(not path.is_symlink(), 'no linked task file')
            count += 1
            total += path.stat().st_size
            need(count <= 2500 and total <= 320 << 20, 'whole owned task directory cap')
    return total
