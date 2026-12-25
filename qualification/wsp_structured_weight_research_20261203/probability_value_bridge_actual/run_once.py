"""Fixed, source-audited, single direct child with complete evidence accounting."""
import time
started = time.monotonic()
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def read(spec):
    need(set(spec) == {'path', 'bytes', 'sha256'}, 'exact whole-file identity')
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and hashlib.sha256(raw).hexdigest() == spec['sha256'], 'complete pinned bytes')
    return raw


def verify(result, child_out, p, protocol_sha):
    need(result['status'] == 'COMPLETE_EXACT_WEIGHTED_TO_NORMALIZED_VALUE_BRIDGE' and
         result['source'] == p['source'] and result['protocol_sha256'] == protocol_sha, 'whole successful result identity')
    need(len(result['worlds']) == 16 and [w['archive'] for w in result['worlds']] == p['world_archives'], 'whole original world order')
    need(len({w['world'] for w in result['worlds']}) == 16, 'distinct original worlds')
    pins = [result['claim']]
    claim = json.loads(read(result['claim']))
    need(claim['source'] == p['source'] and claim['protocol_sha256'] == protocol_sha and
         claim['policies'] == p['policies'] and claim['laws'] == p['laws'] and
         claim['actual_new_exact_policy_DP_evaluations'] == 128, 'fixed scientific claim')
    for world in result['worlds']:
        n = world['states']
        need(type(n) is int and n > 0 and set(world['policy_results']) == set(p['policies']) and
             set(world['vector_files']) == set(p['policies']), 'complete four-policy evidence')
        mass = json.loads(gzip.decompress(read(world['mass_bound_file'])))
        pins.append(world['mass_bound_file'])
        need(mass['world'] == world['world'] and mass['source_archive'] == world['archive'] and
             len(mass['rows']) == world['continuation_rows'] and mass['strict_tick_advance_verified'] is True,
             'complete row mass and horizon evidence')
        for field in ('epsilon', 'terminal_absolute_R', 'edge_absolute_C', 'Delta_0_through_6'):
            need(mass[field] == world[field], 'same theorem coefficients and bounds')
        need(len(world['Delta_0_through_6']) == 7, 'six-decision bound vector')
        for policy in p['policies']:
            pin = world['vector_files'][policy]
            pins.append(pin)
            vector = json.loads(gzip.decompress(read(pin)))
            summary = world['policy_results'][policy]
            need(vector['world'] == world['world'] and vector['policy'] == policy and vector['laws'] == p['laws'], 'policy and law identity')
            need(vector['model_sha256'] == summary['model_sha256'] and
                 vector['action_sha256'] == summary['action_sha256'], 'stored model/action identity')
            need(len(vector['values']) == 2 and all(len(v) == n for v in vector['values']), 'all original states, both exact laws')
            need(vector['values'][0][0] == summary['root_weighted'] and
                 vector['values'][1][0] == summary['root_normalized'], 'full vector and root identity')
            need(summary['historical_exact_weighted_root_matches'] is True and summary['all_state_error_bound_verified'] is True,
                 'prior roots and exact error certificate pass')
        need(set(world['comparisons']) == set(p['policies'][1:]) and
             all(v['two_policy_difference_bound_verified'] is True for v in world['comparisons'].values()), 'all fixed policy comparisons')
    need(len(pins) == 81 and all(Path(pin['path']).parent == child_out for pin in pins), 'complete child-owned artifacts')
    need(len({pin['path'] for pin in pins}) == 81, 'distinct retained artifacts')
    expected = {'worlds_completed': 16, 'states_admitted': 8688, 'graph_edges_admitted': 9449,
        'archive_members_verified': 96, 'exact_policy_value_evaluations': 128, 'exact_policy_state_equations': 69504,
        'new_neural_forwards': 0, 'new_gradients': 0, 'new_optimizer_steps': 0, 'new_checkpoints': 0,
        'new_policy_selection': 0, 'new_worlds': 0, 'new_optimal_policy_DP': 0, 'original_graph_mutations': 0}
    work = result['work']
    need(all(work.get(k) == v for k, v in expected.items()), 'predeclared work counts')
    need(work['terminal_value_equations']+work['continuation_value_equations'] == 69504 and
         work['exact_row_masses_checked'] == sum(w['continuation_rows'] for w in result['worlds']), 'complete equation counts')
    for key in ('all_historical_weighted_roots_reproduced', 'all_state_value_error_bounds_verified',
                'original_graph_and_checkpoint_bytes_unchanged', 'seen_development_data_only',
                'no_deployment_or_market_law_validation', 'no_training_cost_or_independent_selection_budget_equivalence_claim',
                'no_new_policy_or_checkpoint_selected'):
        need(result[key] is True, 'fixed result boundary')
    return {'artifact_count': len(pins), 'all_bytes_and_vector_extents_checked': True,
            'work_counts_checked': True, 'not_an_independent_mathematical_reimplementation': True}


need(sys.flags.optimize == 0, 'optimized Python not admitted')
parser = argparse.ArgumentParser()
parser.add_argument('--protocol', required=True)
parser.add_argument('--protocol-sha256', required=True)
args = parser.parse_args()
protocol_raw = Path(args.protocol).read_bytes()
need(hashlib.sha256(protocol_raw).hexdigest() == args.protocol_sha256, 'whole frozen protocol')
p = json.loads(protocol_raw)
need(p['status'] == 'APPROVED_FIXED_DIAGNOSTIC' and p['budget'] == {'cpu_seconds': 30, 'wall_seconds': 45}, 'fixed approved budget')
need(read(p['owner_source']) == Path(__file__).read_bytes(), 'owner source bytes')
read(p['source'])
need(p['process_accounting_profile'] == 'SOURCE_AUDITED_FIXED_SINGLE_CHILD_PORTABLE', 'fixed direct-child profile')
out, child_out = Path(p['owner_output']), Path(p['output'])
out.mkdir(parents=True, exist_ok=False)
need(not child_out.exists(), 'create-only child output')
process, expired, owner_exception = None, False, None
cleanup = {'attempted': False, 'kill_error': None, 'wait_error': None, 'direct_child_reaped': False}
before = resource.getrusage(resource.RUSAGE_CHILDREN)
try:
    with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
        need(time.monotonic()-started < 45, 'owner prevalidation within wall budget')
        process = subprocess.Popen([sys.executable, '-B', p['source']['path'], '--protocol', args.protocol,
                                    '--protocol-sha256', args.protocol_sha256],
                                   cwd=out, start_new_session=True, stdout=stdout, stderr=stderr)
        while process.poll() is None:
            remaining = 45-(time.monotonic()-started)
            if remaining <= 0:
                expired = True
                break
            try:
                process.wait(timeout=min(1.0, remaining))
            except subprocess.TimeoutExpired:
                pass
except BaseException as error:
    owner_exception = {'type': type(error).__name__, 'message': str(error)}
finally:
    if process is not None and process.poll() is None:
        cleanup['attempted'] = True
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException as error:
            cleanup['kill_error'] = {'type': type(error).__name__, 'message': str(error)}
        try:
            process.wait(timeout=5)
        except BaseException as error:
            cleanup['wait_error'] = {'type': type(error).__name__, 'message': str(error)}
    cleanup['direct_child_reaped'] = process is not None and process.returncode is not None
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    parsed, pins, errors = {}, {}, {}
    for name in ('RESULT.json', 'COMPLETE_COST.json'):
        try:
            path = child_out/name
            raw = path.read_bytes()
            parsed[name] = json.loads(raw)
            need(type(parsed[name]) is dict, 'complete evidence object')
            pins[name] = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        except BaseException as error:
            errors[name] = {'type': type(error).__name__, 'message': str(error)}
    evidence, evidence_error = None, None
    try:
        evidence = verify(parsed['RESULT.json'], child_out, p, args.protocol_sha256)
        cost = parsed['COMPLETE_COST.json']
        need(cost['source'] == p['source'] and cost['protocol_sha256'] == args.protocol_sha256 and
             cost['work'] == parsed['RESULT.json']['work'], 'complete child cost identity')
        need(all(finite(cost[k]) for k in ('whole_child_CPU_seconds', 'child_phase_wall_seconds', 'maxrss_KiB')), 'finite child cost')
    except BaseException as error:
        evidence_error = {'type': type(error).__name__, 'message': str(error)}
    usage = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu, wall = usage.ru_utime+usage.ru_stime, time.monotonic()-started
    complete = (process is not None and process.returncode == 0 and cleanup['direct_child_reaped'] and
        cleanup['kill_error'] is None and cleanup['wait_error'] is None and owner_exception is None and
        not expired and not errors and evidence is not None and evidence_error is None and
        not (child_out/'FAILURE.json').exists() and all(finite(v) for v in (child_cpu, owner_cpu, wall)) and
        child_cpu+owner_cpu <= 30 and wall <= 45)
    receipt = {'status': 'COMPLETE_WITHIN_BUDGET' if complete else 'FAILED_OR_INCOMPLETE_NO_RETRY',
        'source': p['source'], 'protocol_sha256': args.protocol_sha256, 'child_artifacts': pins,
        'complete_evidence_verification': evidence, 'evidence_error': evidence_error, 'parse_errors': errors,
        'owner_exception': owner_exception, 'external_timeout': expired,
        'exit_code': process.returncode if process is not None else None, 'cleanup': cleanup,
        'waited_child_CPU_seconds': child_cpu, 'owner_CPU_seconds': owner_cpu,
        'combined_CPU_seconds': child_cpu+owner_cpu, 'wall_seconds': wall, 'child_maxrss_KiB': after.ru_maxrss,
        'process_accounting_profile': p['process_accounting_profile'],
        'no_unrelated_child_enumeration_or_signals': True, 'unknown_descendant_family_runtime_verification': False,
        'all_scientific_prefixes_retained_without_retry': True,
        'cost_scope': 'Full waited source-audited direct child and full owner RUSAGE_SELF including artifact hashes/gzip/vector checks. Wall starts after first time import. Final small receipt serialization/write/print/exit excluded. No claim about arbitrary unknown descendants.'}
    try:
        with (out/'EXTERNAL_COST.json').open('x') as stream:
            json.dump(receipt, stream, sort_keys=True, separators=(',', ':'), allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps(receipt, sort_keys=True), flush=True)
    except BaseException as error:
        complete = False
        sys.stderr.write(json.dumps({'status': 'OWNER_RECEIPT_FAILURE', 'message': str(error), 'receipt': receipt}, sort_keys=True)+'\n')
sys.exit(0 if complete else 1)
