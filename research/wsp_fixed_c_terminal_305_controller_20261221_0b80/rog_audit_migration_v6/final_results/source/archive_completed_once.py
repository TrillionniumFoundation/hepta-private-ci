"""Opaque archival only: no graph decode, scientific imports, or policy math."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-rog-audit-migration-v6-20261221')
OUT = ROOT / 'delivery_completed_snapshot_v1'
AGGREGATE_SHA = 'e218675191339e20c990476a74c2396ba7a0c69fc182dcc729d5a223c6f4e6ad'
TOTAL_CAP = 128 << 20
FILE_CAP = 16 << 20
ZIP_CAP = 32 << 20
START = time.monotonic()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def jb(x):
    return (json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n').encode()


def unique(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate metadata key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, 'nonfinite metadata'))


def check_budget():
    need(time.monotonic() - START < 50 and time.process_time() < 25,
         'opaque archival result reserve')


def read(path, expected=None):
    check_budget()
    p = Path(path)
    need(p.is_absolute() and '..' not in p.parts, 'absolute source path')
    for parent in (p, *p.parents):
        need(not parent.is_symlink(), 'no symbolic-link source')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= FILE_CAP,
             'bounded regular single-link file')
        raw = f.read(FILE_CAP + 1)
        b = os.fstat(f.fileno())
        need(len(raw) == a.st_size and (a.st_ino, a.st_size, a.st_mtime_ns) ==
             (b.st_ino, b.st_size, b.st_mtime_ns), 'unchanged read')
    if expected is not None:
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'source pin')
    return raw


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ZIP_CAP, ZIP_CAP))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    with (OUT / 'START.json').open('xb') as f:
        f.write(jb(dict(scope='opaque completed evidence archival', Actor=0, DP=0, LP=0,
                        graph_decodes=0, provider_calls=0, source=pin(read(__file__)))))
        f.flush(); os.fsync(f.fileno())
    metadata_raw = read(ROOT / 'DELIVERY_METADATA.zip')
    protocol = unique(read(ROOT / 'ARCHIVE_PROTOCOL_FROZEN.json'))
    need(pin(metadata_raw) == protocol['metadata_zip'], 'fixed delivery metadata bytes')
    need(pin(read(__file__)) == protocol['source'], 'fixed archival source')
    metadata = zipfile.ZipFile(io.BytesIO(metadata_raw))
    need(set(metadata.namelist()) == set(protocol['metadata_members']), 'metadata namespace')
    metadata_bytes = {n: metadata.read(n) for n in metadata.namelist()}
    for name, raw in metadata_bytes.items():
        need(pin(raw) == protocol['metadata_members'][name], 'metadata member pin')
    documents = {n: unique(raw) for n, raw in metadata_bytes.items()}
    ready = unique(read(ROOT / 'PREPARED_LOCAL.json'))
    aggregate = read(ROOT / 'aggregate_reconciled_once' / 'RESULT.json')
    need(pin(aggregate)['sha256'] == AGGREGATE_SHA, 'completed aggregate raw identity')
    records, objects, sources = [], set(), set()
    total = 0
    archive_path = OUT / 'Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip'
    with archive_path.open('xb') as f, zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED,
                                                     compresslevel=6, allowZip64=False) as z:
        def add(logical, path=None, expected=None, body=None):
            nonlocal total
            check_budget()
            need(logical and logical not in sources and '..' not in logical.split('/'),
                 'unique safe logical name')
            raw = read(path, expected) if body is None else body
            pp = pin(raw)
            total += len(raw)
            need(total <= TOTAL_CAP and len(records) < 5000, 'total input and file cap')
            obj = 'objects/' + pp['sha256']
            if obj not in objects:
                z.writestr(obj, raw)
                objects.add(obj)
            records.append(dict(logical_path=logical, original_path=str(path) if path else None,
                                object=obj, **pp))
            sources.add(logical)
            need(f.tell() <= ZIP_CAP - (2 << 20), 'archive reserve')

        for name, raw in metadata_bytes.items():
            add('metadata/' + name, body=raw)
        # No PAYLOAD archive or candidate/audit case is decoded here.
        for dirname in ('original_source', 'metadata', 'jobs', 'control', 'aggregate_reconciled_once'):
            for p in sorted((ROOT / dirname).rglob('*')):
                if '__pycache__' in p.parts:
                    continue
                if p.is_file():
                    add('v6/' + p.relative_to(ROOT).as_posix(), p)
                else:
                    need(p.is_dir() and not p.is_symlink(), 'regular archival subtree')
        for p in sorted(ROOT.iterdir()):
            if p.is_file() and p.suffix in ('.py', '.sh', '.json'):
                add('v6/' + p.name, p)
        construct_index = documents['CONSTRUCT_PREPARED_INDEX.json']
        audit_index = documents['AUDIT_PREPARED_INDEX.json']
        need(len(construct_index['batches']) == 20 and len(audit_index['batches']) == 20,
             'complete original batch axes')
        for phase, rows in (('construct', construct_index['batches']),
                            ('audit_a00', audit_index['batches'][:1])):
            for row in rows:
                number = row['batch_index']
                base = '%s/%02d/' % (phase, number)
                declaration_raw = read(row['declaration_path'], row['declaration'])
                declaration = unique(declaration_raw)
                add(base + 'PRIVATE_INPUT_MANIFEST.json', row['declaration_path'], body=declaration_raw)
                inventory = {x['name']: x for x in row['private_inventory']}
                need(set(inventory) == {x['name'] for x in declaration['files']}, 'private role axis')
                for item in declaration['files']:
                    need(pin(read(item['path'], item)) == {k: inventory[item['name']][k]
                         for k in ('bytes', 'sha256')}, 'declaration/inventory identity')
                    add(base + 'inputs/' + item['name'], item['path'], item)
                argv = row['plan_argv']
                source_path = argv[argv.index('--source') + 1]
                add(base + 'stage_entry.py', source_path)
        receipts = documents['CONSTRUCT_RECEIPT_INDEX.json']['batches']
        need([x['batch_index'] for x in receipts] == list(range(20)), 'construct receipt axis')
        for phase, rows in (('construct', receipts), ('audit', [documents['A00_RECEIPT_ITEM.json']])):
            for row in rows:
                for role, item in sorted(row['files'].items()):
                    add('formal_receipts/%s/%02d/%s' % (phase, row['batch_index'], role),
                        item['path'], item)
        manifest = dict(schema='fixed-c-completed-evidence-object-bundle-v1',
            scope='complete saved inputs, outputs, scientific sources and mixed-origin receipts',
            source=protocol['source'], protocol=pin(read(ROOT / 'ARCHIVE_PROTOCOL_FROZEN.json')),
            original_aggregate=pin(aggregate), files=records, logical_files=len(records),
            unique_objects=len(objects), logical_bytes=total, Actor=0, DP=0, LP=0,
            world_or_graph_decodes=0, candidate_decodes=0, provider_calls=0,
            scientific_events_repeated=0, private_signed_transfer_requests_included=False)
        manifest_raw = jb(manifest)
        need(len(manifest_raw) < 2 << 20, 'manifest reserve')
        z.writestr('BUNDLE_MANIFEST.json', manifest_raw)
    need(archive_path.stat().st_size <= ZIP_CAP, 'closed archive cap')
    digest = hashlib.sha256()
    count = 0
    with archive_path.open('rb') as f:
        while block := f.read(1 << 20):
            check_budget()
            count += len(block)
            need(count <= ZIP_CAP, 'bounded completed archive hashing')
            digest.update(block)
    archive_pin = dict(bytes=count, sha256=digest.hexdigest())
    with (OUT / 'BUNDLE_MANIFEST.json').open('xb') as f:
        f.write(manifest_raw); f.flush(); os.fsync(f.fileno())
    receipt = dict(complete=True, scope='opaque archive only', archive=archive_pin,
        archive_path=str(archive_path), manifest=pin(manifest_raw), logical_files=len(records),
        unique_objects=len(objects), logical_bytes=total, Actor=0, DP=0, LP=0,
        scientific_events_repeated=0, graph_decodes=0,
        CPU_seconds_before_receipt=time.process_time(), wall_seconds_before_receipt=time.monotonic()-START)
    with (OUT / 'END.json').open('xb') as f:
        f.write(jb(receipt)); f.flush(); os.fsync(f.fileno())
    print(jb(receipt).decode(), end='', flush=True)


if __name__ == '__main__':
    main()
