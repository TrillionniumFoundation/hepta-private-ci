# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Fresh fixed177 Actor replay and 708 exact PMFs of owner-materialized bytes.

Entry only.  It neither imports nor executes the old V92 evaluator entry.
Both compared endpoints are evaluated here.  Archived DP values are upper-bound
cross-checks only; archived quality booleans/statistics are never consumed.
"""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
              'NUMEXPR_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[_name] = '1'

import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
from collections import Counter, defaultdict
from fractions import Fraction as F

START = time.monotonic()
CPU_START = time.process_time()


def boot_need(ok, why):
    if not ok:
        raise RuntimeError(why)


def file_identity(st):
    # Reading can legitimately change atime. Content/version/permissions cannot.
    return tuple(getattr(st, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns',
                 'st_ctime_ns', 'st_mode', 'st_uid', 'st_gid', 'st_nlink'))


def process_identity(pid):
    raw = Path('/proc/' + str(pid) + '/stat').read_text()
    tail = raw[raw.rfind(')') + 2:].split()
    return {'pid': pid, 'start_ticks': int(tail[19]), 'process_group': int(tail[2])}


def bootstrap():
    boot_need(len(sys.argv) == 3, 'one original owner request and SHA')
    path = Path(sys.argv[1])
    st = path.lstat()
    boot_need(path.is_absolute() and stat.S_ISREG(st.st_mode) and st.st_nlink == 1
              and st.st_size <= 1048576, 'bounded regular owner context')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        boot_need(file_identity(os.fstat(stream.fileno())) == file_identity(st), 'same owner context descriptor')
        raw = stream.read(1048577)
    boot_need(file_identity(path.lstat()) == file_identity(st) and hashlib.sha256(raw).hexdigest() == sys.argv[2], 'owner context unchanged')
    context = json.loads(raw)
    cfg = context['configuration']
    root = Path(__file__).resolve().parent
    for name, identity in cfg['source_files'].items():
        p = root / name
        before = p.lstat()
        boot_need(Path(name).name == name and stat.S_ISREG(before.st_mode)
                  and before.st_nlink == 1 and before.st_size == identity['bytes'], 'fixed source regular file')
        with os.fdopen(os.open(p, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
            data = stream.read(identity['bytes'] + 1)
        boot_need(file_identity(p.lstat()) == file_identity(before) and len(data) == identity['bytes']
                  and hashlib.sha256(data).hexdigest() == identity['sha256'], 'fixed child source: ' + name)
    boot_need(Path(__file__).name in cfg['source_files'], 'entry source pinned')
    sys.path.insert(0, str(root))
    import quality_contract_v11 as q
    q.need(context['schema'] == q.SCHEMA and cfg['schema'] == q.SCHEMA, 'new quality schema')
    q.need(q.wire(cfg['limits']) == q.wire(q.CHILD_LIMITS), 'exact independent child limits')
    selected = q.endpoint(cfg['endpoint'])
    q.need(context['parent'] == q.PARENT and context['candidate'] == selected['candidate']
           and context['candidate_Q147'] == selected['candidate_Q147'], 'actual fixed complete model identities')
    q.need(os.getppid() == context['owner_process']['pid']
           and process_identity(os.getppid()) == context['owner_process'], 'same live owner process')
    q.need(resource.getrlimit(resource.RLIMIT_CPU) == (90, 91)
           and resource.getrlimit(resource.RLIMIT_AS) == (1073741824, 1073741824)
           and resource.getrlimit(resource.RLIMIT_FSIZE) == (4194304, 4194304)
           and resource.getrlimit(resource.RLIMIT_NOFILE) == (64, 64)
           and resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)
           and len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) == 15,
           'pre-exec limits actually inherited')
    output = Path(context['output_directory'])
    ost = output.lstat()
    q.need(output == path.parent / 'output' and stat.S_ISDIR(ost.st_mode)
           and stat.S_IMODE(ost.st_mode) == 0o700 and ost.st_uid == os.getuid()
           and not list(output.iterdir()), 'fresh owner-created empty output')
    q.need(resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime == 0
           and resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime == 0, 'no inherited scientific children')
    return context, cfg, q, output, selected


def main():
    # A bootstrap rejection is recorded by the parent's wait4/log receipt.  It
    # cannot create a success-shaped result before sources and limits are bound.
    context, cfg, q, output, selected_endpoint = bootstrap()
    def expire(*_args):
        raise TimeoutError('original child limit remains active through finalization')
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 120 - (time.monotonic() - START)))
    sys.set_int_max_str_digits(0)
    import frozen_precision_v91 as p
    from target012_binding_v1 import model, q_bytes, protected_bytes
    from f64_norm_v1 import admit_radius
    p.OUT = output
    counts = Counter()
    result = {'schema': q.SCHEMA, 'completed': False, 'qualified': False,
              'classification': 'UNRESOLVED', 'owner_context_sha256': sys.argv[2],
              'owner_context': context['transaction'], 'nonce': context['nonce'],
              'process_identity': process_identity(os.getpid()),
              'parent': q.PARENT, 'candidate': selected_endpoint['candidate'], 'candidate_Q147': selected_endpoint['candidate_Q147'],
              'endpoint': cfg['endpoint'], 'fresh_parent_PMFs': 0, 'fresh_candidate_PMFs': 0,
              'per_world_mean_decreases': 0,
              'historical_quality_summary_used': False, 'production_applied': False,
              'independent_confirmation': False, 'new_worlds': 0,
              'neural_gradient_steps': 0, 'solver_calls': 0, 'scope': 'original177-development-only'}

    def check(final=False):
        q.need(time.process_time() <= 90 and time.monotonic() - START < (120 if final else 110),
               'fixed scientific work and reserved finalization')
        q.need(counts['actual_Actor_predict_calls'] <= 153968 and counts['complete_PMF_calls'] <= 708,
               'frozen actual scientific call caps')

    def save(name, value, binary=False):
        q.need(len(p.OUTPUTS) < 192, 'finite artifact count')
        return p.save(name, value, binary)

    try:
        import numpy as np
        import scipy
        q.need(sys.version == cfg['runtime']['python'] and np.__version__ == cfg['runtime']['numpy']
               and scipy.__version__ == cfg['runtime']['scipy'], 'original scientific runtime versions')
        executable = Path(sys.executable).resolve()
        q.need(q.pin(executable.read_bytes()) == cfg['python_executable'], 'actual executable bytes')
        mr, dr, ar = map(Path, (cfg['materials_root'], cfg['dataset_root'], cfg['original_run_root']))
        manifest = p.load(mr / 'MATERIALS_MANIFEST.json', q.MATERIALS)
        for name, identity in manifest.items():
            if name.startswith(('source_closure/', 'evaluator/')) or name == 'fresh_interfaces_4304.py':
                p.read(mr / name, identity)
        wrapper = p.module(mr / 'fresh_interfaces_4304.py', 'v11_fixed_original_interfaces')
        interfaces = wrapper.load_interfaces(np, root=mr / 'source_closure')
        sys.path.insert(0, str(mr / 'evaluator'))
        import value_core as core
        import exact_graph as graph
        q.need(Path(core.__file__).resolve() == mr / 'evaluator/value_core.py'
               and Path(graph.__file__).resolve() == mr / 'evaluator/exact_graph.py', 'original evaluator modules')
        parent_raw = p.read(Path(context['parent_file']), q.PARENT)
        candidate_raw = p.read(Path(context['candidate_file']), selected_endpoint['candidate'])
        parent, candidate = model(parent_raw), model(candidate_raw)
        q.need(q.pin(q_bytes(parent)) == q.PARENT_Q and q.pin(q_bytes(candidate)) == selected_endpoint['candidate_Q147']
               and protected_bytes(parent) == protected_bytes(candidate), 'owner actual bytes and protected fields')
        gate = admit_radius(q_bytes(candidate), q_bytes(parent))
        q.need(gate['passed'] is True, 'original exact E6 center and radius')
        result['original_center_gate'] = gate
        data = p.load(dr / cfg['dataset']['file'], q.DATASET)
        q.need(data['worlds'] == len(data['cases']) == 177 and data['states'] == 76984
               and len(data['targets']) == 101 and data['confirmation_data_used'] is False, 'original dataset extent')
        masks = np.frombuffer(p.read(dr / data['global_arrays']['masks']['file'], data['global_arrays']['masks']),
                              dtype='u1').reshape(76984, 6)
        q.need(np.isin(masks, (0, 1)).all() and masks.any(axis=1).all(), 'fixed legal mask bits')
        masks = masks.astype(bool)
        parent_actions = np.frombuffer(p.read(dr / data['global_arrays']['actions']['file'], data['global_arrays']['actions']), dtype='u1')
        q.need(parent_actions.shape == (76984,) and (parent_actions < 6).all(), 'original parent action extent')
        bad = {}
        for law in q.LAWS:
            entry = cfg['bad_masks'][law]
            raw = gzip.decompress(p.read(dr / entry['file'], entry))
            q.need(len(raw) == 76984 * 6, 'complete BAD bytes')
            a = np.frombuffer(raw, dtype='u1').reshape(76984, 6)
            q.need(np.isin(a, (0, 1)).all(), 'BAD exact bits')
            bad[law] = a.astype(bool)
            q.need(not (bad[law] & ~masks).any()
                   and not bad[law][np.arange(76984), parent_actions].any(), 'original BAD/parent legality')
        actors = {'e6': interfaces.Actor(parent), 'candidate': interfaces.Actor(candidate)}
        actions = {name: bytearray() for name in q.ROLES}
        scores = {name: np.empty((76984, 6), dtype='<f8') for name in q.ROLES}
        world_order = []
        for case in data['cases']:
            check()
            world = p.load(dr / case['world']['file'], case['world'])
            start, n = case['start'], case['states']
            q.need(start == len(actions['e6']) == len(actions['candidate'])
                   and len(world['states']) == n, 'full state order')
            q.need(case['name'] not in world_order, 'unique original world')
            world_order.append(case['name'])
            for i, state in enumerate(world['states']):
                ix = start + i
                for name in q.ROLES:
                    counts['actual_Actor_predict_calls'] += 1
                    values = np.asarray(actors[name].predict(world['public'], state)['q'], dtype='<f8')
                    q.need(values.shape == (6,) and np.isfinite(values).all(), 'actual finite six-action output')
                    chosen = int(np.argmax(np.where(masks[ix], values, -np.inf)))
                    actions[name].append(chosen)
                    scores[name][ix] = values
                    if name == 'e6':
                        q.need(chosen == int(parent_actions[ix]), 'fresh original parent action replay')
        q.need(len(actions['candidate']) == 76984 and counts['actual_Actor_predict_calls'] == 153968,
               'complete actual Actor work')
        selected = np.frombuffer(bytes(actions['candidate']), dtype='u1')
        bad_counts = {law: int(mask[np.arange(76984), selected].sum()) for law, mask in bad.items()}
        root_margin = min(float(scores['candidate'][12195, 5] - scores['candidate'][12195, j])
                          for j in np.flatnonzero(masks[12195]) if j != 5)
        safe = not any(bad_counts.values()) and selected[12195] == 5 and root_margin >= float(F(q.EPSILON))
        result['actual_gate'] = {'BAD_counts': bad_counts, 'root_action': int(selected[12195]),
            'root_margin': root_margin, 'passed': bool(safe), 'all_parent_actions_match': True}
        for role in q.ROLES:
            save(role + '_ACTIONS.u8', bytes(actions[role]), True)
            save(role + '_SCORES.f64le', scores[role].tobytes(), True)
        barrier = p.load(ar / cfg['evaluation_complete']['file'], cfg['evaluation_complete'])
        q.need(barrier['all_batches_complete'] is True and barrier['worlds'] == 177, 'fixed DP bound archive')
        prior = {Path(x['file']).name.removesuffix('.json.gz'): x for x in barrier['records']}
        pools = {law: {role: defaultdict(F) for role in q.ROLES} for law in q.LAWS}
        totals = {law: {role: {'mean': F(), 'calls': F()} for role in q.ROLES} for law in q.LAWS}
        for case in data['cases']:
            check()
            world = p.load(dr / case['world']['file'], case['world'])
            bound = p.load(ar / prior[case['name']]['file'], prior[case['name']])
            start, n = case['start'], case['states']
            row = {'name': case['name'], 'states': n, 'start': start, 'laws': {}}
            for lawname in q.LAWS:
                rawlaw = world['raw_laws'][lawname]
                posterior = [F(x) for x in rawlaw['posterior']]
                law = graph.posterior_canonical(core.parse_law(rawlaw, world['states'], world['masks']), posterior)
                counts['original_law_parses'] += 1
                values = {}
                for role in q.ROLES:
                    aa = bytes(actions[role][start:start + n])
                    counts['complete_PMF_calls'] += 1
                    pmf = graph.complete_pmf(law, posterior, aa, set(), bucket_cap=10000)
                    q.need(1 <= pmf['calls'] <= 7 and pmf['calls'] == pmf['continuation'] + 1,
                           'complete original call semantics')
                    value = {'value': str(pmf['mean']), 'calls': str(pmf['calls']), 'cvar95': str(pmf['cvar95']),
                        'pmf': [{'payoff': str(v), 'mass': str(m)} for v, m in sorted(pmf['payoff'].items())]}
                    p.summary_pmf(value, core)
                    values[role] = value
                    totals[lawname][role]['mean'] += pmf['mean'] / 177
                    totals[lawname][role]['calls'] += pmf['calls'] / 177
                    for reward, mass in pmf['payoff'].items():
                        pools[lawname][role][reward] += mass / 177
                    result['fresh_' + ('parent' if role == 'e6' else 'candidate') + '_PMFs'] += 1
                if F(values['candidate']['value']) < F(values['e6']['value']):
                    result['per_world_mean_decreases'] += 1
                upper = 'C_own' if lawname == 'learned' else 'C_independent'
                q.need(F(values['candidate']['value']) <= F(bound['laws'][lawname][upper]['value']), 'original same-law DP upper bound')
                row['laws'][lawname] = values
            save('worlds/' + case['name'] + '.json.gz', row)
        q.need(counts['complete_PMF_calls'] == 708 and counts['original_law_parses'] == 354
               and result['fresh_parent_PMFs'] == result['fresh_candidate_PMFs'] == 354, 'both fresh complete endpoint distributions')
        statistics = {law: {role: {**{k: str(v) for k, v in totals[law][role].items()},
            'pooled_CVaR95_loss': str(q.tail95(pools[law][role]))} for role in q.ROLES} for law in q.LAWS}
        gates = q.compare_exact(statistics)
        result.update(completed=True, qualified=bool(safe and result['per_world_mean_decreases'] == 0 and all(x['passed'] for x in gates.values())),
                      statistics=statistics, quality_by_law=gates, world_order=world_order)
        result['classification'] = 'FRESH_DEVELOPMENT_QUALITY_PASSED' if result['qualified'] else 'FRESH_DEVELOPMENT_QUALITY_REJECTED'
    except BaseException as error:
        result.update(completed=False, qualified=False, error=type(error).__name__,
                      error_message=str(error), traceback=traceback.format_exc())
    try:
        for path, entry in p.READS.items():
            q.need(list(p.token(Path(path).lstat())) == entry['stat_token'], 'final input identity unchanged')
        check(final=True)
        result.update(all_observed_inputs_unchanged=True, counts=dict(counts),
                      whole_process_CPU_seconds=time.process_time(), wall_seconds=time.monotonic() - START,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save('INPUT_READS.json', p.READS)
        result['artifacts_before_result'] = p.OUTPUTS.copy()
        receipt = save('RESULT.json', result)
        check(final=True)
        final = {'schema': q.SCHEMA, 'owner_context_sha256': sys.argv[2], 'result': receipt,
                 'completed': result['completed'], 'qualified': result['qualified'],
                 'science_after_RESULT': False, 'whole_process_CPU_seconds': time.process_time(),
                 'wall_seconds': time.monotonic() - START}
        save('FINALIZATION.json', final)
        check(final=True)
    except BaseException as error:
        # Nonzero termination cannot admit quality even if an earlier RESULT was
        # written. The parent reaps this exact PID before it may run the inverse.
        print(json.dumps({'completed': False, 'finalization_error': type(error).__name__}), flush=True)
        return 2
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({'completed': result['completed'], 'qualified': result['qualified'],
                      'counts': dict(counts)}, sort_keys=True), flush=True)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
