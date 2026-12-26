"""Validate both byte inventories and calculate their joint manifest."""
import csv
import json
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def summarize(rows):
    sha = hashlib.sha256()
    parts = {}
    for key, (n, digest) in sorted(rows.items()):
        line = f'{key} {n} {digest}\n'.encode('ascii')
        sha.update(line)
        parts.setdefault(key[:2], hashlib.sha256()).update(line)
    return dict(objects_read=len(rows), unique_bytes=sum(n for n, _ in rows.values()),
                digest=sha.hexdigest()), {k: v.hexdigest() for k, v in parts.items()}


def union(work):
    both = {}
    overlap = {}
    result = {}
    for repo in ('chain', 'hepta'):
        base = json.loads((ROOT/(repo+'_all.json')).read_bytes())
        rows = {}
        with (work/(repo+'_digest.csv')).open() as fp:
            for k, s, h in csv.reader(fp):
                if k in rows or len(bytes.fromhex(k)) != 20 or len(bytes.fromhex(h)) != 32 or int(s)<0:
                    raise ValueError('invalid object entry')
                rows[k] = int(s), h
                if k in both:
                    if rows[k] != both[k]:
                        raise ValueError('inconsistent object '+k)
                    overlap[k] = rows[k]
        totals, parts = summarize(rows)
        if parts != base['per_prefix'] or not all(base[k] == v for k,v in totals.items()):
            raise ValueError(repo)
        result[repo] = totals
        both.update(rows)
    result['overlap'] = summarize(overlap)[0]
    result['union'] = summarize(both)[0]
    return result


if __name__ == '__main__':
    print(json.dumps(union(Path(sys.argv[1])), indent=2, sort_keys=True))
