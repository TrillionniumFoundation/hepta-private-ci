"""Bounded new interval adapter qualification; zero real NPZ or actual solve."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parent
CLEANUP_SOURCE = ROOT / 'frozen_cleanup_helper.py'
CLEANUP_SHA = '64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
NAMES = ['interval_arithmetic.py','interval_point_oracle.py','interval_solver.py','parent_point_binding.py',
         'interval_actual_binding.py','interval_actual_runner.py','interval_actual_operator.py','frozen_cleanup_helper.py',
         'synthetic_metadata.py','test_interval_actual_binding.py','cli_stub.py','boundary_qualification_operator.py','OPERATOR_DERIVATION_V1.json']
PROFILE = {'cpus':1, 'threads':1, 'address_space_bytes':536870912, 'file_bytes':67108864, 'cpu_seconds':120, 'wall_seconds':180}


def bounded_read(path, limit, receipt):
    receipt['file_reads_attempted'] += 1
    if path.is_symlink():
        raise ValueError('qualification input/artifact symlink refused')
    with path.open('rb') as handle:
        data = handle.read(limit + 1)
    receipt['file_bytes_read'] += len(data)
    if len(data) > limit:
        raise ValueError('qualification input/artifact byte cap exceeded')
    receipt['file_reads_completed'] += 1
    return data


def identities(receipt):
    result = {}
    for name in NAMES:
        data = bounded_read(ROOT / name, 262144, receipt)
        result[name] = {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    data = bounded_read(CLEANUP_SOURCE, 262144, receipt)
    result['inherited_cleanup_helper'] = {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    if result['inherited_cleanup_helper']['sha256'] != CLEANUP_SHA:
        raise ValueError('reviewed cleanup helper identity mismatch')
    return result, data


def constrain():
    os.setsid(); os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for kind, value in [(resource.RLIMIT_AS,536870912),(resource.RLIMIT_FSIZE,67108864),
                        (resource.RLIMIT_CPU,120),(resource.RLIMIT_CORE,0)]:
        resource.setrlimit(kind,(value,value))


def inventory(output, receipt):
    receipt.update(artifacts={}, artifact_inventory_errors=[], artifact_absent=[])
    for name in ('CONTROLS.json','STDERR.private.txt'):
        try:
            path = output / name
            if not path.exists():
                receipt['artifact_absent'].append(name)
                if receipt['subprocess_started']:
                    raise FileNotFoundError('started qualification artifact absent')
                continue
            data = bounded_read(path, PROFILE['file_bytes'], receipt)
            receipt['artifacts'][name] = {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        except BaseException as error:
            receipt['artifact_inventory_errors'].append({'name':name,'error_type':type(error).__name__})
            receipt['status'] = 'failed'
    receipt['artifact_inventory_completed'] = not receipt['artifact_inventory_errors']


def save_receipt(output, receipt):
    receipt['receipt_write_errors'] = []
    try:
        (output/'OPERATOR_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    except BaseException as error:
        receipt['receipt_write_errors'].append({'name':'OPERATOR_RECEIPT.json','error_type':type(error).__name__})
        receipt['status'] = 'failed'


def main():
    output = ROOT / 'boundary_qualification_v1'; output.mkdir(exist_ok=False)
    start, self0, child0 = time.monotonic(), resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {'schema':'hepta.interval-point.adapter-qualification-operator.v1','status':'starting','profile':PROFILE,
        'subprocess_attempted':0,'subprocess_started':0,'subprocess_completed':0,'automatic_science_retry':False,
        'real_NPZ_reads':0,'model_forwards':0,'actual_candidate_constructions':0,'actual_bound_instantiations':0,
        'qualification_identity':'pft971240-interval-actual-boundary-20261231-v1',
        'physical_network_measured':False,'initial_distribution_measured':False,
        'file_reads_attempted':0,'file_reads_completed':0,'file_bytes_read':0,
        'nested_terminal_unknown':False,'nested_tree_state':'not_started'}
    process, helper, child_start = None, None, None
    try:
        before, cleanup_data = identities(receipt); receipt['source_before'] = before
        protocol_data=bounded_read(ROOT/'ADAPTER_QUALIFICATION_PROTOCOL_V1.json',1048576,receipt)
        protocol=json.loads(protocol_data)
        if protocol['schema']!='hepta.interval-point.adapter-qualification-protocol.v1' or protocol['sources']!=before:
            raise ValueError('qualification protocol/source identity mismatch')
        receipt['protocol_identity']={'bytes':len(protocol_data),'sha256':hashlib.sha256(protocol_data).hexdigest()}
        helper = types.ModuleType('frozen_cleanup_helper'); helper.__file__ = str(CLEANUP_SOURCE)
        exec(compile(cleanup_data,str(CLEANUP_SOURCE),'exec'),helper.__dict__)
        environment = {k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','TZ')}
        environment.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        receipt['subprocess_attempted'] += 1; child_start = time.monotonic()
        with (output/'CONTROLS.json').open('wb') as stdout, (output/'STDERR.private.txt').open('wb') as stderr:
            process = subprocess.Popen([sys.executable,'-B',str(ROOT/'test_interval_actual_binding.py')],stdout=stdout,stderr=stderr,env=environment,preexec_fn=constrain)
            receipt['subprocess_started'] += 1
            receipt.update(nested_terminal_unknown=True,nested_tree_state='controls_not_observed')
            try:
                code = process.wait(timeout=180); receipt['subprocess_completed'] += 1
            except subprocess.TimeoutExpired:
                receipt['wall_timeout_observed'] = True
                raise TimeoutError('qualification child wall limit exceeded')
        receipt['exit_code'] = code
        after, _ = identities(receipt); receipt['source_after'] = after
        receipt['sources_unchanged'] = after == before and bounded_read(ROOT/'ADAPTER_QUALIFICATION_PROTOCOL_V1.json',1048576,receipt)==protocol_data
        if not receipt['sources_unchanged']: raise RuntimeError('qualified source changed')
        controls = json.loads(bounded_read(output/'CONTROLS.json',16777216,receipt))
        nested = controls.get('nested_terminal_unknown')
        events = controls.get('operator_CLI_lifecycle')
        if type(nested) is not bool or type(events) is not list:
            raise ValueError('nested operator terminal accounting missing')
        if any(type(e.get('nested_terminal_unknown')) is not bool for e in events):
            raise ValueError('nested operator terminal flag invalid')
        if nested != any(e['nested_terminal_unknown'] for e in events):
            raise ValueError('nested operator terminal flags disagree')
        if controls['counts']['operator_CLI_attempted'] != len(events):
            raise ValueError('nested operator attempt accounting mismatch')
        receipt.update(nested_terminal_unknown=nested,
                       nested_tree_state='reported_unknown' if nested else 'reported_reconciled',
                       operator_CLI_lifecycle=events)
        receipt['counts'] = controls['counts']; receipt['control_status'] = controls['status']
        receipt['status'] = 'passed' if code == 0 and controls['status'] == 'passed' and not nested else 'failed'
    except BaseException as error:
        receipt.update(status='failed',error_type=type(error).__name__,error=str(error))
    finally:
        if helper is not None: helper.cleanup_child(process,receipt)
        else: receipt.update(cleanup_attempted=False,terminal_unknown=False,child_handle_available=False)
        if 'source_after' not in receipt:
            try:
                after, _ = identities(receipt); receipt['source_after'] = after
                receipt['sources_unchanged'] = receipt.get('source_before') == after
            except BaseException as error:
                receipt.update(sources_unchanged=False, source_after_error=type(error).__name__)
            if not receipt['sources_unchanged']: receipt['status'] = 'failed'
        child_end = time.monotonic()
        tree_unknown = receipt['terminal_unknown'] or receipt['nested_terminal_unknown']
        if tree_unknown: receipt['status'] = 'failed'
        child1, self1 = resource.getrusage(resource.RUSAGE_CHILDREN), resource.getrusage(resource.RUSAGE_SELF)
        observed={'cpu_user_seconds':child1.ru_utime-child0.ru_utime,
                  'cpu_system_seconds':child1.ru_stime-child0.ru_stime,'peak_rss_kib':child1.ru_maxrss}
        receipt['whole_child_cost'] = {'wall_seconds':None if child_start is None else child_end-child_start,
            'cpu_user_seconds':None if tree_unknown else observed['cpu_user_seconds'],
            'cpu_system_seconds':None if tree_unknown else observed['cpu_system_seconds'],
            'peak_rss_kib':None if tree_unknown else observed['peak_rss_kib'],
            'complete_child_cost_available':not tree_unknown,'observed_reaped_child_usage':observed,
            'scope':'entire controls tree only when direct child and all nested operator children are reconciled; otherwise totals null'}
        receipt['operator_main_cost'] = {'wall_seconds':time.monotonic()-start,'cpu_user_seconds':self1.ru_utime-self0.ru_utime,
            'cpu_system_seconds':self1.ru_stime-self0.ru_stime,'scope':'operator main excluding own interpreter startup; child CPU excluded'}
        inventory(output,receipt)
        save_receipt(output,receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if receipt['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
