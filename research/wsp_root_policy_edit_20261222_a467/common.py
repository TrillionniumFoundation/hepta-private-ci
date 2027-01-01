"""Immutable development-only inputs and actual cached producer for root edits."""
from pathlib import Path
from fractions import Fraction
import gzip
import hashlib
import json
import os
import resource
import signal
import sys
import numpy as np

HERE = Path(__file__).resolve().parent


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + '\n').encode()


def save(path, value):
    path = Path(path)
    raw = value if isinstance(value, bytes) else encoded(value)
    if path.suffix == '.gz' and raw[:2] != b'\x1f\x8b':
        raw = gzip.compress(raw, mtime=0)
    assert path.resolve().is_relative_to(HERE), 'owned output root required'
    present = sum(p.stat().st_size for p in HERE.rglob('*') if p.is_file())
    if present + len(raw) > 32 * 1024**2:
        raise ValueError('pre-write 32 MiB incremental artifact cap')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes() == raw
    return pin(raw)


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def check(path, identity):
    raw = Path(path).read_bytes()
    assert pin(raw) == {k: identity[k] for k in ('bytes', 'sha256')}, str(path)
    return raw


def bounds(cpu, wall):
    for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
        assert os.environ.get(k) == '1', k
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    def expired(*unused):
        raise TimeoutError('declared wall budget exhausted')
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(wall)


def source_modules(protocol):
    dep = Path(protocol['prior_root']) / 'margin_repair'
    for path, identity in protocol['dependency_sources'].items():
        check(path, identity)
    sys.path.insert(0, str(dep))
    import margin_common as mc
    import value_core as core
    import exact_graph
    interface = mc.head_programs.load(dep / 'pinned_source/pinned', np)
    return mc, core, exact_graph, interface


def scores(out):
    p = 1 / (1 + np.exp(-np.clip(out[:, 3], -700, 700)))
    return np.column_stack((np.zeros(len(out)), out[:, :3], 1-2*p, 2*p-1))


def acts(out, legal):
    return np.argmax(np.where(legal, scores(out), -np.inf), axis=1).astype('u1')


def load_inputs(protocol):
    mc, core, graph, interface = source_modules(protocol)
    index = load(HERE / 'INPUT_MANIFEST.json')
    assert pin((HERE / 'INPUT_MANIFEST.json').read_bytes()) == protocol['input_manifest']
    reader = mc.Reader(protocol['archive_path'], index)
    model = reader.json(index['model'])
    net = {k: np.asarray(v, dtype=np.float64) for k, v in model['network'].items()}
    pieces, metadata, offset, reads = [], [], 0, []
    for case in index['cases']:
        reader.clear_world_cache()
        n = case['states']
        h = np.frombuffer(reader.decoded(case['hidden']), dtype='<f8').reshape(n, 48)
        arrays = {}
        for key, item in case['local'].items():
            raw = check(item['path'], item)
            reads.append(item['path'])
            arrays[key] = np.frombuffer(raw, dtype=item['dtype']).reshape(item['shape'])
        out = np.array([interface.cached_head(net, row) for row in h])
        assert np.array_equal(out.view('u8'), arrays['out'].view('u8')), case['name']
        action = acts(out, arrays['legal'])
        assert action.tobytes() == reader.raw(case['parent_actions']), case['name']
        assert np.isfinite(h).all() and np.isfinite(arrays['q']).all()
        assert np.all(arrays['occupancy'] >= 0) and arrays['occupancy'][0] == 1
        pieces.append((np.column_stack((h, np.ones(n))), arrays['q'], out,
                       arrays['legal'], arrays['occupancy'], action))
        metadata.append(dict(case, start=offset, end=offset+n))
        offset += n
    assert len(metadata) == 177 and offset == 76984
    combined = [np.concatenate([p[k] for p in pieces]) for k in range(6)]
    reader.assert_stable()
    reads += sorted(reader.read_files)
    reader.close()
    return dict(model=model, network=net, H=combined[0], q=combined[1], out=combined[2],
                legal=combined[3], occupancy=combined[4], actions=combined[5], cases=metadata,
                input_reads=reads, interface=interface, mc=mc, core=core, graph=graph)


def actual_forward(data, theta):
    net = {k: v.copy() for k, v in data['network'].items()}
    net['w2'][:3], net['b2'][:3] = theta[:, :48], theta[:, 48]
    out = np.array([data['interface'].cached_head(net, row[:48]) for row in data['H']])
    assert np.array_equal(out[:, 3].view('u8'), data['out'][:, 3].view('u8'))
    return out, acts(out, data['legal'])


def mean_bounds(exact_values, scale=10**18):
    lower = sum(v.numerator * scale // v.denominator for v in exact_values)
    n = len(exact_values)
    return dict(lower_exact=str(Fraction(lower, scale*n)),
                upper_exact=str(Fraction(lower+n, scale*n)),
                display=float(np.mean([float(v) for v in exact_values])))
