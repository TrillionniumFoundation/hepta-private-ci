"""Frozen exposed-panel representation diagnostic; no Core/state generation."""
from pathlib import Path
from fractions import Fraction
import argparse
import gzip
import hashlib
import importlib
import json
import math
import os
import resource
import signal
import struct
import sys
import time

HERE = Path(__file__).resolve().parent
GAMMA = Fraction(99, 2**53-99)
TINY = Fraction(196, 2**1074)
REPS = ('hcsn', 'ewma')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    def bad(value):
        raise ValueError('Nonfinite JSON constant: '+value)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique, parse_constant=bad)


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def ratio(value):
    return dict(numerator=str(value.numerator), denominator=str(value.denominator))


def outward(value):
    result = float(value)
    if Fraction.from_float(result) < value:
        result = math.nextafter(result, math.inf)
    return result


def verify_freeze():
    freeze = read(HERE/'SOURCE_FREEZE.json')
    for item in freeze['bound_files']:
        path = Path(item['path']);raw = path.read_bytes()
        if len(raw) != item['bytes'] or sha(raw) != item['sha256']:
            raise ValueError('Frozen bytes changed: '+str(path))
    review = read(HERE/'INDEPENDENT_SOURCE_REVIEW.json')
    if (review.get('schema') != 'hepta.high-hazard-diagnostic-source-review.v1'
            or review.get('review_pass') is not True
            or review.get('source_freeze_sha256') != sha((HERE/'SOURCE_FREEZE.json').read_bytes())):
        raise ValueError('Independent source review missing or changed')
    return read(HERE/'PROTOCOL.json'), freeze


def run(v4_terminal, v4_sha):
    wall_start = time.monotonic();cpu_start = time.process_time()
    if sys.flags.optimize:
        raise ValueError('Assertions must remain enabled')
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[name] = '1'
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (536870912,536870912))
    resource.setrlimit(resource.RLIMIT_CPU, (25,25))
    def stop(signum, frame):
        raise TimeoutError('Diagnostic absolute time limit')
    for signum in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, stop)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 30-(time.monotonic()-wall_start)))
    protocol, freeze = verify_freeze()
    if str(Path(v4_terminal).resolve()) != protocol['required_v4_terminal_path']:
        raise ValueError('The scheduled v4 terminal path is required')
    terminal_raw = Path(v4_terminal).read_bytes()
    if sha(terminal_raw) != v4_sha:
        raise ValueError('Previous terminal SHA differs')
    terminal = read(v4_terminal)
    observation = terminal.get('terminal_observation', terminal.get('actual_result'))
    if (terminal.get('execution_id') != protocol['required_v4_execution_id']
            or not isinstance(terminal.get('schema'), str) or 'v4' not in terminal['schema']
            or not isinstance(observation, dict)
            or type(observation.get('exit_code')) is not int
            or observation.get('session_id') is not None):
        raise ValueError('Real terminal v4 external observation required before diagnostic')
    previous_execution_raw = Path(protocol['required_v4_execution_path']).read_bytes()
    previous_execution = read(protocol['required_v4_execution_path'])
    previous_owner = json.loads(observation['output'])
    previous_stage = previous_execution.get('stages',{}).get('numeric',{})
    if (previous_execution.get('schema') != 'hepta.saved-audit-physical-execution.v4'
            or previous_execution.get('execution_id') != protocol['required_v4_execution_id']
            or previous_execution.get('freeze_sha256') != protocol['required_v4_freeze_sha256']
            or previous_execution.get('status') not in ('completed','failed')
            or previous_owner.get('actual_execution_sha256') != sha(previous_execution_raw)
            or previous_owner.get('returncode') != observation['exit_code']
            or previous_stage.get('leaf_reaped') is not True
            or type(previous_stage.get('returncode')) is not int):
        raise ValueError('v4 owner/physical terminal or leaf-reaping evidence differs')
    save(HERE/'RUN_INTENT.json', dict(
        schema='hepta.high-hazard-diagnostic-intent.v1',
        source_freeze_sha256=sha((HERE/'SOURCE_FREEZE.json').read_bytes()),
        source_review_sha256=sha((HERE/'INDEPENDENT_SOURCE_REVIEW.json').read_bytes()),
        protocol_sha256=sha((HERE/'PROTOCOL.json').read_bytes()),
        v4_terminal_path=str(Path(v4_terminal).resolve()), v4_terminal_sha256=v4_sha,
        v4_external_exit_code=observation['exit_code'],
        v4_actual_execution_sha256=sha(previous_execution_raw),
        v4_leaf_exit_code=previous_stage['returncode'], automatic_retry=False,
        head_readouts_started=0, model_core_calls=0, production_writes=0))
    result = dict(schema='hepta.high-hazard-exposed-panel-diagnostic.v1', status='running',
                  actual_head_calls_started=0, actual_head_calls_returned=0,
                  row_dot_equivalents_started=0, row_dot_equivalents_returned=0,
                  real_model_core_calls=0, new_generated_rows=0, full_model_forwards=0,
                  gradient_steps=0, candidate_fits=0, native_calls=0, production_writes=0,
                  original_candidate_bytes_changed=False,
                  diagnostic_control_fields=1, field_bytes=384,
                  host_control_copy_attempts=0, host_parent_restore_attempts=0,
                  field_sha256=protocol['control_field_sha256'],
                  original_L1_and_354_guard_qualified=False,
                  independent_holdout_claimed=False, scenario_label_used_for_action=False,
                  v4_external_exit_code=observation['exit_code'],
                  representations={}, lifecycle=[], same_target_restoration={})
    targets = {};parents = {};pointers = {};ledger = None
    try:
        import numpy as np
        if np.__version__ != '2.3.5' or sys.byteorder != 'little':
            raise ValueError('Frozen NumPy and little endian required')
        sys.path.insert(0, protocol['original_source_root'])
        C = importlib.import_module('tools.hcsn.posterior_nonnegative_validation_20261231_bd7197.contract')
        if str(Path(C.__file__).resolve()) != protocol['contract_path']:
            raise ValueError('Unexpected original C.score module')
        fields = C.load_fields(protocol['admission_path'])
        projection = read(protocol['panel_result_path'])
        with gzip.open(protocol['panel_episodes_path'], 'rt') as stream:
            rows = [json.loads(line) for line in stream]
        if len(rows) != 1536 or projection['completed_episodes'] != 1536:
            raise ValueError('Exactly the exposed complete panel required')
        control_raw = (HERE/'CONTROL_FIELD_F32LE.bin').read_bytes()
        control = np.frombuffer(control_raw, dtype='<f4').reshape(2,48)
        assert sha(control_raw) == protocol['control_field_sha256'] and len(control_raw) == 384
        for rep in REPS:
            parent = fields[C.PARENTS[rep]]
            parents[rep] = parent.tobytes(order='C')
            targets[rep] = np.array(parent, dtype='<f4', order='C', copy=True)
            pointers[rep] = int(targets[rep].ctypes.data)
            assert not np.shares_memory(targets[rep], parent)
            result['lifecycle'].append(dict(representation=rep,generation=0,state='parent',
                target_pointer=pointers[rep],sha256=sha(parents[rep])))
        assert not np.shares_memory(targets['hcsn'], targets['ewma'])
        ledger = (HERE/'CALLS.jsonl').open('x', buffering=1)

        def budget(restore=False):
            wall_limit = 30 if restore else 27
            cpu_limit = 25 if restore else 23
            if time.monotonic()-wall_start >= wall_limit or time.process_time()-cpu_start >= cpu_limit:
                raise TimeoutError('Stop new readouts; restoration reserve')

        def design(row, rep):
            h = np.r_[np.asarray(row['features'][rep], dtype=np.float64),
                      np.asarray(row['joint'], dtype=np.float64)]
            if h.shape != (48,) or not np.isfinite(h).all():
                raise ValueError('Finite original 48-vector required')
            return h

        def call(rep, row, kind, row_index, expected_raw, restore=False):
            budget(restore=restore)
            target = targets[rep]
            assert int(target.ctypes.data) == pointers[rep]
            assert target.shape == (2,48) and target.dtype == np.dtype('<f4')
            assert target.tobytes(order='C') == expected_raw
            ordinal = result['actual_head_calls_started']+1
            result['actual_head_calls_started'] = ordinal
            result['row_dot_equivalents_started'] += 2
            ledger.write(json.dumps(dict(event='started', ordinal=ordinal, representation=rep,
                                         kind=kind, row_index=row_index))+'\n')
            value = C.score(target, design(row,rep))
            result['actual_head_calls_returned'] += 1
            result['row_dot_equivalents_returned'] += 2
            if not math.isfinite(value):
                raise ValueError('Nonfinite original C.score result')
            ledger.write(json.dumps(dict(event='returned', ordinal=ordinal, representation=rep,
                                         kind=kind, row_index=row_index, score_hex=value.hex()))+'\n')
            return value

        for rep in REPS:
            stats = dict(rows=[], zero_scores=0, last_disagreements=0,
                         nonpositive_exact_signed_margins=0, exact_readout_bound_failures=0)
            result['representations'][rep] = stats
            target = targets[rep]
            parent_sha = sha(parents[rep])
            before = call(rep, rows[0], 'parent_before', 0, parents[rep])
            assert struct.pack('<d', before) == struct.pack('<d', float(rows[0]['scores'][C.PARENTS[rep]]))
            min_mass = min_margin = min_relative = None
            max_error = Fraction(0);max_bound = Fraction(0)
            try:
                result['host_control_copy_attempts'] += 1
                target[:] = control
                assert int(target.ctypes.data) == pointers[rep] and target.tobytes(order='C') == control_raw
                result['lifecycle'].append(dict(representation=rep, generation=1, state='control',
                                               target_pointer=pointers[rep], sha256=sha(control_raw)))
                ledger.flush();os.fsync(ledger.fileno())
                for i,row in enumerate(rows):
                    family_index = i//256
                    assert row['scenario_index'] == family_index and row['scenario'] == C.SCENARIOS[family_index][0]
                    assert row['pair'] == (i%256)//2 and row['mirror'] == (1 if i%2==0 else -1)
                    label = int(row['label'])
                    last = 1 if row['observations'][-1]=='+' else -1
                    assert label in (-1,1) and row['scores']['last'] == float(last)
                    score = call(rep,row,'control',i,control_raw)
                    q = row['joint']
                    assert len(q)==24 and all(math.isfinite(x) and x>0 for x in q)
                    qp,qm = Fraction.from_float(float(q[22])),Fraction.from_float(float(q[23]))
                    mass = qp+qm;exact = qp-qm;signed = last*exact;relative = signed/mass
                    error = abs(Fraction.from_float(score)-exact)
                    bound = GAMMA*mass+TINY
                    match = (1 if score>0 else -1)==last
                    stats['zero_scores'] += int(score==0.)
                    stats['last_disagreements'] += int(not match)
                    stats['nonpositive_exact_signed_margins'] += int(signed<=0)
                    stats['exact_readout_bound_failures'] += int(error>bound)
                    min_mass = mass if min_mass is None else min(min_mass,mass)
                    min_margin = signed if min_margin is None else min(min_margin,signed)
                    min_relative = relative if min_relative is None else min(min_relative,relative)
                    max_error = max(max_error,error);max_bound = max(max_bound,bound)

                    stats['rows'].append(dict(index=i,row_id=row['row_id'],scenario=row['scenario'],
                        label=label,last=last,score_hex=score.hex(),control_correct=(1 if score>0 else -1)==label,
                        parent_correct=(1 if row['scores'][C.PARENTS[rep]]>0 else -1)==label,
                        last_correct=last==label,last_sign_equal=match,zero_score=score==0.,
                        component_mass=ratio(mass),exact_signed_margin=ratio(signed),
                        exact_relative_signed_margin=ratio(relative),exact_readout_error=ratio(error),
                        exact_readout_bound=ratio(bound),bound_pass=error<=bound))
                stats.update(minimum_component_mass=ratio(min_mass),
                             minimum_exact_signed_margin=ratio(min_margin),
                             minimum_relative_signed_margin=ratio(min_relative),
                             maximum_exact_readout_error=ratio(max_error),
                             maximum_exact_readout_bound=ratio(max_bound),
                             maximum_readout_error_upper=outward(max_error),
                             maximum_readout_bound_upper=outward(max_bound))
            finally:
                result['host_parent_restore_attempts'] += 1
                target[:] = np.frombuffer(parents[rep],dtype='<f4').reshape(2,48)
                restored = target.tobytes(order='C')==parents[rep] and int(target.ctypes.data)==pointers[rep]
                result['same_target_restoration'][rep] = restored
                result['lifecycle'].append(dict(representation=rep,generation=2,state='restored',
                                               target_pointer=pointers[rep],sha256=sha(target.tobytes(order='C'))))
                if not restored:
                    raise RuntimeError('Same target restoration failed')
            after = call(rep, rows[0], 'parent_after_restore', 0, parents[rep],restore=True)
            stats['parent_probe_before_hex'] = before.hex()
            stats['parent_probe_after_hex'] = after.hex()
            stats['parent_probe_byte_equal'] = struct.pack('<d',before)==struct.pack('<d',after)
            assert stats['parent_probe_byte_equal']
            stats['parent_sha256'] = parent_sha
            stats['target_pointer_unchanged'] = int(target.ctypes.data)==pointers[rep]
            summaries = {}
            for g,spec in enumerate(C.SCENARIOS):
                group = stats['rows'][256*g:256*(g+1)]
                correct = sum(x['control_correct'] for x in group)
                parent_correct = sum(x['parent_correct'] for x in group)
                last_correct = sum(x['last_correct'] for x in group)
                repairs = sum(x['control_correct'] and not x['parent_correct'] for x in group)
                regressions = sum(x['parent_correct'] and not x['control_correct'] for x in group)
                comparison = dict(repairs=repairs,regressions=regressions,
                                  mean_accuracy_change=(repairs-regressions)/256)
                assert correct==parent_correct+repairs-regressions
                assert parent_correct==projection['summaries'][spec[0]]['methods'][C.PARENTS[rep]]['correct']
                assert last_correct==projection['summaries'][spec[0]]['methods']['last']['correct']
                summaries[spec[0]] = dict(episodes=256,control_correct=correct,parent_correct=parent_correct,
                    last_correct=last_correct,**comparison,net_correct_change=repairs-regressions,
                    required_net_change=13 if spec[0] in ('static_iid','static_long_shift') else -5,
                    original_finite_panel_gate_pass=C.gate_pass(spec[0],comparison),
                    original_frozen_candidate_gate_pass=projection['task_admission'][rep]['gates'][spec[0]])
            stats['summaries'] = summaries

        assert result['actual_head_calls_started']==result['actual_head_calls_returned']==3076
        assert result['row_dot_equivalents_started']==result['row_dot_equivalents_returned']==6152
        assert all(x['exact_readout_bound_failures']==0 for x in result['representations'].values())
        verify_freeze()
        result.update(status='completed', counts_finalized=True,
            control_cached_head_calls=3072, parent_restore_probe_calls=4,
            all_twelve_diagnostic_gates_pass=all(
                summary['original_finite_panel_gate_pass']
                for stats in result['representations'].values() for summary in stats['summaries'].values()),
            control_equals_last_on_all_rows=all(stats['last_disagreements']==0 and stats['zero_scores']==0
                                               for stats in result['representations'].values()),
            cached_exact_margin_positive_all_rows=all(stats['nonpositive_exact_signed_margins']==0
                                                     for stats in result['representations'].values()),
            control_adopted=False, original_candidates_preserved=True,
            numpy_version=np.__version__,
            active_affinity_cpus=sorted(os.sched_getaffinity(0)))
    except BaseException as exc:
        result.update(status='failed', counts_finalized=False,
                      error=type(exc).__name__+': '+str(exc))
    finally:
        for rep,target in targets.items():
            try:
                if target.tobytes(order='C') != parents[rep]:
                    result['host_parent_restore_attempts'] += 1
                    target[:] = np.frombuffer(parents[rep],dtype='<f4').reshape(2,48)
                passed = target.tobytes(order='C')==parents[rep] and int(target.ctypes.data)==pointers[rep]
            except BaseException:
                passed = False
            result['same_target_restoration'][rep] = passed
            if not passed:
                result.update(status='failed',counts_finalized=False,error='Final target restoration failed')
        if ledger is not None:
            ledger.flush();os.fsync(ledger.fileno());ledger.close()
        result['elapsed_seconds'] = time.monotonic()-wall_start
        result['cpu_seconds'] = time.process_time()-cpu_start
        result['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result['restoration_scope'] = 'Normal/Python-exception path; not crash-safe or production ownership'
        if result['elapsed_seconds']>=30 or result['cpu_seconds']>=25:
            result.update(status='failed',counts_finalized=False,error='Declared resource limit exceeded')
        save(HERE/'RESULT.json', result)
        print(json.dumps({k:v for k,v in result.items() if k not in ('representations','lifecycle')}),
              flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    if result['status']!='completed':
        raise SystemExit(1)


if __name__=='__main__':
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--v4-terminal',required=True)
    parser.add_argument('--v4-terminal-sha256',required=True)
    arguments = parser.parse_args()
    run(arguments.v4_terminal, arguments.v4_terminal_sha256)
