"""One pinned stored-word summary; explicit source-audited direct-child scope."""
import time
ENTRY_WALL = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import traceback
import zipfile


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, 'final receipt complete readback')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args()
    need(sys.flags.optimize == 0, 'ordinary Python; no optimization mode')
    path = Path(args.protocol); raw = path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'frozen protocol identity')
    p = json.loads(raw); root = path.parent
    need(p['status'] == 'FROZEN_AFTER_PARENT_REVIEW' and p['scientific_executions_started'] == 0, 'one approved fixed execution')
    need(p['budgets'] == {'child_CPU_seconds': 3, 'child_wall_seconds': 10,
        'combined_CPU_seconds': 5, 'owner_wall_seconds': 15,
        'emergency_owner_watchdog_seconds': 20, 'cleanup_seconds': 3}, 'unchanged budget')
    need(p['owner_contract'] == 'PINNED_SOURCE_AUDITED_SINGLE_WAITED_CHILD_NOT_ARBITRARY_DESCENDANT_CONTAINMENT', 'honest process scope')
    out = Path(p['owner_output']); out.mkdir(parents=True, exist_ok=False)
    science = Path(p['output'])
    receipt = {'schema': 'hepta.act.stored-margin-owner.v1', 'protocol_sha256': args.protocol_sha256,
        'source': pin(Path(__file__)), 'child_creation_attempts': 0, 'confirmed_child_launches': 0,
        'automatic_retries': 0, 'procfs_enumeration_used': False,
        'arbitrary_descendant_runtime_completeness_proved': False,
        'owner_contract': p['owner_contract'], 'production_eligible': False}
    process = None; launched_at = None; reaped_at = None; checks = {}
    reserve = out/'FAILURE_RECEIPT_RESERVE.bin'; reserve_created = False
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    def expired(signum, frame):
        raise TimeoutError('20wall emergency owner watchdog; successful acceptance remains 15wall')
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 20-(time.monotonic()-ENTRY_WALL)))
    try:
        # This is a separately authorized infrastructure recovery. The original
        # failed attempt and its unknown full CPU cost are never rewritten.
        recovery = p['recovery_evidence']
        need(pin(Path(recovery['path'])) == {k: recovery[k] for k in ('bytes', 'sha256')}, 'original failed attempt evidence')
        archive = p['original_failure_archive']
        need(pin(Path(archive['path'])) == {k: archive[k] for k in ('bytes', 'sha256')}, 'complete original failed attempt archive')
        storage = p['storage_preflight']
        need(storage['minimum_available_bytes'] == 2*1024**3 and storage['reserve_bytes'] == 1024**2,
            'fixed work-volume capacity and failure-receipt reserve')
        reference = Path(storage['reference_path']).resolve()
        resolved = out.resolve()
        need(out.parent.resolve() == science.parent.resolve() == root.resolve()
            and resolved.is_relative_to(reference), 'all new outputs on specified work-volume tree')
        actual_device = out.stat().st_dev
        need(actual_device == reference.stat().st_dev == storage['observed_st_dev'], 'actual st_dev equals frozen work disk')
        stat = os.statvfs(resolved); available = stat.f_bavail*stat.f_frsize
        need(available >= 2*1024**3, 'at least2GiB actual available work-disk capacity before child')
        payload = bytes([165])*(1024**2)
        with reserve.open('xb') as stream:
            reserve_created = True
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        need(reserve.read_bytes() == payload and reserve.stat().st_blocks*512 >= 1024**2,
            'complete allocated1MiB regular-file receipt reserve')
        stat = os.statvfs(resolved); after_reserve = stat.f_bavail*stat.f_frsize
        need(after_reserve >= 2*1024**3, 'at least2GiB capacity remains after reserve')
        receipt['storage_preflight'] = {'resolved_owner_output': str(resolved), 'reference_path': str(reference),
            'actual_st_dev': actual_device, 'available_bytes_before_reserve': available,
            'available_bytes_after_reserve': after_reserve, 'reserved_bytes': 1024**2,
            'reserve_sha256': pin(reserve)['sha256'], 'global_space_exhaustion_impossible_claimed': False}
        receipt['prior_failed_attempt'] = recovery
        need(not science.exists(), 'new output; no rerun')
        for name, expected in p['source_pins'].items():
            need(pin(root/name) == expected, 'complete source binding:'+name)
        for name, spec in p['inputs'].items():
            need(pin(Path(spec['path'])) == {k: spec[k] for k in ('bytes', 'sha256')}, 'complete input binding:'+name)
        need(pin(Path(__file__)) == p['source_pins']['run_once.py'], 'actual owner binding')
        env = dict(os.environ)
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
            need(time.monotonic()-ENTRY_WALL < 15, 'prevalidation inside acceptance wall budget')
            receipt['child_creation_attempts'] = 1
            launched_at = time.monotonic()
            process = subprocess.Popen([sys.executable, '-B', str(root/'summarize.py'),
                '--protocol', str(path), '--protocol-sha256', args.protocol_sha256],
                env=env, cwd=out, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=True)
            receipt['confirmed_child_launches'] = 1
            process.wait(timeout=min(10, max(.001, 15-(time.monotonic()-ENTRY_WALL))))
            reaped_at = time.monotonic()
        need(process.returncode == 0 and not (science/'FAILURE.json').exists(), 'complete clean scientific child')
        result = json.loads((science/'RESULT.json').read_bytes())
        cost = json.loads((science/'CHILD_COMPLETE_COST.json').read_bytes())
        checks['result_and_cost_complete_status'] = (result['status'] == cost['status'] == 'COMPLETE_STORED_WORD_DESCRIPTION')
        checks['source_protocol_identity'] = (result['source'] == cost['source'] == p['source_pins']['summarize.py']
            and result['protocol_sha256'] == cost['protocol_sha256'] == args.protocol_sha256)
        checks['complete_fixed_counts'] = result['counts'] == cost['counts'] == p['expected_counts']
        checks['child_cost_result_identity'] = cost['result'] == pin(science/'RESULT.json')
        checks['finite_recorded_costs'] = all(finite(value) for value in (
            result['whole_child_CPU_before_result'], result['wall_since_entry_before_result'],
            cost['whole_child_CPU_before_receipt'], cost['wall_since_entry_before_receipt']))
        checks['all210_private_identity'] = result['all210_private_rows'] == pin(science/'ALL210_MARGIN_ROWS_PRIVATE.json')
        checks['all84_rule_private_identity'] = result['v8_raw_private_rows'] == pin(science/'V8_RAW_RULE_ROWS_PRIVATE.json')
        checks['public_complete_fixed_variant_set'] = list(result['aggregate']) == sorted(p['variants'])
        checks['exact_margin_identity'] = all(result['aggregate'][name][group]['all_exact_margin_identities']
            for name in p['variants'] for group in ('TRAIN', 'OLD_HISTORICAL', 'ALL_SEEN'))
        checks['qualified_and_explicit_profiles_present'] = set(result['v8_ideal_source_rule']['profiles']) == {'EXPLICIT_NUMPY_RAW', 'QUALIFIED_TORCH_RAW'}
        checks['research_scope_preserved'] = result['production_eligible'] is False and result['all_rows_previously_consumed'] is True
        receipt['result'] = pin(science/'RESULT.json')
        receipt['child_complete_cost'] = pin(science/'CHILD_COMPLETE_COST.json')
        receipt['counts'] = result['counts']
    except BaseException as error:
        receipt['exception'] = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    finally:
        # No global process enumeration or signals to pre-existing children.
        # Only the one process group created above may be stopped.
        if process is not None and process.poll() is None:
            try:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=3)
                reaped_at = time.monotonic()
            except BaseException as error:
                receipt['cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
    try:
        # Archive all partial or complete child evidence before the cost snapshot.
        members = []
        if science.is_dir():
            for f in sorted(science.iterdir()):
                need(f.is_file() and not f.is_symlink(), 'regular scientific output only')
                members.append({'name': f.name, **pin(f)})
        write(out/'SCIENTIFIC_OUTPUTS.json', {'files': members})
        archive = out/'RETAINED_SCIENTIFIC_OUTPUTS.zip'
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            for entry in members:
                target.write(science/entry['name'], entry['name'])
        receipt['retained_output_archive'] = pin(archive)
        receipt['scientific_output_manifest'] = pin(out/'SCIENTIFIC_OUTPUTS.json')
        checks['complete_scientific_file_set'] = {m['name'] for m in members} == {
            'ALL210_MARGIN_ROWS_PRIVATE.json', 'V8_RAW_RULE_ROWS_PRIVATE.json', 'RESULT.json', 'CHILD_COMPLETE_COST.json'}
        checks['source_still_bound'] = all(pin(root/name) == expected for name, expected in p['source_pins'].items())
        checks['inputs_unchanged'] = all(pin(Path(s['path'])) == {k: s[k] for k in ('bytes', 'sha256')} for s in p['inputs'].values())
    except BaseException as error:
        receipt['postvalidation_error'] = {'type': type(error).__name__, 'message': str(error)}
        checks['postvalidation_complete'] = False
    reaped = process is not None and process.poll() is not None
    checks['clean_child_exit'] = (reaped and process.returncode == 0 and receipt['confirmed_child_launches'] == 1
        and not any(key in receipt for key in ('exception', 'cleanup_error', 'postvalidation_error'))
        and not (science/'FAILURE.json').exists())
    checks['has_nonempty_evidence_checks'] = 'complete_fixed_counts' in checks
    # Keep the1MiB allocation through all potentially large artifact work.
    # Release only this owner's reserve immediately before the final cost
    # snapshot and small failure/success receipt. Never delete science evidence.
    if reserve_created:
        try:
            reserve.unlink()
            receipt['failure_receipt_reserve_released'] = True
        except BaseException as error:
            receipt['reserve_release_error'] = {'type': type(error).__name__, 'message': str(error)}
            checks['reserve_release'] = False
    checks['capacity_preflight_and_reserve_complete'] = ('storage_preflight' in receipt
        and receipt.get('failure_receipt_reserve_released') is True)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    own = resource.getrusage(resource.RUSAGE_SELF)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    owner_cpu = own.ru_utime+own.ru_stime
    child_wall = reaped_at-launched_at if reaped_at is not None and launched_at is not None else None
    wall = time.monotonic()-ENTRY_WALL
    checks['complete_budget'] = (reaped and all(finite(x) for x in (child_cpu, owner_cpu, wall, child_wall))
        and child_cpu <= 3 and child_wall <= 10 and child_cpu+owner_cpu <= 5 and wall <= 15)
    signal.setitimer(signal.ITIMER_REAL, 0)
    receipt.update(status='COMPLETE_WITHIN_BUDGET' if all(checks.values()) else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED',
        checks=checks, complete_waited_child_CPU_seconds=child_cpu, full_owner_CPU_seconds=owner_cpu,
        combined_CPU_seconds=child_cpu+owner_cpu, wall_seconds_since_module_entry=wall,
        direct_child_launch_to_reap_wall_seconds=child_wall, child_reaped=reaped,
        child_exit_code=process.returncode if process is not None else None,
        costs_partial_if_child_not_reaped=not reaped,
        cost_scope='Whole waited direct child and full owner CPU/wall through work-disk capacity checks, allocated reserve, validation, output archive, hashes and reserve release; excludes only final small receipt serialization/readback/print and interpreter exit. Emergency watchdog20 is not acceptance15. No unknown-descendant runtime proof. Prior ENOSPC attempt cost remains unknown and separate.')
    write(out/'EXTERNAL_COST.json', receipt)
    print(json.dumps({'status': receipt['status'], 'combined_CPU_seconds': child_cpu+owner_cpu,
        'owner_wall_seconds': wall, 'result': receipt.get('result')}, sort_keys=True), flush=True)
    return 0 if receipt['status'] == 'COMPLETE_WITHIN_BUDGET' else 1


if __name__ == '__main__':
    sys.exit(main())
