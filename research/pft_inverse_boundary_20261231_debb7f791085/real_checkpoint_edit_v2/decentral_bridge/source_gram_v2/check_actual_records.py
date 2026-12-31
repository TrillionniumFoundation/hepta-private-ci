"""Compare unchanged V1 with source-Gram V2 on two pinned actual records."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent / 'references/typed'))
for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True

PINS = {
 'configured_parent': {
  'projected_raw.private.npz': [8396, 'f81988240561ce4b7b8a45c8efba8f67485eaa220fc035a0307ee069ced57f7f'],
  'context.private.json': [14275, '00e346f7b4aa8baaec1de4e3013b7219cd338d920009f733534558231436d72a'],
  'stat.private.json': [105493, '80d47756591484bb61c64a4a0e6a835bc2691be7f6d81329073f6d691cf093f1']},
 'latest_retained': {
  'projected_raw.private.npz': [8396, '318da5c6e7aacc96762a241042c1a00ec04f7c04551a8a97fdd7ba6b60344df7'],
  'context.private.json': [14275, '1b5dc89f198bee0a7511105db3944926812bc749afff2a02051de637bc64b7ba'],
  'stat.private.json': [105842, 'd3c6010e6d57f6e54a72b605533b67e082e75ba06fcd772cdb7eb48cb654634f']}}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(source_manifest):
    manifest_raw = source_manifest.read_bytes()
    manifest = json.loads(manifest_raw)
    for row in manifest['files']:
        p = ROOT / row['path']
        data = p.read_bytes()
        assert len(data) == row['bytes'] and sha(data) == row['sha256'], row['path']
    import numpy as np
    from canonical_wire import decode_context
    import limits_work
    from limits_work import ContractError
    from data_axis import verify_data_stat_source
    from source_gram import decode_verify_diagonal_stat, encode_verified_diagonal_stat
    from source_gram import aggregate_diagonal_sources, PROFILE
    report = {'schema': 'pft.actual-source-gram-v2-check.v1', 'profile': PROFILE,
              'source_manifest_sha256': sha(manifest_raw),
              'original_probe_result_sha256': 'c5ecd29c3142af4c8fb5c4ddad1007bcfe1356a446f51bcd6eb83c8e4705c439',
              'all_six_raw_files_match_historical_sha256': True, 'parents': {},
              'numpy_version': np.__version__, 'python_version': sys.version.split()[0],
              'limits': {n: getattr(limits_work, n) for n in ('MAX_DIM', 'MAX_BITS', 'MAX_ARITHMETIC',
                         'MAX_BYTES', 'MAX_VALIDATIONS', 'MAX_HASH_BYTES', 'MAX_PARTS', 'MAX_AXIS')},
              'new_model_loads': 0, 'new_model_forwards': 0, 'physical_distributed_workers': 0,
              'full_q224_problem_solved': False, 'deployment_accepted': False}
    original = limits_work.Work.rational
    peak = {'numerator_bits': 0, 'denominator_bits': 0, 'calls': 0}

    def observe(self, value):
        if type(value) is Fraction:
            peak['numerator_bits'] = max(peak['numerator_bits'], value.numerator.bit_length())
            peak['denominator_bits'] = max(peak['denominator_bits'], value.denominator.bit_length())
            peak['calls'] += 1
        return original(self, value)

    limits_work.Work.rational = observe
    try:
        for parent, pins in PINS.items():
            raw = {}
            for suffix, (size, digest) in pins.items():
                p = HERE.parent / 'actual_feature_probe_v2' / (parent + '.' + suffix)
                data = p.read_bytes()
                assert len(data) == size and sha(data) == digest, p.name
                raw[suffix] = data
            context_trace = {}
            context = decode_context(raw['context.private.json'], pins['context.private.json'][1], context_trace)
            npz_path = HERE.parent / 'actual_feature_probe_v2' / (parent + '.projected_raw.private.npz')
            with np.load(npz_path, allow_pickle=False) as values:
                assert set(values.files) == {'observation', 'target', 'global_weights'}
                aa, rr, ww = (values[n] for n in ('observation', 'target', 'global_weights'))
                assert aa.shape == (28, 32) and rr.shape == ww.shape == (28,)
                assert all(x.dtype == np.float64 and np.isfinite(x).all() for x in (aa, rr, ww))
                assert (ww >= 0).all()
                a = tuple(tuple(Fraction.from_float(float(v)) for v in row) for row in aa)
                r = tuple(Fraction.from_float(float(v)) for v in rr)
                w = tuple(Fraction.from_float(float(v)) for v in ww)
                payload = aa.nbytes + rr.nbytes + ww.nbytes
            peak.update(numerator_bits=0, denominator_bits=0, calls=0)
            started, cpu = time.monotonic(), time.process_time()
            decode_trace, encode_trace, aggregate_trace = {}, {}, {}
            stat = decode_verify_diagonal_stat(context, raw['stat.private.json'],
                pins['stat.private.json'][1], a, r, w, decode_trace)
            encoded = encode_verified_diagonal_stat(context, stat, a, r, w, encode_trace)
            assert encoded == raw['stat.private.json']
            agg = aggregate_diagonal_sources(context, (stat,), ((stat.tag, a, r, w),), aggregate_trace)
            assert context.regularizer == 0
            assert (agg.normal_matrix, agg.normal_vector, agg.constant) == (
                stat.normal_matrix, stat.normal_vector, stat.constant)
            assert aggregate_trace['counts']['common_prior_applications'] == 1
            new_measure = {'status': 'PASSED_SOURCE_VERIFICATION_WIRE_AND_AGGREGATION',
                'wall_seconds': time.monotonic() - started, 'cpu_seconds': time.process_time() - cpu,
                'rational_peak': dict(peak), 'decode_verify': decode_trace,
                'encode_reverify': encode_trace, 'aggregate_reverify': aggregate_trace,
                'canonical_stat_bytes_unchanged': True, 'same_global_weights': True}
            peak.update(numerator_bits=0, denominator_bits=0, calls=0)
            old_trace = {}
            omega = tuple(tuple(w[i] if i == j else Fraction(0) for j in range(28)) for i in range(28))
            try:
                verify_data_stat_source(context, stat, a, r, omega, old_trace)
            except ContractError as error:
                assert str(error) == 'canonical rational bit cap'
                old_measure = {'status': 'REJECTED_BY_UNCHANGED_V1', 'error': str(error),
                               'rational_peak': dict(peak), 'trace': old_trace}
            else:
                raise AssertionError('The expected original V1 failure changed')
            report['parents'][parent] = {'source_admission': pins, 'rows': 28, 'columns': 32,
                'old_v1': old_measure, 'new_source_v2': new_measure,
                'raw_f64_payload_bytes': payload, 'context_bytes': len(raw['context.private.json']),
                'stat_bytes': len(encoded), 'context_and_stat_to_raw_ratio':
                    (len(encoded) + len(raw['context.private.json'])) / payload,
                'projection_quality_asserted_by_this_check': False}
    finally:
        limits_work.Work.rational = original
    assert 'torch' not in sys.modules and limits_work.MAX_BITS == 4096
    report['passed'] = True
    report['torch_imported'] = False
    return report


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: check_actual_records.py SOURCE_MANIFEST.json NEW_RESULT.json')
    resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(60)
    wall, cpu = time.monotonic(), time.process_time()
    result = run(Path(sys.argv[1]))
    result['total_wall_seconds'] = time.monotonic() - wall
    result['total_cpu_seconds'] = time.process_time() - cpu
    result['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    with Path(sys.argv[2]).open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write('\n')
    print(json.dumps({'passed': True, 'parents': {k: {'v2': v['new_source_v2']['status'],
        'v2_peak': v['new_source_v2']['rational_peak'], 'v1_peak': v['old_v1']['rational_peak']}
        for k,v in result['parents'].items()}, 'wall_seconds': result['total_wall_seconds'],
        'cpu_seconds': result['total_cpu_seconds']}))
