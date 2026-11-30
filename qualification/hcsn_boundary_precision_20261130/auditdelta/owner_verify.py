"""Read-only integrity verification of the original finite HCSN research agenda."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

TARGET_MS = 72_900_000

def checksum(path):
    result = hashlib.sha256()
    with path.open('rb') as reader:
        for block in iter(lambda: reader.read(1 << 20), b''):
            result.update(block)
    return result.hexdigest()

def indexed_rows(raw):
    rows = [json.loads(line) for line in raw.splitlines()]
    if [row['round'] for row in rows] != list(range(1, len(rows) + 1)):
        raise ValueError('original round sequence incomplete or duplicated')
    return rows

def verify_row(root, row):
    directory = root / 'rounds' / str(row['round']).zfill(4)
    if row['exit_code'] or len(row['evidence']) < 2:
        raise ValueError('invalid accepted row')
    report = directory / 'conclusion.md'
    if report.stat().st_size <= 80 or checksum(report) != row['summary_sha256']:
        raise ValueError('missing or changed report for round %s' % row['round'])
    work = (directory / 'work').resolve()
    total = 0
    for path, expected in row['evidence'].items():
        file = (work / path).resolve()
        if work not in file.parents or not file.is_file() or checksum(file) != expected:
            raise ValueError('missing or changed evidence in round %s at %s' % (row['round'], path))
        total += file.stat().st_size
    return dict(round=row['round'], n_evidence=len(row['evidence']), evidence_bytes=total,
                conclusion_sha256=row['summary_sha256'])

def verify(root, raw=None):
    if raw is None:
        raw = (root / 'session-index.jsonl').read_bytes()
    rows = indexed_rows(raw)
    accepted = [row for row in rows if row['accepted']]
    reports = [verify_row(root, row) for row in accepted]
    milliseconds = sum(round(1000 * row['elapsed_seconds']) for row in accepted)
    indexed = {row['round'] for row in rows}
    pending = sorted(int(d.name) for d in (root / 'rounds').iterdir()
                     if d.is_dir() and d.name.isdigit() and int(d.name) not in indexed)
    return dict(observed_utc=datetime.now(timezone.utc).isoformat(),
                index_sha256=hashlib.sha256(raw).hexdigest(),
                supervisor_sha256=checksum(root / 'supervise.py'),
                rows=len(rows), accepted_rounds=len(accepted),
                accepted_seconds=milliseconds / 1000, required_seconds=TARGET_MS // 1000,
                target_met=milliseconds >= TARGET_MS,
                indexed_evidence_files_verified=sum(r['n_evidence'] for r in reports),
                indexed_evidence_bytes_verified=sum(r['evidence_bytes'] for r in reports),
                reports=reports, round_dirs_without_index=pending)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.root), sort_keys=True))

if __name__ == '__main__':
    main()
