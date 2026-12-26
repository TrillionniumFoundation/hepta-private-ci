"""One bounded original request; no model, GPU, optimizer or network calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    source = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    parent_fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    sys.set_int_max_str_digits(30000)
    os.umask(0o077)
    reserve = output / 'terminal.reserve'
    with reserve.open('xb') as stream:
        stream.write(bytes(131072)); stream.flush(); os.fsync(stream.fileno())
    ledger = output / 'events.jsonl'
    phase = 'source_binding'
    status, error, result = 'failed', None, None
    events = 0

    def jsonable(value):
        from fractions import Fraction
        if type(value) is Fraction:
            return str(value)
        if isinstance(value, dict):
            return {str(k): jsonable(v) for k, v in value.items()}
        if isinstance(value, (tuple, list)):
            return [jsonable(v) for v in value]
        return value

    def encode(value):
        return (json.dumps(jsonable(value), ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()

    def save(name, value):
        raw = encode(value)
        if len(raw) > 2097152:
            raise RuntimeError('frozen output file size budget')
        path = output / name
        with path.open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

    def event(body):
        nonlocal events
        record = {'sequence': events, 'phase': phase,
                  'CPU_seconds': time.process_time()-started_cpu,
                  'wall_seconds': time.perf_counter()-started_wall, 'body': body}
        raw = (json.dumps(jsonable(record), ensure_ascii=False, sort_keys=True)+'\n').encode()
        old_size = ledger.stat().st_size if ledger.exists() else 0
        if old_size+len(raw) > 1048576:
            raise RuntimeError('frozen event budget')
        with ledger.open('ab') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        events += 1

    def expired(signum, frame):
        raise TimeoutError('frozen CPU/wall limit reached')

    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(40)
    try:
        freeze_raw = (source/'SOURCE_FREEZE.json').read_bytes()
        if hashlib.sha256(freeze_raw).hexdigest() != args.freeze_sha256:
            raise ValueError('source freeze differs from original dispatch')
        freeze = json.loads(freeze_raw)
        for name, expected in freeze['files'].items():
            path = source/name
            if path.is_symlink():
                raise ValueError('source symlink')
            raw = path.read_bytes()
            if {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()} != expected:
                raise ValueError('frozen source differs: '+name)
        protocol = json.loads((source/'PROTOCOL.json').read_bytes())
        spec = protocol['actual_catalog']
        input_path = source.parent.parent / spec['path_relative_to_task_root']
        raw = input_path.read_bytes()
        if len(raw) != spec['bytes'] or hashlib.sha256(raw).hexdigest() != spec['sha256']:
            raise ValueError('original complete catalogue differs')
        event({'kind':'source_bound','frozen_files':len(freeze['files']),
               'freeze_sha256':args.freeze_sha256,'input_sha256':spec['sha256']})

        from fractions import Fraction as F
        from risk_core import solve, need
        from qualification import run
        phase = 'qualification'
        event({'kind':'intent','analytical_groups_bounds':[0,6], 'input_refusals_bounds':[0,3]})
        t = time.process_time()
        qualified = run(event)
        qualification_cpu = time.process_time()-t
        qualification_pin = save('QUALIFICATION.json', qualified)
        event({'kind':'complete','analytical_groups':6,'input_refusals':3,'file':qualification_pin})

        phase = 'actual_catalog_parse'
        document = json.loads(raw)
        need(document['schema'] == 'joint-law-history-frozen-root-policy-catalog-v1'
             and document['profiles_must_remain_distinct_unless_new_mixture_class_declared'] is True,
             'original catalogue schema and profile boundary')
        need(len(document['policies']) == 6, 'six frozen complete controllers')
        profiles = []
        for root, prefix in ((0,0),(66,4)):
            chosen = [row for row in document['policies'] if row['profile_node'] == root]
            need([row['initial_controller_prior'] for row in chosen] == ['0','1/2','1'],
                 'fixed controller catalogue order')
            catalog = []
            for row in chosen:
                need(row['prefix_calls'] == prefix
                     and row['component_law_order'] == ['learned_exact','archived_independent']
                     and row['controller_is_frozen_when_unknown_outer_law_mixture_changes'] is True,
                     'complete hidden-law information restriction')
                pair = []
                need(len(row['component_PMFS_including_prefix_calls']) == 2, 'two complete law PMFs')
                for atoms in row['component_PMFS_including_prefix_calls']:
                    pmf = {}
                    for reward, calls, probability in atoms:
                        need(type(reward) is str and type(probability) is str
                             and type(calls) is int and calls >= prefix, 'exact joint atom encoding')
                        atom = (F(reward), calls)
                        need(atom not in pmf, 'duplicate joint atom')
                        pmf[atom] = F(probability)
                    pair.append(pmf)
                catalog.append(pair)
            need(catalog[0] == catalog[1] == catalog[2],
                 'nondegenerate actual catalogue is outside this frozen audit')
            profiles.append((root,prefix,catalog,chosen))
        phase = 'actual_degenerate_worst_prior'
        event({'kind':'intent','fixed_policy_solves_bounds':[0,2], 'actual_q_searches':0})
        results = []
        actual_cpu_start = time.process_time()
        for root,prefix,catalog,chosen in profiles:
            answer = solve(catalog)
            need(answer['distribution_degeneracy_proved'] and answer['root_lottery_search_skipped'],
                 'actual search must remain skipped')
            row = {'profile_node':root,'prefix_calls':prefix,
                   'controller_document_pins':[x['controller_document_pin'] for x in chosen],
                   'exact_component_PMF_equality':True,'answer':answer}
            results.append(row)
            event({'kind':'fixed_policy_complete','profile_node':root,'answer':answer})
        actual_cpu = time.process_time()-actual_cpu_start
        result = {'schema':'hepta-two-law-finite-catalog-risk-result-v1',
                  'qualification':qualification_pin,'profiles':results,
                  'qualification_CPU_seconds':qualification_cpu,
                  'actual_worst_prior_CPU_seconds':actual_cpu,
                  'actual_q_searches':0,'new_scientific_effects':protocol['new_scientific_effects'],
                  'source_freeze_sha256':args.freeze_sha256,
                  'catalog_sha256':spec['sha256'],
                  'actual_catalog_gain_claimed':False,'fresh_holdout_claimed':False}
        status = 'completed'
        phase = 'completed'
    except BaseException as failure:
        error = {'type':type(failure).__name__, 'message':str(failure)[:4096]}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        if reserve.exists():
            reserve.unlink()
        terminal = {'status':status,'phase':phase,'error':error,'result':result,
                    'events_returned':events,'CPU_seconds_preterminal':time.process_time()-started_cpu,
                    'wall_seconds_preterminal':time.perf_counter()-started_wall,
                    'maximum_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    'terminal_fsync_cost_included':False,
                    'missing_terminal_must_remain_unknown':True}
        save('RESULT.json', terminal)
    print(json.dumps({'status':status,'phase':phase,'error':error,'output':str(output)},sort_keys=True))
    return 0 if status == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
