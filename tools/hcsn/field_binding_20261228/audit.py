"""Independently recompute constraints and compare the prior physical forward files."""
import argparse
from copy import deepcopy
import json
import math
from pathlib import Path
import struct
import tempfile
import run
import trial
from source import read, canon, digest, require, capture
import numpy as np

LOCAL = {
    '0.1B': '0db06666eca2e21cf624e2f98359f01e1d9e29819a875773aaef7d5cac56bff6',
    '0.5B': 'b23d2a72692e7f9b780f980a0d1b99d06534b9de889a52f2bbb82a52bfe52a7d',
    '1B': '1a4af6ac79e97a3642d9e36c510e0e34047d699573d42e094e8618f00a0bd2cf'}


def check_manifest(out, mode):
    record = json.loads((out/(mode+'.json')).read_bytes())
    raw = read(out/(mode+'.bin'), record['manifest'])
    require(raw.startswith(b'hepta.pft.parameter-shards.v1\0'), 'wire header')
    offset = raw.index(b'\0') + 1
    hashes = struct.unpack_from('>32s32s32s', raw, offset)
    require([x.hex() for x in hashes] == [record['binding'][key] for key in ['base', 'graph', 'layout']],
            'control binding')
    generation, owners, total = struct.unpack_from('>3Q', raw, offset+96)
    require(generation == 1 and 2 <= owners == len(record['parts']) <= 16 and total == record['params'],
            'job counts')
    entries = list(struct.iter_unpack('>4Q32s32s', raw[offset+120:]))
    seen = 0
    for index, (entry, item) in enumerate(zip(entries, record['parts'], strict=True)):
        slot, length, size, dtype, layout, numbers = entry
        require(slot == index == item['index'] and size == item['bytes'] and 0 < size <= 2**26,
                'file size or slot')
        require(dtype in [1, 2] and size == length*4*dtype and length == item['elements'], 'elements')
        require(layout.hex() == item['layout_sha256'] and numbers.hex() == item['payload_sha256'], 'payload')
        require(len(read(out/item['file'], numbers.hex())) == size, 'bytes')
        seen += length
    require(seen == total, 'total')
    return record


def check_handoff(out, record):
    raw = read(out/'handoff.bin', record['handoff'])
    require(raw.startswith(b'hepta.pft.boundary-handoff.v1\0') and len(raw) == 639, 'handoff')
    offset = raw.index(b'\0') + 1
    require(raw[offset] == 0, 'terminal')
    counts = struct.unpack('>8Q', raw[-64:])
    require(counts == (1, 1, 2, record['params'], 1, 1, 2, record['params']), 'counts')
    keys = ['request', 'code', 'runtime', 'graph', 'metric', 'residual', 'layout', 'measure', 'base',
            'dataset', 'boundary']
    ids = [digest(record['operation'].encode())] + [record['binding'][k] for k in keys]
    ids.extend([record['manifest'], *record['records']])
    require([x[0].hex() for x in struct.iter_unpack('32s', raw[offset+1:-64])] == ids, 'digests')
    for k in keys:
        if k != 'base':
            read(out/f'control-{k}.json', record['binding'][k])
    return {k:json.loads(read(out/(k+'.json'), pin)) for k,pin in
            zip(['solve', 'linear', 'forward', 'workers'], record['records'], strict=True)}


def independent_data(coeff):
    # Fixed order corresponding to the seven signed F32 drive levels.
    table = {-6: -.4, -3: -.2, 0: 0., .5: .1, 1: .2, 1.5: .3, 2: .4}
    rhs = np.zeros((805, 4), '<f8')
    rhs[40:773] = [[np.float32(table[k]) for k in row] for row in coeff]
    return rhs


def scientific(records, request, basis, rhs, rows, actual_scores, decoded):
    d = basis.shape[0]
    trace, linear, worker, proof = (records[key] for key in ['solve', 'linear', 'workers', 'forward'])
    require(len(worker) == 2, 'two partitions')
    for k, item in enumerate(worker):
        require(item['slot'] == k and item['rows'] == [2*k, 2*k+1] and item['request'] == request,
                'partition assignment')
        require(item['coordinates'] == 2*d and item['output'] == digest(rows[2*k:2*k+2]),
                'partition payload')
        require(item['rhs'] == digest(rhs[40:773, 2*k:2*k+2].tobytes()), 'operator batch')
    require(trace['solution'] == digest(rows) and trace['partition_sha256'] == digest(canon(worker)),
            'solution')
    require(trace['request'] == request and trace['steps'] == trace['linear'] == 1, 'worker count')
    dual = np.frombuffer(bytes.fromhex(linear['records']['dual_lambda_f64le']), '<f8').reshape(805, 4)
    # The multiplication order differs from projection.linear_check.
    scale = math.sqrt(.75*d)
    primal = (rows.astype(float) @ basis[:, :805]).T * scale - rhs
    adjoint = scale * (dual.T @ basis[:, :805].T)
    stationarity = rows.astype(float) - adjoint
    gap = abs(.5 * (np.sum(rows.astype(float)**2) + np.sum(adjoint**2)) - np.sum(dual*rhs))
    require(np.max(abs(primal)) <= 2e-7 and np.max(abs(stationarity)) <= 1e-8 and gap <= 1e-7,
            'independent constrained solve')
    for key, actual in [('primal', primal), ('stationarity', stationarity.T)]:
        raw = bytes.fromhex(linear['records'][key+'_residual_f64le'])
        require(np.max(abs(np.frombuffer(raw, '<f8')-actual.ravel())) < 1e-13, 'residual record')
        require(abs(linear['errors'][key]-np.max(abs(actual))) < 1e-13, 'residual norm')
    require(abs(linear['errors']['gap']-gap) < 1e-13 and linear['rhs'] == digest(rhs), 'gap')
    require(trace['residual'] == linear['errors'], 'solver trace')
    result = np.frombuffer(bytes.fromhex(proof['edited_scores']), '<f4').reshape(765, 4)
    error = float(np.max(abs(result-actual_scores)))
    require(error <= 2e-6 and proof['decoded'] == digest(decoded[:733]) and not decoded[733:].any(),
            'independent nonlinear forward')
    return error


def challenge(records, *args):
    accepted = scientific(records, *args)
    rejected = []
    for key in ('swapped', 'missing', 'dual', 'forward', 'equation', 'steps', 'targets'):
        other = deepcopy(records)
        if key == 'swapped':
            other['workers'].reverse()
        elif key == 'missing':
            other['workers'].pop()
        elif key == 'dual':
            other['linear']['records']['dual_lambda_f64le'] = '00'*(805*4*8)
        elif key == 'forward':
            other['forward']['edited_scores'] = other['forward']['parent_scores']
        elif key == 'equation':
            other['linear']['records']['primal_residual_f64le'] = '00'*(805*4*8)
        elif key == 'steps':
            other['solve']['steps'] = 0
        elif key == 'targets':
            other['workers'][0]['rhs'] = other['workers'][1]['rhs']
        try:
            scientific(other, *args)
        except ValueError as e:
            rejected.append([key, str(e)])
        else:
            raise AssertionError('invalid retained evidence accepted: '+key)
    return accepted, rejected


def audit(inputs, archive, lexicon, physical, baseline):
    data = capture(archive, lexicon)
    require(read(inputs, trial.PIN) == canon(data), 'new source capture')
    controls = list(map(json.loads, baseline.read_text().splitlines()))
    sources = {row['size']:row for row in controls[1:]}
    values = np.frombuffer(bytes.fromhex(data['data']['values']), '<f4').reshape(733, 4)
    rhs = independent_data(values)
    with tempfile.TemporaryDirectory() as td:
        for summary in trial.execute(Path(td), inputs, archive, controls[0]):
            size = summary['size']
            require(summary['manifests'] == sources[size]['manifests'], 'manifest drift')
            out = Path(td)/size
            manifests = {k:check_manifest(out, k) for k in ['stem', 'event', 'edit']}
            case = manifests['edit']
            records = check_handoff(out, case)
            z = np.fromfile(archive/size/'first-delta.f32le', '<f4').reshape(4, -1)
            d = z.shape[1]
            basis = np.fromfile(archive/size/'basis-clock.f64le', '<f8', count=d*d).reshape(d, d)
            read(physical/(size+'.npz'), LOCAL[size])
            with np.load(physical/(size+'.npz'), allow_pickle=False) as old:
                require(np.array_equal(old['decoded'][:733], values), 'source truth')
                err, tests = challenge(records, case['binding']['request'], basis, rhs, z,
                                       old['scores'], old['decoded'])
            yield dict(size=size, physical=LOCAL[size], scores=765*4, peak_abs=err,
                       manifests=3, handoff_bytes=639, scientific_rejections=tests,
                       local_solve_only=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for key in ('inputs', 'archive', 'lexicon', 'physical', 'baseline'):
        parser.add_argument(key, type=Path)
    for row in audit(**vars(parser.parse_args())):
        run.display(row)

