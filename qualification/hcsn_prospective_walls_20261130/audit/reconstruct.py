"""Verify a pinned predecessor, apply this delta, and reconstruct four ledgers."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verified(raw, expected):
    if sha(raw) != expected:
        raise ValueError(f'checksum mismatch: got {sha(raw)}, expected {expected}')
    return raw


def restore(previous, delta, output):
    report = json.loads((delta / 'snapshot.json').read_text())
    output.mkdir(parents=True, exist_ok=True)
    history_rows = None
    for name, target in [('history', report['history']['row_sha256']),
                         ('metadata', report['metadata_row_sha256']),
                         ('tips', report['tip']['row_sha256'])]:
        with gzip.open(previous / (name + '.tsv.gz'), 'rb') as f:
            raw = verified(f.read(), report['prior_ledger_sha256'][name])
        rows = {line[:40]: line for line in raw.splitlines(keepends=True)}
        for key in (delta / (name + '-removed.txt')).read_bytes().splitlines():
            del rows[key]
        if name == 'tips':
            additions = (history_rows[key] for key in (delta / 'tips-added.txt').read_bytes().splitlines())
        else:
            additions = (delta / (name + '-added.tsv')).read_bytes().splitlines(keepends=True)
        for line in additions:
            if line[:40] in rows:
                raise ValueError('added object already exists')
            rows[line[:40]] = line
        payload = verified(b''.join(rows[key] for key in sorted(rows)), target)
        (output / (name + '.tsv.gz')).write_bytes(gzip.compress(payload, compresslevel=1, mtime=0))
        if name == 'history':
            history_rows = rows
    prev = verified((previous / 'ls-remote.tsv').read_bytes(), '2db07426e5973a43a4ef6b04b849a0080ad183bded3d1d5f5af10fa26e1ead9f')
    refs = {key: oid for oid, key in (ln.split('\t') for ln in prev.decode().splitlines())}
    for key, (old, new) in json.loads((delta / 'changes.json').read_text()).items():
        if refs.get(key, '') != old:
            raise ValueError('unexpected old reference at ' + key)
        if new:
            refs[key] = new
        else:
            del refs[key]
    current = ''.join(oid + '\t' + key + '\n' for key, oid in sorted(refs.items())).encode()
    (output / 'ls-remote.tsv').write_bytes(verified(current, report['advertisement_sha256']))
    print('Verified final row hashes of history, metadata, tips and advertisement.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('previous', 'delta', 'output'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    restore(args.previous, args.delta, args.output)
