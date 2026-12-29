"""Copy the two owned HIA contexts and their issued evidence, read-only."""
from pathlib import Path
import collections
import hashlib
import json
import os
import re
import sqlite3
import stat
import zipfile

ROOT = Path('/home/qian/hepta-hia-faa85-v4-c81-r1/worker-state-mac')
OUT = Path('/home/qian/ce99-r2-hia-evidence')
CONTEXTS = ('ctx-9551e049811740769ab700446dad99f2',
            'ctx-f15e15ed216e422ba2ed71ba378bf7ce')
NATIVE = ('fc650312ff3f883b12b6e39a080cf48ba33aee1a9f820996e2a696b96a772a84',
          '0c454951f1c7afda4eab72789425b807e49f0c8d939c24c89c3b110afc5f1381')
LIMIT = 64 * 1024 * 1024


def refs(value):
    if isinstance(value, dict):
        if (str(value.get('id', '')).startswith('a-')
                and re.fullmatch('[0-9a-f]{64}', str(value.get('sha256', '')))
                and str(value.get('uri', '')).startswith('hia://artifacts/')):
            yield {k: value[k] for k in ('id', 'sha256', 'uri')}
        for child in value.values():
            yield from refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from refs(child)


def stable_bytes(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_size <= LIMIT
        pieces = []
        while block := os.read(fd, 1048576):
            pieces.append(block)
            assert sum(map(len, pieces)) <= LIMIT
        after = os.fstat(fd)
    finally:
        os.close(fd)
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
    data = b''.join(pieces)
    assert len(data) == before.st_size
    assert hashlib.sha256(data).hexdigest() == expected
    return data


def main():
    # Do not instantiate AgentStore: its constructor changes runtime state.
    db = sqlite3.connect('file:' + str(ROOT / 'state.sqlite3') + '?mode=ro',
                         uri=True, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('BEGIN')
    contexts = [dict(row) for row in db.execute(
        'SELECT * FROM contexts WHERE id IN (?,?)', CONTEXTS)]
    assert {row['id'] for row in contexts} == set(CONTEXTS)
    pending = collections.deque()
    for row in contexts:
        pending.extend(refs(json.loads(row['artifact'])))
    for row in db.execute(
            'SELECT * FROM artifacts WHERE instr(metadata,?)>0 OR instr(metadata,?)>0', CONTEXTS):
        pending.append({key: row[key] for key in ('id', 'sha256', 'uri')})
    # Exact owned identities select responses. Never search unrelated requests
    # through shared profile references encountered later in the closure.
    needles = CONTEXTS + NATIVE
    query = 'SELECT * FROM requests WHERE ' + ' OR '.join(
        'instr(response,?)>0' for _ in needles)
    requests = [dict(row) for row in db.execute(query, needles)]
    for row in requests:
        if row['response']:
            pending.extend(refs(json.loads(row['response'])))
    artifacts, contents = {}, {}
    while pending:
        ref = pending.popleft()
        if ref['id'] in artifacts:
            assert all(artifacts[ref['id']][k] == ref[k] for k in ('id', 'sha256', 'uri'))
            continue
        assert len(artifacts) < 256
        row = db.execute('SELECT * FROM artifacts WHERE id=?', (ref['id'],)).fetchone()
        assert row is not None
        row = dict(row)
        assert all(row[key] == ref[key] for key in ('id', 'sha256', 'uri'))
        data = stable_bytes(ROOT / 'artifacts' / row['sha256'], row['sha256'])
        contents[row['sha256']] = data
        assert sum(map(len, contents.values())) <= LIMIT
        artifacts[row['id']] = row
        pending.extend(refs(json.loads(row['metadata'])))
        try:
            decoded = json.loads(data)
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
        else:
            pending.extend(refs(decoded))
    db.rollback()
    db.close()
    exporter = Path(__file__).read_bytes()
    manifest = dict(schema='hepta.r2.original-hia-evidence.export.v1',
        scope='Two owned immutable contexts and recursively issued artifact references',
        read_only_sqlite=True, runtime_state_modified=False,
        new_evaluation=False, adoption=False, contexts=contexts,
        requests=requests, artifacts=list(artifacts.values()),
        distinct_artifact_bytes=sum(map(len, contents.values())),
        exporter_sha256=hashlib.sha256(exporter).hexdigest())
    OUT.mkdir(mode=0o700, exist_ok=False)
    archive = OUT / 'hia-r2-original-evidence.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('MANIFEST.json', json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
        z.writestr('export_hia_evidence.py', exporter)
        for sha, data in sorted(contents.items()):
            z.writestr('artifacts/' + sha, data)
    receipt = dict(archive=str(archive), bytes=archive.stat().st_size,
        sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        artifact_count=len(artifacts), payload_count=len(contents),
        request_count=len(requests), distinct_artifact_bytes=manifest['distinct_artifact_bytes'])
    (OUT / 'EXPORT_RECEIPT.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
