"""Derive results from the archived, per-publication clocks and wire counts."""
from pathlib import Path
import base64
import csv
import hashlib
import io
import json
from statistics import median
import zlib

D = Path(__file__).resolve().parent
PHASES = dict(stream=range(11), cold=[0], join=range(1, 6), retract=range(6, 11), founder=[11])
SEEDS = (13, 17, 23)
POLICIES = ('full', 'query', 'guarded8', 'guarded16', 'private16', 'raw64', 'progress16', 'delta16')
MODES = ('r13', 'anchor')


def archive(name):
    src = (D/name).with_suffix('.csv')
    target = (D/name).with_suffix('.csv.z.b64')
    if src.exists():
        raw = src.read_bytes()
        target.write_bytes(base64.encodebytes(zlib.compress(raw, 9)))
    return zlib.decompress(base64.decodebytes(target.read_bytes()))


def aggregate(rows):
    total = lambda field: sum(r[field] for r in rows)
    hop = sum(1+int(bool(row['ambiguous']))+int(bool(row.get('residual_count', 0))) for row in rows)
    nbytes = total('input')+total('down')+total('up')
    seconds = (total('fit_ns')+total('link_ns'))/1e9
    return dict(ingress=total('input'), down=total('down'), up=total('up'),
                ambiguous=total('ambiguous'), escalations=sum(r['ambiguous']>0 for r in rows),
                masks=total('queried'), rounded_changed=total('rounded_changed'),
                after_extra=sum(r.get('residual_count', 0) for r in rows),
                rtts=hop, bytes=nbytes, fit_s=total('fit_ns')/1e9,
                service_s=total('link_ns')/1e9, total_s=seconds,
                edge_s=seconds+8*nbytes/1e9+.001*hop,
                slow_s=seconds+8*nbytes/1e7+.020*hop)


def tabulate(name):
    payload = archive(name)
    groups, shared = {}, {}
    policies = POLICIES[:5] if name == 'first' else POLICIES
    for raw in csv.DictReader(io.StringIO(payload.decode())):
        record = {k: v if k in ('mode', 'policy') else int(v) for k,v in raw.items()}
        s, i, j = (record[k] for k in ('seed', 'fold', 'step'))
        m, p = record['mode'], record['policy']
        assert 0 <= i < 20 and 0 <= j < 12 and s in SEEDS and p in policies and m in MODES
        items = groups.setdefault((s,m,p), {})
        assert (i,j) not in items
        items[i,j] = record
        assert shared.setdefault((s,i,j,m), record['fit_ns']) == record['fit_ns']
        assert shared.setdefault((s,i,j), record['input']) == record['input']
        assert record['fit_ns'] > 0 and record['link_ns'] > 0
        assert 0 <= record['rounded_changed'] <= record['ambiguous']
        assert 0 <= record['queried'] <= record['ambiguous']
        if p not in ('query','guarded8','guarded16'):
            assert not record['queried']
    assert len(groups)==len(policies)*6 and all(len(v)==240 for v in groups.values())
    result = dict(csv_sha256=hashlib.sha256(payload).hexdigest(), samples=240*len(groups))
    for m in MODES:
        result[m] = {}
        for p in policies:
            result[m][p] = {}
            for phase,steps in PHASES.items():
                arms = [aggregate([r for (_, j), r in groups[s,m,p].items() if j in steps]) for s in SEEDS]
                if phase == 'stream':
                    result[m][p]['trials'] = arms
                values = {k: median(row[k] for row in arms) for k in arms[0]}
                if phase != 'stream':
                    values = {k: values[k] for k in ('total_s','bytes','masks')}
                result[m][p][phase] = values
    return result


def main():
    result = {k: tabulate(k) for k in ('first','cost')}
    out = json.dumps(result, indent=1, sort_keys=True)+'\n'
    if (D/'cost.csv').exists():
        (D/'result.json').write_text(out)
    else:
        assert (D/'result.json').read_text() == out
    for m in MODES:
        for p in POLICIES:
            a = result['cost'][m][p]
            z = a['stream']
            print(m, p, z['bytes'], z['masks'], z['ambiguous'], z['escalations'], z['after_extra'],
                  z['rounded_changed'], *[round(z[k],3) for k in ('total_s','edge_s','slow_s')],
                  round(a['retract']['total_s']*10, 2), round(a['founder']['total_s']*50, 2))


if __name__ == '__main__':
    main()
