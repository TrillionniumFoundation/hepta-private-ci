"""Exactly one cube certificate child, full wait4 cost, no retry or model calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import signal
import stat
import subprocess
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, message):
    if not value:
        raise ValueError(message)


def exact(value):
    need(set(value) == {'numerator_hex', 'denominator_hex'}, 'ratio schema')
    q = F(int(value['numerator_hex'], 16), int(value['denominator_hex'], 16))
    need({'numerator_hex': format(q.numerator, 'x'), 'denominator_hex': format(q.denominator, 'x')} == value, 'canonical ratio')
    return q


def write(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def main():
    wall_start = time.monotonic()
    need(not sys.flags.optimize and len(sys.argv) == 3, 'exact reviewed invocation')
    protocol = Path(sys.argv[1]); raw = protocol.read_bytes()
    need(sha(raw) == sys.argv[2], 'external protocol identity')
    plan = json.loads(raw)
    need(plan['schema'] == 'hepta.act.confidence-cube.protocol.v1'
         and plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW', 'reviewed frozen protocol')
    root = Path(__file__).resolve().parent
    need(protocol.parent.resolve() == root, 'owner-local frozen protocol')
    need(plan['budget'] == {'child_CPU_seconds': 30, 'child_wall_seconds': 80,
        'combined_CPU_seconds': 35, 'owner_wall_seconds': 90, 'outer_watchdog_seconds': 95,
        'address_space_bytes': 1073741824, 'output_bytes': 134217728,
        'max_runs': 1, 'automatic_retry': False}, 'unchanged complete budgets')
    for name in ('source', 'owner_source', 'rounding_source', 'math'):
        pin = plan['files'][name]; payload = Path(pin['path']).read_bytes()
        need(len(payload) == pin['bytes'] and sha(payload) == pin['sha256'], 'reviewed executable and proof source')
    need(Path(plan['files']['owner_source']['path']).resolve() == Path(__file__).resolve(), 'actual owner identity')
    out = Path(plan['output'])
    need(out.parent.resolve() == root and out.name == 'actual_v1' and not out.exists(), 'new isolated output')
    intent = root/'EXECUTION_INTENT.json'
    need(not intent.exists() and not (root/'EXTERNAL_COST.json').exists(), 'at-most-once owner')
    write(intent, {'schema': 'hepta.act.confidence-cube.intent.v1', 'protocol_sha256': sha(raw),
                   'source_sha256': plan['files']['source']['sha256'], 'max_launches': 1,
                   'automatic_retry': False, 'owner_pid': os.getpid()})

    def limits():
        for kind, soft, hard in [(resource.RLIMIT_CPU, 30, 31),
                                  (resource.RLIMIT_AS, 1073741824, 1073741824),
                                  (resource.RLIMIT_FSIZE, 134217728, 134217728),
                                  (resource.RLIMIT_CORE, 0, 0)]:
            inherited = resource.getrlimit(kind)[1]
            need(inherited == resource.RLIM_INFINITY or inherited >= hard, 'never raise inherited hard cap')
            resource.setrlimit(kind, (soft, hard))

    code, usage, launched, timeout, child = None, None, 0, False, None
    child_wall_start, child_wall, reported_cost = None, None, None
    error, complete, result_pin, output_manifest = None, False, None, []
    try:
        with (root/'STDOUT.raw').open('xb') as stdout, (root/'STDERR.raw').open('xb') as stderr:
            child_wall_start = time.monotonic()
            child = subprocess.Popen([sys.executable, '-B', plan['files']['source']['path'], str(protocol), sha(raw)],
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True, preexec_fn=limits)
            launched = 1
            while True:
                pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    break
                if time.monotonic()-wall_start >= 95:
                    timeout = True; os.killpg(child.pid, signal.SIGKILL)
                    pid, status, usage = os.wait4(child.pid, 0); break
                time.sleep(0.05)
            child_wall = time.monotonic()-child_wall_start
            code = os.waitstatus_to_exitcode(status); child.returncode = code
        need(code == 0 and (out/'RESULT.json').is_file() and (out/'COMPLETE_COST.json').is_file()
             and not (out/'FAILURE.json').exists(), 'complete scientific child')
        result_raw = (out/'RESULT.json').read_bytes(); result = json.loads(result_raw)
        reported_cost = json.loads((out/'COMPLETE_COST.json').read_bytes())
        need(set(reported_cost) == {'child_process_CPU_seconds_before_final_cost_receipt',
             'wall_seconds_before_final_cost_receipt', 'maxrss_kib', 'work', 'scope'}, 'complete child cost receipt schema')
        for name in ('child_process_CPU_seconds_before_final_cost_receipt', 'wall_seconds_before_final_cost_receipt'):
            value = reported_cost[name]
            need(type(value) in (int, float) and math.isfinite(value) and value >= 0, 'finite nonnegative child cost')
        need(type(reported_cost['maxrss_kib']) is int and reported_cost['maxrss_kib'] >= 0, 'nonnegative child memory cost')
        need(reported_cost['work'] == result['work'], 'cost and complete result have the same work accounting')
        need(result['schema'] == 'hepta.act.confidence-cube.certificate.v1' and result['status'] == 'COMPLETE'
             and result['protocol_sha256'] == sha(raw) and result['source_sha256'] == plan['files']['source']['sha256'], 'complete source-bound report')
        for flag in ('opaque_backend_conformance_proved', 'activation_global_error_proved',
                     'deployed_F64_norm_filter_equivalence_proved', 'PRICE_quality_improvement_proved',
                     'production_eligible', 'PR304_claims_expanded'):
            need(result[flag] is False, 'scope flag remains false: '+flag)
        need([(profile['cube_upper'], profile['activation_error_condition']) for profile in result['profiles']]
             == [(1, 0), (1, 1), (2, 0), (2, 1)], 'all four preregistered profiles')
        for profile in result['profiles']:
            need(profile['activation_condition_proved_for_opaque_backend'] is False, 'activation assumption retained')
            need([(row['index'], row['center']) for row in profile['rows']]
                 == [(i, name) for i in range(42) for name in ('original', 'current')], 'all rows and centers')
            for row in profile['rows']:
                remaining = exact(row['center_box_margin_lower']) - exact(row['matrix_margin_loss_upper']) - sum(map(exact, row['readout_error_upper']))
                need(remaining == exact(row['remaining_margin_lower']), 'exact final lower-bound identity')
                need(row['conditional_action_zero_proved'] == (row['first_layer_finite_domain'] and row['hidden_range_domain'] and remaining > 0), 'strict conditional decision')
            need(profile['all_rows_two_centers_proved'] == all(row['conditional_action_zero_proved'] for row in profile['rows']), 'complete profile decision')
        need(result['all_four_profiles_proved_conditionally'] == all(profile['all_rows_two_centers_proved'] for profile in result['profiles']), 'complete aggregate decision')
        need(len(result['negative_controls']) == 15 and len(set(result['negative_controls'])) == 15, 'all fixed negative controls')
        work = result['work']
        for key in ('new_neural_graph_executions', 'new_GELU_calls', 'new_backbone_calls', 'new_candidate_parameters',
                    'backward_calls', 'optimizer_steps', 'new_graph_DP', 'new_worlds'):
            need(work[key] == 0, 'no new execution: '+key)
        expected = {'exact_W1_input_multiplications': 8300544, 'exact_W1_reconstructions': 10752,
                    'independent_original_group_crosschecks': 64512, 'reference_parameter_RNE32_products': 128,
                    'reference_parameter_RNE32_additions': 128, 'reference_parameter_midpoint_checks': 256,
                    'exact_cube_unit_bounds': 21504, 'exact_hidden_unit_boxes': 43008, 'exact_row_family_bounds': 336}
        need(all(work[key] == value for key, value in expected.items()), 'all planned numerical work')
        trace_paths = {'affine': 'AFFINE.private.json', 'parameter_rounding': 'PARAMETER_ROUNDING.private.json'}
        for name, pin in result['traces'].items():
            path = out/trace_paths.get(name, name)
            need(path.parent == out and path.is_file() and not path.is_symlink(), 'local trace')
            data = path.read_bytes()
            need(len(data) == pin['bytes'] and sha(data) == pin['sha256'], 'complete trace identity')
        for path in sorted(out.iterdir()):
            need(stat.S_ISREG(path.lstat().st_mode), 'regular result members')
            data = path.read_bytes(); output_manifest.append({'name': path.name, 'bytes': len(data), 'sha256': sha(data)})
        need(sum(item['bytes'] for item in output_manifest) <= plan['budget']['output_bytes'], 'complete output size')
        result_pin = {'bytes': len(result_raw), 'sha256': sha(result_raw)}
        complete = True
    except BaseException as problem:
        error = type(problem).__name__ + ': ' + str(problem)
        if child is not None and usage is None:
            # This owner may stop only its own one recorded process group.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                _, status, usage = os.wait4(child.pid, 0)
                child_wall = time.monotonic()-child_wall_start
                code = os.waitstatus_to_exitcode(status); child.returncode = code
            except ChildProcessError:
                error += '; child accounting unavailable, never retry'
    cpu = usage.ru_utime+usage.ru_stime if usage is not None else 0.0
    own = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu, wall = own.ru_utime+own.ru_stime, time.monotonic()-wall_start
    within = (usage is not None and child_wall is not None and math.isfinite(child_wall)
              and 0 <= child_wall <= 80 and cpu <= 30 and cpu+owner_cpu <= 35 and wall <= 90)
    receipt = {'schema': 'hepta.act.confidence-cube.owner.v1',
               'status': 'COMPLETE_WITHIN_BUDGET' if complete and within else 'FAILED_OR_OVER_BUDGET',
               'complete': complete, 'within_budget': within, 'error': error,
               'exit_code': code, 'child_launches': launched, 'outer_watchdog_fired': timeout,
               'waited_child_CPU_seconds': cpu if usage is not None else None,
               'owner_CPU_seconds_full_process_before_receipt': owner_cpu,
               'combined_CPU_seconds_before_receipt': cpu+owner_cpu if usage is not None else None,
               'complete_child_wall_seconds': child_wall, 'reported_child_cost': reported_cost,
               'wall_seconds_before_receipt': wall, 'child_maxrss_kib': usage.ru_maxrss if usage is not None else None,
               'protocol_sha256': sha(raw), 'source_sha256': plan['files']['source']['sha256'],
               'result': result_pin, 'output_manifest': output_manifest, 'automatic_retry': False,
               'cost_boundary': 'Complete child wall from immediately before Popen through wait4 return, including startup/exit and polling delay. Owner wall starts at main entry and excludes interpreter/import startup; owner CPU includes full process through final verification. Final external receipt serialization/fsync/exit excluded. Wait4 CPU and complete child wall remain the acceptance clocks.',
               'acceptance_boundary': 'Completion and budget checks; conditional numerical proof outcomes are reported separately, including INCONCLUSIVE.',
               'new_neural_graph_executions': 0, 'new_GELU_calls': 0}
    write(root/'EXTERNAL_COST.json', receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if complete and within else 1


if __name__ == '__main__':
    raise SystemExit(main())
