"""Two disjoint named coordinates mapped to original PFT V1 wire. No owner actions."""
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

NATIVE = '8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b'
FIELDS = 'request code runtime graph metric residual layout measure base dataset boundary'.split()
KINDS = ['solve', 'linear', 'forward', 'workers']
SIZES = {'0.1B': 1024, '0.5B': 2048, '1B': 2560}
UNIT = 1 << 24


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def canon(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def read(path, pin):
    need(path.is_file() and not path.is_symlink(), path.name)
    data = path.read_bytes()
    need(digest(data) == pin, path.name)
    return data


def parent(d):
    # Exact F32 rows for these three checkpoints. Check bytes, never trust libm alone.
    z = [math.pi*(j+.5)/d for j in range(d)]
    return struct.pack('<%df' % (d+1),
        *[(math.cos(32*t)+math.cos(36*t))*(2*math.sqrt(2)/d) for t in z], .5)


def numbers(blob):
    return struct.unpack('<%df' % (len(blob)//4), blob)


def solve(base, s):
    need(type(s) is int and 0 <= s <= 4, 'four observations')
    x = numbers(base)
    need(x[-1] == .5, 'PRED intercept')
    target = [0.]*(len(x)-1)+[(1+s)/6]
    primal = [(a+t)/2 for a, t in zip(x, target)]
    out = struct.pack('<%df' % len(x), *primal)
    stored = numbers(out)
    # min ||z−x||²/2 s.t. 2z=x+t, Lagrange multiplier (x−t)/4.
    dual = [(a-t)/4 for a, t in zip(x, target)]
    violation = max(abs(2*z-a-t) for z, a, t in zip(stored, x, target))
    stationarity = max(abs(z-a+2*l) for z, a, l in zip(stored, x, dual))
    need(violation <= 2**-24 and stationarity <= 2**-25, 'rounded KKT')
    return out, dict(primal=violation, dual=stationarity, tolerance=[2**-24, 2**-25])


def probes(blob):
    # Dense synthetic Q24 hidden states for the edited output only.
    x = [round(v*UNIT) for v in numbers(blob)]
    out = []
    for j in range(9):
        hidden = [0 if j == 0 else (k*(7919+j)+j*65537)%(2*UNIT)-UNIT for k in range(len(x)-1)]
        raw = sum(a*b for a, b in zip(hidden, x[:-1]))+x[-1]*UNIT
        need(abs(raw) < 2**63, 'overflow')
        out.append((1 if raw >= 0 else -1)*(abs(raw)//UNIT))
    return out


def layouts(spec):
    d = SIZES[spec['size']]
    total = spec['elements']
    return [dict(index=i, tensor='heads.PRED.'+name, row=0, elements=n,
                 offset=4*(total-rem), encoding='F32LE')
            for i, (name, rem, n) in enumerate([('weight', 20*d+20, d), ('bias', 16*d+20, 1)])]


def write_job(root, spec, native, row, code):
    size, s = spec['size'], row['successes']
    d = SIZES[size]
    old = parent(d)
    need(digest(old) == spec['prior'] and spec['base'] == native['base'], 'immutable parent')
    child, residual = solve(old, s)
    need(digest(child) == row['patch'] and len(child) == row['bytes'], 'physical HIA edit')
    layout = layouts(spec)
    operation = f'local-pred-{size}-s{s}'
    docs = dict(code=code, runtime=dict(dtype='F32LE', quant='roundTiesToEven Q24', division='toward zero'),
        graph=dict(schema='offline-pred-only-v1', parent=spec, local_readout='PRED[0]',
                   objective='min ||z-x||^2/2 given 2z=x+t', t='all zero except intercept (1+s)/6'),
        metric=dict(coordinates=d+1, diagonal=1), residual=dict(coordinates=d+1, diagonal=1),
        layout=layout, measure=dict(count=4, sufficient='sum', order_independent=True),
        dataset=dict(schema='binary-prefix-4/v1', successes=s, labels_after_4=False),
        boundary=dict(parent_row=spec['prior'], held=spec['held'], observations=4, successes=s,
                      generation_from=1, generation_to=2, may_activate=False))
    binding = {k:digest(canon(v)) for k,v in docs.items()}
    binding['base'] = spec['base']
    docs['request'] = dict(binding=binding.copy(), operation=operation, generation=2,
                           owners=2, params=d+1, budget=1, scope='offline-proposal-only')
    binding['request'] = digest(canon(docs['request']))
    root.mkdir()
    for k, data in docs.items():
        (root/f'control-{k}.json').write_bytes(canon(data))
    parts = []
    for field, raw in zip(layout, [child[:-4], child[-4:]]):
        file = 'p%d.f32' % field['index']
        (root/file).write_bytes(raw)
        parts.append(dict(**field, file=file, bytes=len(raw), payload_sha256=digest(raw),
                          layout_sha256=digest(canon(field))))
    loaded = b''.join(read(root/p['file'], p['payload_sha256']) for p in parts)
    need(loaded == child, 'physical shard round trip')
    pack = lambda values: b''.join(bytes.fromhex(x) for x in values)
    wire = b'hepta.pft.parameter-shards.v1\0'+pack([binding[k] for k in ['base', 'graph', 'layout']])
    wire += struct.pack('>3Q', 2, 2, d+1)
    for p in parts:
        wire += struct.pack('>4Q', p['index'],p['elements'],p['bytes'],1)
        wire += pack([p['layout_sha256'],p['payload_sha256']])
    (root/'edit.bin').write_bytes(wire)
    records = [dict(algorithm='one identity-metric diagonal solve', request=binding['request'],
                    prior=digest(old), patch=digest(loaded), physical_child=row['weight_sha256']),
               residual, dict(kind='synthetic Q24 row probes', values=probes(loaded)),
               dict(scope='two local logical slices, no owner or user receipt', shards=parts)]
    ids = []
    for label, item in zip(KINDS, records):
        raw = canon(item)
        need(0 < len(raw) <= 2**20, 'evidence size')
        (root/(label+'.json')).write_bytes(raw)
        ids.append(digest(raw))
    h = b'hepta.pft.boundary-handoff.v1\0\0'
    h += pack([digest(operation.encode())]+[binding[k] for k in FIELDS]+[digest(wire)]+ids)
    h += struct.pack('>8Q', 2, 1, 2, d+1, 1, 1, 2, d+1)
    (root/'handoff.bin').write_bytes(h)
    case = dict(kind='edit', operation=operation, parts=parts, params=d+1, binding=binding,
                manifest=digest(wire), handoff=digest(h), records=ids)
    (root/'edit.json').write_bytes(canon(case))
    return dict(size=size, successes=s, manifest=digest(wire), handoff=digest(h),
                physical_child=row['weight_sha256'], patch=digest(loaded), **residual)
