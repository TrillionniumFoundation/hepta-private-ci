"""Independent HIA evaluation of all changed three-step prefixes, without labels."""
from pathlib import Path
from hashlib import sha256
import tempfile
import sys
import json
import struct
import numpy as np
from tools.hcsn.spoken_digits_20261229.native import Reader
from tools.hcsn.spoken_drive_hia_20261229.drive import Reader as Margin
from tools.hcsn.cell_joint_hia_20261229.verify import Native, INIT

PINS = {
    "0.1B": {
        "parent": "0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635",
        "child": "4ecff14c8b540a615221569536657846fcef5508fc23c139e4f77ca83c861e8f",
        "model": "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca",
        "inputs": "1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a"
    },
    "0.5B": {
        "parent": "85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612",
        "child": "029a821e9e9ecdd12e7d6db49921ebd7bb4aa2fc73d38487ba48857199d47484",
        "model": "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4",
        "inputs": "85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8"
    },
    "1B": {
        "parent": "d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23",
        "child": "3707a380a3740bebed9c36c8143c360d20e69769eec386f9b52cb3d262305d0d",
        "model": "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878",
        "inputs": "0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2"
    }
}


def must(value, why):
    if not value:
        raise ValueError(why)


def read(path):
    must(path.resolve() == path and path.is_file(), 'source')
    return path.read_bytes()


def score(drives, old, kernel):
    state, signals = [], []
    for j, u in enumerate(drives):
        s, v = kernel.event(u, old[j])
        state.append(tuple(map(int, s)))
        signals.append(int(v))
    return (drives, tuple(state), tuple(signals))


def wire(row):
    u, state, y = row
    return b''.join(struct.pack('<q8Iq', a, *s, b) for a, s, b in zip(u, state, y, strict=True))


def choice(row):
    values = row[-1]
    return values.index(max(values)) if max(values) > 0 else 10


def compare(t, kind, a, b):
    d = t.setdefault(kind, dict(words=0, signals=0, states=0, projections=0, decisions=0))
    d['states'] += a[1] != b[1]
    d['projections'] += a[2] != b[2]
    d['decisions'] += choice(a) != choice(b)
    d['words'] += sum(u != v for x, y in zip(a[1], b[1], strict=True)
                      for u, v in zip(x, y, strict=True))
    d['signals'] += sum(u != v for u, v in zip(a[2], b[2], strict=True))


def audit(features, versions, tools):
    source = read(tools/'typed_renewal_20261229/hcsn_weights.rs')
    spec = read(tools/'cell_joint_hia_20261229/cell.hepta')
    report = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        distance, margin = Reader(tmp), Margin(tmp)
        kernel = Native(source, spec, tmp/'roll_joint.so')
        implementation = distance.info['implementation_sha256']
        must(implementation == 'd9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437', 'HIA')
        for tag, lock in PINS.items():
            sample = read(features/tag/'inputs.bin')
            must(sha256(sample).hexdigest() == lock['inputs'], 'observations')
            must(read(versions/tag/'stream.bin').hex() == lock['model'], 'stream')
            arrays = np.frombuffer(sample, '<u4').reshape(360, 4, 256)
            heads = []
            for generation, name in enumerate(['parent', 'child'], 1):
                bank = read(versions/tag/f'g{generation}/head.bin')
                must(sha256(bank).hexdigest() == lock[name], 'head')
                heads.append(np.frombuffer(bank, '<i8').reshape(40, 256))
            must(np.array_equal(heads[0][1:], heads[1][1:]), 'locality')

            def drive(v, bank):
                ds = distance.distances(6 * v.astype('<i8'), bank)
                return tuple(map(int, margin.drives(ds))) + (0,)

            def sequence(vec):
                rows = []
                last = [INIT] * 11
                for u in vec:
                    row = score(u, last, kernel)
                    rows.append(row)
                    last = row[1]
                return rows

            totals, transcript = {}, sha256()
            changed = 0
            passes = 0
            for seq in arrays:
                p, c = [[drive(v, h) for v in seq[:3]] for h in heads]
                if p == c:
                    continue
                passes += 1
                changed += sum(a != b for a, b in zip(p, c, strict=True))
                p.append(drive(seq[3], heads[0]))
                c.append(drive(seq[3], heads[1]))
                parent, child = sequence(p), sequence(c)
                blind = score(c[3], parent[2][1], kernel)
                reset = score(c[3], [INIT] * 11, kernel)
                for key, a, b in [('prefix', parent[2], child[2]),
                                  ('rollback', parent[3], child[3]),
                                  ('blind', blind, child[3]), ('reset', reset, child[3])]:
                    compare(totals, key, a, b)
                rows = parent + child + [blind, reset]
                wire_rows = b''.join(map(wire, rows))
                must(len(wire_rows) == 5280, 'wire')
                transcript.update(wire_rows)
            must(passes > 0 and totals['prefix']['states'] > 0, 'changed prefix')
            report[tag] = dict(evaluated=360, admitted=passes, changed_frames=changed,
                digest=transcript.hexdigest(), differences=totals,
                distance_calls=40 * 2 * (1080 + passes), margin_calls=2 * (1080 + passes),
                hia_cell_events=passes * 110)
    return dict(models=report, source=PINS, labels_read=False, use_future_to_select=False,
        hia=implementation, kernel=sha256(spec).hexdigest(), weights=sha256(source).hexdigest(),
        rule='all 3-frame prefixes with >=1 unequal Q24 drive, in original order')


if __name__ == '__main__':
    print(json.dumps(audit(*(Path(x).resolve() for x in sys.argv[1:])), indent=2, sort_keys=True))
