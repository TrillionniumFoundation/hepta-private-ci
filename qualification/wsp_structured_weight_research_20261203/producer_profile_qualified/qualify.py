"""One fixed two-old-world producer-profile qualification; no new seed/NN/DP."""
import time
ENTRY_WALL = time.monotonic()
import base64
from collections import Counter
import csv
import ctypes
import hashlib
import importlib
import importlib.metadata
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import traceback


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def parse(raw):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            need(k not in out, 'duplicate JSON member')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def relative(root, name):
    p = Path(name)
    need(bool(name) and not p.is_absolute() and not any(x in ('', '.', '..') for x in p.parts), 'ordinary relative input')
    return root/p


def read(root, pin):
    path = relative(root, pin['path'])
    need(path.is_file() and not path.is_symlink(), 'ordinary input file')
    raw = path.read_bytes()
    need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'complete input/source pin: '+pin['path'])
    return raw


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, 'complete retained output')
    return {'path':path.name, 'bytes':len(raw), 'sha256':sha(raw)}


def save_json(path, value):
    return save(path, (canonical(value)+'\n').encode())


def usage():
    u = resource.getrusage(resource.RUSAGE_SELF)
    return {'self_CPU_seconds':u.ru_utime+u.ru_stime, 'wall_seconds':time.monotonic()-ENTRY_WALL,
            'maxrss_KiB':u.ru_maxrss}


def guard():
    u = usage()
    need(u['self_CPU_seconds'] < 9.5 and u['wall_seconds'] < 19,
         'fixed child cooperative guard; final acceptance remains 10CPU/20wall')


def installed_identity(meta, require_unimported=True):
    """Hash the known installed files and wheel RECORD without importing NumPy."""
    need(platform.python_version() == meta['python'] == '3.14.4' and platform.machine() == meta['machine'] == 'x86_64',
         'explicit current producer Python/machine profile')
    need(Path(sys.prefix) == Path(meta['venv']) and sys.byteorder == meta['byteorder'] == 'little' and
         sys.flags.optimize == 0 and sys.float_info.mant_dig == 53, 'known unoptimized binary64 venv')
    need(sys.pycache_prefix is not None and not Path(sys.pycache_prefix).exists(),
         'fresh nonexistent bytecode-cache prefix; old pyc files are not loaded')
    for pin in meta['files']:
        raw = Path(pin['path']).read_bytes()
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'known installed metadata/compiled file changed')
    need(Path(sys.executable).resolve() == Path(meta['files'][0]['path']), 'same actual Python executable')
    dist = importlib.metadata.distribution('numpy')
    need(dist.version == '2.3.5', 'fixed installed NumPy distribution')
    record = next(pin for pin in meta['files'] if pin['path'].endswith('.dist-info/RECORD'))
    rows = list(csv.reader(io.StringIO(Path(record['path']).read_text())))
    verified, unhashed = [], []
    for row in rows:
        need(len(row) == 3, 'wheel RECORD triple')
        name, expected, size = row
        path = Path(dist.locate_file(name)).resolve()
        need(path.is_relative_to(Path(meta['venv'])), 'installed RECORD remains within known venv')
        if not expected:
            need(name.endswith('.pyc') or name.endswith('.dist-info/RECORD'), 'only RECORD and cached pyc may lack hashes')
            unhashed.append(name)
            continue
        algorithm, encoded = expected.split('=', 1)
        need(algorithm == 'sha256' and size.isdecimal(), 'complete SHA256 wheel RECORD')
        raw = path.read_bytes()
        digest = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip('=')
        need(len(raw) == int(size) and digest == encoded, 'installed distribution differs from its pinned RECORD: '+name)
        verified.append({'path':name, 'bytes':len(raw), 'sha256':sha(raw)})
    need(bool(verified), 'nonempty installed distribution')
    if require_unimported:
        need(not any(k == 'numpy' or k.startswith('numpy.') for k in sys.modules),
             'all installed hashed files admitted before first NumPy import')
    return {'files':verified, 'unhashed_cache_or_RECORD_paths':unhashed,
            'old_bytecode_caches_used':False, 'complete_RECORD_sha256':record['sha256']}


def numeric_profile(np, meta):
    need(np.__version__ == '2.3.5' and ctypes.CDLL(None).fegetround() == 0, 'actual NumPy and FE_TONEAREST')
    for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        need(os.environ.get(k) == '1', 'fixed thread count before import')
    tiny = np.array([float.fromhex('0x1p-1022')], dtype=np.float64)
    one = np.array([1.0], dtype=np.float64)
    need((tiny*0.5)[0].hex() == '0x0.8000000000000p-1022', 'gradual-underflow probe')
    need((one+2.0**-53)[0] == 1.0 and (one+3.0*2.0**-54)[0] == math.nextafter(1.0, math.inf), 'RNE halfway tie and above-half probes')
    names = ('numpy._core._multiarray_umath', 'numpy.random._generator', 'numpy.random._pcg64',
             'numpy.random._common', 'numpy.random._bounded_integers', 'numpy.random.bit_generator')
    known = {pin['path']:pin for pin in meta['files']}
    modules = {}
    for name in names:
        module = importlib.import_module(name)
        path = str(Path(module.__file__).resolve())
        need(path in known and path.endswith('.so'), 'actual compiled module is one of the original pinned six')
        raw = Path(path).read_bytes(); pin = known[path]
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'actual imported extension identity')
        modules[name] = {'path':path, 'bytes':len(raw), 'sha256':sha(raw)}
    affinity = sorted(os.sched_getaffinity(0))
    need(len(affinity) == 1, 'fixed one-core arithmetic profile')
    return {'python':platform.python_version(), 'python_binary':meta['files'][0],
            'numpy':np.__version__, 'machine':platform.machine(), 'byteorder':sys.byteorder,
            'extension_files':modules, 'cpu_affinity':affinity,
            'cpu_features':np._core._multiarray_umath.__cpu_features__,
            'arithmetic_dispatch':np.lib.introspect.opt_func_info(func_name='add|multiply|divide'),
            'RN_gradual_probes':3, 'probability_reference':'original checked_mm sum/einsum optimize=False; matmul observation audit only',
            'no_tanh_or_exp_is_called_by_this_producer':True}


def graph_comparison(actual, expected):
    counts = Counter(leaves=0, float_words=0, differences=0)
    first = []
    def visit(a, b, path):
        if type(a) is not type(b):
            counts['differences'] += 1
            if len(first) < 16: first.append({'path':path, 'reason':'type', 'actual_type':type(a).__name__, 'expected_type':type(b).__name__})
        elif type(a) is dict:
            if a.keys() != b.keys():
                counts['differences'] += 1
                if len(first) < 16: first.append({'path':path, 'reason':'key set', 'actual_keys':sorted(a), 'expected_keys':sorted(b)})
            for k in sorted(a.keys() & b.keys()): visit(a[k], b[k], path+'/'+str(k))
        elif type(a) is list:
            if len(a) != len(b):
                counts['differences'] += 1
                if len(first) < 16: first.append({'path':path, 'reason':'length', 'actual':len(a), 'expected':len(b)})
            for i, (x, y) in enumerate(zip(a, b)): visit(x, y, path+'/'+str(i))
        else:
            counts['leaves'] += 1
            if type(a) is float:
                counts['float_words'] += 1
                equal = math.isfinite(a) and math.isfinite(b) and struct.pack('<d', a) == struct.pack('<d', b)
                av, bv = a.hex(), b.hex()
            else:
                equal, av, bv = a == b, a, b
            if not equal:
                counts['differences'] += 1
                if len(first) < 16: first.append({'path':path, 'reason':'scalar or word', 'actual':av, 'expected':bv})
    visit(actual, expected, '')
    return {'counts':dict(counts), 'first_16_differences':first, 'word_and_type_identical':counts['differences'] == 0}


def word_comparison(actual, expected):
    need(len(actual) % 8 == len(expected) % 8 == 0, 'complete binary64 arrays')
    if len(actual) != len(expected):
        return {'identical':False, 'actual_words':len(actual)//8, 'expected_words':len(expected)//8,
                'different_word_count':None, 'reason':'different complete lengths'}
    wrong = 0; max_ulp = 0; max_abs = 0.0; first = []
    def ordered(word):
        return (~word & ((1 << 64)-1)) if word >> 63 else word | (1 << 63)
    for i, (a, b) in enumerate(zip(struct.iter_unpack('<Q', actual), struct.iter_unpack('<Q', expected))):
        aw, bw = a[0], b[0]
        if aw != bw:
            wrong += 1
            av, bv = struct.unpack('<d', struct.pack('<Q', aw))[0], struct.unpack('<d', struct.pack('<Q', bw))[0]
            need(math.isfinite(av) and math.isfinite(bv), 'finite array comparison')
            ulp = abs(ordered(aw)-ordered(bw)); max_ulp = max(max_ulp, ulp); max_abs = max(max_abs, abs(av-bv))
            if len(first) < 16: first.append({'index':i, 'actual_word':format(aw, '016x'), 'expected_word':format(bw, '016x'), 'ULP_distance':ulp})
    return {'identical':wrong == 0, 'actual_words':len(actual)//8, 'expected_words':len(expected)//8,
            'different_word_count':wrong, 'max_ULP_distance':max_ulp, 'max_absolute_difference':max_abs,
            'first_16_differences':first, 'actual_sha256':sha(actual), 'expected_sha256':sha(expected)}


def main():
    out = None; out_owned = False; producer = None; status = 'FAILED_RETAINED'; result = None
    try:
        need(len(sys.argv) == 4, 'qualify PROTOCOL SHA NEW_OUTPUT')
        pp = Path(sys.argv[1]).resolve(); root = pp.parent
        raw = pp.read_bytes(); need(sha(raw) == sys.argv[2], 'frozen authority bytes')
        p = parse(raw)
        need(p['status'] == 'FROZEN_AFTER_PARENT_REVIEW' and p['producer_qualification_authorized'] is True,
             'exact single qualification authorization')
        need(p['old_world_order'] == ['IID_003', 'OOD_006'] and p['new_seeds'] == p['new_NN'] == p['new_DP'] == 0,
             'fixed old-world-only scientific scope')
        out = Path(sys.argv[3]); need(out.parent.is_dir() and not out.exists(), 'new qualification output')
        out.mkdir(); out_owned = True
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('20-second child wall watchdog')))
        signal.setitimer(signal.ITIMER_REAL, max(0.001, 20-(time.monotonic()-ENTRY_WALL)))
        resource.setrlimit(resource.RLIMIT_CPU, (11, 12))
        need(read(root, p['sources']['qualify.py']) == Path(__file__).read_bytes(), 'executed qualifier exact source')
        for pin in p['sources'].values(): read(root, pin)
        inputs = parse(read(root, p['inputs_manifest']))
        input_root = relative(root, p['inputs_manifest']['path']).parent
        for pin in inputs['files']: read(input_root, pin)
        meta = parse(read(root, p['installed_metadata']))
        distribution = installed_identity(meta)
        save_json(out/'INSTALLED_DISTRIBUTION_BINDING.json', distribution)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        import numpy as np
        profile = numeric_profile(np, meta)
        save_json(out/'ACTUAL_NUMERIC_PROFILE.json', profile)
        producer_source = relative(root, p['sources']['producer.py']['path'])
        module_spec = importlib.util.spec_from_file_location('frozen_original_graph_prefix', producer_source)
        module = importlib.util.module_from_spec(module_spec); module_spec.loader.exec_module(module)
        base_raw = read(input_root, inputs['base_model'])
        need(sha(base_raw) == p['anchor_sha256'] == 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b', 'fixed complete anchor model')
        base = parse(base_raw)
        originals = {name:read(input_root, pin) for name, pin in inputs['executed_original_sources'].items()}
        producer = module.Producer(originals, base, np)
        rows = []
        for case in inputs['worlds']:
            guard()
            expected_full = parse(read(input_root, case['graph']))
            expected_x = read(input_root, case['X'])
            binding = parse(read(input_root, case['bindings']))
            need(binding['label'] == case['label'] and binding['states'] == case['states'] and
                 binding['arrays']['X.f64le']['sha256'] == sha(expected_x) and
                 binding['original_ledger_row']['graph_canonical_sha256'] == case['graph']['sha256'], 'original graph/array ledger binding')
            need(binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == sha(base_raw), 'same original table law')
            expected = {key:expected_full[key] for key in module.GRAPH_KEYS}
            need(set(expected_full) == set(module.GRAPH_KEYS+module.EXCLUDED_GRAPH_KEYS), 'explicit original unused DP fields only')
            graph, X, features = producer.build(expected_full['public'], guard)
            directory = out/case['label']; directory.mkdir()
            saved = {'graph':save_json(directory/'GRAPH_PREFIX.json', graph), 'X':save(directory/'X.f64le', X.tobytes())}
            arrays = {'POSTERIOR.f64le':np.asarray(graph['posterior'], dtype='<f8'),
                      'TERMINAL.f64le':np.asarray(graph['terminal'], dtype='<f8'),
                      'EDGE_PROBABILITY.f64le':np.asarray([x[0] for row in graph['edges'] for a in row for x in a], dtype='<f8'),
                      'EDGE_FEE.f64le':np.asarray([x[2] for row in graph['edges'] for a in row for x in a], dtype='<f8')}
            for name, array in arrays.items(): saved[name] = save(directory/name, array.tobytes())
            comp = graph_comparison(graph, expected)
            xcomp = word_comparison(X.tobytes(), expected_x)
            row = {'label':case['label'], 'expected_states':case['states'], 'actual_states':len(graph['states']),
                   'edges':sum(len(a) for row in graph['edges'] for a in row), 'complete_original_graph_comparison':comp,
                   'X85_word_comparison':xcomp, 'feature_counts':features,
                   'qualified':comp['word_and_type_identical'] and xcomp['identical'], 'artifacts':saved}
            save_json(directory/'RESULT.json', row)
            rows.append(row)
        need([r['label'] for r in rows] == p['old_world_order'], 'all predefined old cases retained')
        after = numeric_profile(np, meta)
        need(after == profile, 'actual arithmetic profile unchanged')
        need(installed_identity(meta, require_unimported=False) == distribution,
             'all installed wheel-record source and binary bytes unchanged')
        for pin in p['sources'].values(): read(root, pin)
        for pin in inputs['files']: read(input_root, pin)
        need(pp.read_bytes() == raw, 'frozen authority unchanged')
        report = producer.report()
        need(all(report['work'][k] == 0 for k in module.ZERO_WORK) and report['original_graph_work']['own_optimal_DPs'] == 0 and
             report['oracle_value_cache_sizes'] == [0, 0], 'no hidden neural/Bellman/optimizer work')
        qualified = all(r['qualified'] for r in rows)
        status = 'COMPLETE_ALL_TWO_OLD_GRAPHS_X85_WORDS_MATCH' if qualified else 'COMPLETE_DIFFERENCES_QUALIFICATION_FALSE'
        result = {'schema':'hepta.original-graph-prefix-profile-qualification.v1', 'status':status,
                  'complete':True, 'qualified':qualified, 'protocol_sha256':sha(raw), 'source_pins':p['sources'],
                  'inputs_manifest':p['inputs_manifest'], 'actual_profile':profile,
                  'profile_probe_rounds':2, 'total_profile_probe_groups':6,
                  'worlds':rows, 'producer':report, 'no_new_seed_NN_DP_optimizer':True,
                  'all_law_backend_equivalence_proved_by_two_cases':False,
                  'scientific_cost_before_final_receipts':usage()}
        rp = save_json(out/'RESULT.json', result)
        final = usage()
        need(final['self_CPU_seconds'] <= 10 and final['wall_seconds'] <= 20, 'unchanged full child acceptance budget')
        save_json(out/'CHILD_COMPLETE_COST.json', {'complete':True, 'status':status, 'qualified':qualified,
                  'result':rp, 'producer_work':report['work'], 'through_complete_result_persistence':final,
                  'excluded_tail':'only this small final receipt/readback/stdout/exit'})
        print(canonical({'status':status, 'qualified':qualified, 'result':rp, 'cost':final}))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 0
    except BaseException:
        record = {'status':'FAILED_RETAINED', 'complete':False, 'qualified':False,
                  'failure':traceback.format_exc(), 'cost':usage(),
                  'producer':producer.report() if producer is not None else None}
        if out_owned:
            try: save_json(out/'FAILURE.json', record)
            except BaseException: record['failure_receipt_failure'] = traceback.format_exc()
        print(canonical(record))
        signal.setitimer(signal.ITIMER_REAL, 0)
        return 1


if __name__ == '__main__':
    sys.exit(main())
