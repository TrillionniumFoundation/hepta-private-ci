"""One source-audited direct child; all evidence work before cost snapshot."""
import time
ENTRY_WALL = time.monotonic()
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
import zipfile

def need(ok, message):
    if not ok: raise ValueError(message)

def pin(path):
    path = Path(path); b = path.read_bytes()
    return {'path': str(path), 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def read(path): return json.loads(Path(path).read_bytes())

def finite(x): return type(x) in (int, float) and math.isfinite(x) and x >= 0

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--protocol', required=True); parser.add_argument('--protocol-sha256', required=True)
    args = parser.parse_args(); raw = Path(args.protocol).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == args.protocol_sha256, 'frozen protocol identity')
    p = json.loads(raw)
    need(p['status'] == 'FROZEN_AFTER_REVIEW' and sys.flags.optimize == 0, 'ordinary reviewed owner')
    need(p['budget'] == {'child_CPU': 10, 'child_wall': 20, 'combined_CPU': 15, 'owner_wall': 30, 'cleanup_wall': 3}, 'fixed whole-run budget')
    need(pin(p['source']['path']) == p['source'] and pin(Path(__file__)) == p['owner_source'], 'full scientific/owner source')
    science = Path(p['output']); out = Path(p['owner_output'])
    need(not science.exists(), 'scientific outputs absent before sole attempt'); out.mkdir(parents=True, exist_ok=False)
    before = resource.getrusage(resource.RUSAGE_CHILDREN); child = None; launched = None
    receipt = {'schema': 'hepta.fixed-continuation-cover.owner.v1', 'protocol_sha256': args.protocol_sha256,
        'source': p['source'], 'owner_source': p['owner_source'], 'launch_attempts': 0, 'automatic_retries': 0,
        'scope': 'One fixed source-audited Python child, no arbitrary-descendant containment proof, no procfs.'}
    try:
        env = dict(os.environ); env['PYTHONDONTWRITEBYTECODE'] = '1'; env['PYTHONHASHSEED'] = '0'
        with (out/'STDOUT.raw').open('xb') as stdout, (out/'STDERR.raw').open('xb') as stderr:
            receipt['launch_attempts'] = 1; launched = time.monotonic()
            child = subprocess.Popen([sys.executable, '-B', p['source']['path'], '--protocol', args.protocol,
                '--protocol-sha256', args.protocol_sha256], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=Path(args.protocol).parent, env=env, start_new_session=True)
            child.wait(timeout=max(.001, min(20.0, 30-(time.monotonic()-ENTRY_WALL))))
    except BaseException as e:
        receipt['execution_error'] = {'type': type(e).__name__, 'message': str(e)}
    finally:
        if child is not None and child.poll() is None:
            try:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait(timeout=3)
            except BaseException as e:
                receipt['cleanup_error'] = {'type': type(e).__name__, 'message': str(e)}
    reaped = child is not None and child.poll() is not None
    launched_wall = time.monotonic()-launched if reaped and launched is not None else None
    checks = {}
    try:
        r = read(science/'RESULT.json'); c = read(science/'CHILD_COST.json'); claim = read(science/'CLAIM.json')
        checks['fixed_success_status'] = r['status'] == c['status'] == 'COMPLETE_EXACT_NESTED_COVER_DIAGNOSTIC'
        checks['source_protocol'] = r['source'] == p['source'] == claim['source'] and r['protocol_sha256'] == claim['protocol_sha256'] == args.protocol_sha256
        checks['work_counters'] = r['work'] == c['work'] and {k: r['work'][k] for k in p['expected_counts']} == p['expected_counts']
        checks['finite_child_receipt_cost'] = all(finite(c[k]) for k in ('CPU_seconds_before_final_receipt', 'wall_seconds_since_module_entry'))
        expected = {'RESULT.json', 'CHILD_COST.json', 'CLAIM.json'}
        need(len(r['worlds']) == 16, 'all16 complete world records')
        states = mstates = 0
        for w in r['worlds']:
            path = Path(w['vector_file']['path']); need(path.parent == science and path.name == w['world']+'.COVER_PRIVATE.json.gz', 'owned complete vector path')
            need(not path.is_symlink() and pin(path) == w['vector_file'], 'whole vector bytes')
            expected.add(path.name); v = json.loads(gzip.decompress(path.read_bytes())); n = w['states']
            need(v['world'] == w['world'] and v['states'] == n and v['model_sha256'] == p['model_sha256'], 'complete world/model/extent')
            for name in ('terminal_winners', 'continuation_winners', 'KEEP_actions', 'restricted_oracle_argmax',
                         'restricted_oracle_values', 'free_stopping_upper_gaps', 'additional_continuation_choice_gaps',
                         'score_terminal_calibration_offsets'):
                need(len(v[name]) == n, 'all saved vector extents')
            need(v['all_floor_unattainable_states_in_this_cover'] == w['floor_unattainable_states']
                 and len(v['fixed_M']) == w['M_count'], 'same target domain')
            states += n; mstates += len(v['fixed_M'])
        checks['complete_world_vectors'] = states == 8688 and mstates == 134
        files = list(science.iterdir())
        checks['all19_regular_files_exact'] = len(files) == 19 and {f.name for f in files} == expected and all(f.is_file() and not f.is_symlink() for f in files)
        checks['scope_bound'] = (r['all_seen_data'] is True and r['fixed_continuation_cover_is_relaxation_of_actual_common_shift_only_if_rank_preserved'] is True
            and all(r[k] is False for k in ('shared_weight_realizability_proved', 'actual_checkpoint_created', 'frozen_six_arm_training_protocol_changed', 'general_NDU_or_market_law_proved')))
        receipt['result'] = pin(science/'RESULT.json'); receipt['child_cost'] = pin(science/'CHILD_COST.json')
        receipt['work'] = r['work']
    except BaseException as e:
        checks['complete_evidence'] = False; receipt['evidence_error'] = {'type': type(e).__name__, 'message': str(e)}
    try:
        checks['sources_still_bound'] = pin(p['source']['path']) == p['source'] and pin(p['owner_source']['path']) == p['owner_source']
        inputs = [p[k] for k in ('model_archive', 'stored_oracle', 'stored_floor', 'prior_value_result', 'method')]+p['world_archives']+p['keep_values']
        checks['all_primary_inputs_still_bound'] = all(pin(i['path']) == i for i in inputs)
        if reaped and science.exists():
            manifest = [pin(f) for f in sorted(science.iterdir()) if f.is_file() and not f.is_symlink()]
            (out/'RETAINED_MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
            archive = out/'SCIENTIFIC_OUTPUTS_PRIVATE.zip'
            with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for f in sorted(science.iterdir()):
                    need(f.is_file() and not f.is_symlink(), 'only original owned regular files'); z.write(f,f.name)
            receipt['retained_archive'] = pin(archive); checks['bounded_archive'] = archive.stat().st_size <= 32*1024*1024
        else: checks['bounded_archive'] = False
    except BaseException as e:
        checks['retained'] = False; receipt['retention_error'] = {'type': type(e).__name__, 'message': str(e)}
    checks['direct_child_cleanly_reaped'] = reaped and child.returncode == 0 and 'execution_error' not in receipt and 'cleanup_error' not in receipt
    after = resource.getrusage(resource.RUSAGE_CHILDREN); own = resource.getrusage(resource.RUSAGE_SELF)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    owner_cpu = own.ru_utime+own.ru_stime; wall = time.monotonic()-ENTRY_WALL
    checks['complete_budget'] = (all(finite(x) for x in (child_cpu, owner_cpu, wall, launched_wall))
        and child_cpu <= 10 and child_cpu+owner_cpu <= 15 and wall <= 30 and launched_wall <= 20)
    receipt.update(status='COMPLETE_WITHIN_BUDGET' if all(checks.values()) else 'FAILED_RETAINED', checks=checks,
        child_CPU_seconds=child_cpu, owner_CPU_seconds=owner_cpu, combined_CPU_seconds=child_cpu+owner_cpu,
        owner_wall_seconds=wall, child_launch_to_reap_wall_seconds=launched_wall,
        child_reaped=reaped, child_exit=child.returncode if child else None, cost_partial_if_child_not_reaped=not reaped,
        snapshot_exclusions=['Final small receipt serialize/write/readback/print/exit. No post-child asynchronous watchdog; wall is an acceptance gate.'])
    final=(json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (out/'EXTERNAL_COST.json').open('xb') as h: h.write(final)
    need((out/'EXTERNAL_COST.json').read_bytes() == final,'receipt readback')
    print(final.decode(), end='', flush=True)
    return 0 if receipt['status'] == 'COMPLETE_WITHIN_BUDGET' else 1

if __name__ == '__main__': sys.exit(main())
