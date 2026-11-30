"""Participant-partitioned segmentation and provenance for UCI 481."""
import hashlib
import io
import json
from pathlib import Path
import re
import time
import zipfile

import numpy as np

DIGEST = 'e82247b6478e5a1c5ad621c1f2cc1bb878547c51f01f4e6226abb2a4819ce4ee'
SPLITS = {key: [s for s in range(1, 37) if s % 6 in mods]
          for key, mods in [('fit', (0, 3, 5)), ('dev', (2,)), ('test', (1, 4))]}


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def prepare(archive, which, dest):
    started = time.perf_counter()
    if digest(archive) != DIGEST:
        raise ValueError('Source archive hash mismatch')
    members = []
    examples = []
    features = []
    skipped = {}
    n_raw = 0
    incomplete = []
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            m = re.fullmatch(r'[^/]+/(\d\d)/([^/]+\.txt)', name)
            if m is None or int(m[1]) not in SPLITS[which]:
                continue
            raw = z.read(name)
            body = raw
            trailing = raw.rstrip(b'\r\n').rsplit(b'\n', 1)[-1].strip()
            if len(trailing.split()) == 9:
                fields = np.fromstring(trailing.decode('ascii'), sep=' ')
                if fields.shape != (9,) or not np.isfinite(fields).all():
                    raise ValueError(('unrecognized trailing sample', name))
                incomplete.append({'member': name, 'time': float(fields[0]),
                                   'reason': 'last sensor row missing ground-truth class'})
                body = raw.rstrip(b'\r\n').rsplit(b'\n', 1)[0]
            rows = np.loadtxt(io.BytesIO(body), skiprows=1, dtype='float64')
            if rows.shape[1] != 10 or not np.all(np.isfinite(rows)):
                raise ValueError(name)
            labels = rows[:, -1].astype(int)
            assert np.array_equal(rows[:, -1], labels) and set(labels).issubset(range(8))
            stops = np.r_[0, np.flatnonzero(labels[1:] != labels[:-1]) + 1, len(labels)]
            count = 0
            n_raw += len(rows)
            for start, end in zip(stops[:-1], stops[1:]):
                label = int(labels[start])
                if not 1 <= label <= 6 or end-start < 12:
                    reason = 'class_' + str(label) if label in (0, 7) else 'short_class_' + str(label)
                    rec = skipped.setdefault(reason, {'runs': 0, 'rows': 0})
                    rec['runs'] += 1
                    rec['rows'] += int(end-start)
                    continue
                xs = rows[start:end, 1:9]
                feat = np.array([np.log(np.sqrt((a*a).mean(0)).clip(1e-12))
                                 for a in np.array_split(xs, 12)], dtype=np.float32)
                examples.append({'subject': int(m[1]), 'source': name, 'begin': int(start),
                                 'end_exclusive': int(end), 'class': label,
                                 'feature_sha256': hashlib.sha256(feat.tobytes()).hexdigest()})
                features.append(feat)
                count += 1
            members.append({'path': name, 'subject': int(m[1]), 'rows': len(rows), 'segments': count,
                            'sha256': hashlib.sha256(raw).hexdigest()})
    y = np.array([row['class']-1 for row in examples], dtype=np.int64)
    u = np.array([row['subject'] for row in examples], dtype=np.int64)
    assert set(u.tolist()) == set(SPLITS[which]) and set(y.tolist()) == set(range(6))
    assert len(members) == 2*len(SPLITS[which])
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(dest/(which+'.npz'), X=np.array(features), y=y, u=u)
    dump(dest/(which+'.json'), {'split': which, 'archive_sha256': DIGEST, 'participants': SPLITS[which],
                                'raw_sample_rows': n_raw+len(incomplete), 'complete_rows': n_raw,
                                'terminal_missing_label':incomplete, 'skipped': skipped, 'members': members,
                                'segments': examples, 'feature_file_sha256': digest(dest/(which+'.npz')),
                                'per_participant_class_counts': {str(s): np.bincount(y[u==s], minlength=6).tolist()
                                                                 for s in SPLITS[which]},
                                'prepare_seconds': time.perf_counter()-started})


if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('split',choices=('fit','dev'));p.add_argument('archive',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();prepare(a.archive,a.split,a.out)
