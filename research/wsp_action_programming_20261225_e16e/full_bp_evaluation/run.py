import os
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[variable] = '1'
import time
START_WALL = time.monotonic()
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import resource
import signal
import sys
import traceback

import numpy as np
from common import Evidence, admit, document, identity, read
from evaluate import all_actions, all_pmfs, cases_and_inputs
from analysis import analyze


def interrupted(signum, frame):
    raise TimeoutError('frozen BP evaluation resource boundary')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='run1')
    options = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = (root / options.output).resolve()
    assert output.is_relative_to(root) and output != root
    output.mkdir(mode=0o700, exist_ok=False)
    protocol = document(root / 'PROTOCOL.json')
    limits = protocol['resource_contract']
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (limits['CPU_soft_seconds'], limits['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space_bytes'], limits['address_space_bytes']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(limits['wall_seconds'])
    evidence = Evidence(output, limits['output_bytes'])
    counts, phase_costs = Counter(), {}
    result = dict(schema='hepta.wsp.full-bp-evaluation-result.v1', completed=False, phase='admission',
        new_gradients=0, new_worlds=0, new_entropy_calls=0, new_bootstrap_runs=0, candidate_reselection=False,
        production_adoption=False, primary_family_changed=False, comparator_PMFS_recomputed=False)
    try:
        assert np.__version__ == '2.3.5'
        frozen_raw = read(root / 'SOURCE_FREEZE.json')
        frozen = document(root / 'SOURCE_FREEZE.json')
        descriptor = document(root / 'INPUTS.private.json', frozen['input_descriptor'])
        evidence.save('START.private.json', dict(argv=sys.argv, source_freeze=identity(frozen_raw),
            started_at_UTC=datetime.now(timezone.utc).isoformat(), resource_contract=limits))
        reference, actor, core, parameters, risk_weights, audit = admit(root, descriptor, frozen, evidence)
        result.update(source_freeze=identity(frozen_raw), candidate_freeze=frozen['candidate'], checkpoint_audit=audit)
        result['phase'] = 'input_freeze'
        cases, input_pin, input_pins = cases_and_inputs(descriptor, reference, protocol, evidence)
        result['inputs_frozen'] = input_pin
        result['phase'] = 'original_Actor_and_action_freeze'
        started = time.process_time()
        actions, action_pin = all_actions(cases, reference, actor, core, parameters, risk_weights, evidence, counts)
        phase_costs['all_actions_and_cross_checks'] = time.process_time() - started
        result['all_actions_frozen'] = action_pin
        read(output / action_pin['file'], action_pin)
        result['phase'] = 'exact_PMFS'
        started = time.process_time()
        records, pmf_pin = all_pmfs(cases, actions, reference, protocol, descriptor, input_pins, evidence, counts)
        phase_costs['exact_BP_PMFS_and_comparator_reads'] = time.process_time() - started
        result['all_PMFS'] = pmf_pin
        result['phase'] = 'exact_cohorts_and_secondary_bounds'
        started = time.process_time()
        result['statistics'] = analyze(records, reference, protocol, descriptor, evidence)
        phase_costs['exact_cohorts_and_secondary_bounds'] = time.process_time() - started
        for filename, expected in frozen['sources'].items():
            read(root / filename, expected)
        release = document(root / 'ACCESS_RELEASE.json')
        for filename, expected in release['pins'].items():
            read(root.parent / filename, expected)
        assert counts['complete_binary_PMFs'] == 1378 and counts['verified_comparator_PMF_members'] == 689
        assert time.process_time() < limits['CPU_soft_seconds']
        result.update(completed=True, phase='completed', completed_worlds=dict(confirmation=512, development=177),
            fixed_history_exclusion_count=6992, population_CVaR_or_J_claim=False,
            completed_at_UTC=datetime.now(timezone.utc).isoformat())
    except BaseException as error:
        result.update(error=dict(type=type(error).__name__, message=str(error)), traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(counts=dict(counts), phase_CPU_seconds=phase_costs, CPU_seconds=time.process_time(),
            wall_seconds=time.monotonic() - START_WALL, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            output_bytes_before_result=evidence.used, command_exit=0 if result['completed'] else 1)
        result_pin = evidence.save('RESULT.private.json', result)
        with (root / 'ATTEMPTS.private.jsonl').open('a') as ledger:
            ledger.write(json.dumps(dict(output=output.name, exit=result['command_exit'], CPU_seconds=result['CPU_seconds'],
                phase=result['phase'], result=result_pin, error=result.get('error')), sort_keys=True) + '\n')
    print(json.dumps({name: result[name] for name in ('completed', 'command_exit', 'phase', 'CPU_seconds', 'counts')}, sort_keys=True), flush=True)
    return result['command_exit']


if __name__ == '__main__':
    sys.exit(main())
