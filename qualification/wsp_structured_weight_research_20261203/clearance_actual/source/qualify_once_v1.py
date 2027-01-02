"""One bounded, create-only qualification of two frozen graph-derived strict requests.

This local evidence owner is not the authenticated Runtime owner. The shipping
semantic checker is replayed with explicitly assumed outer preconditions.
No deployment, active pointer, broker connection, repeat dispatch, or model
selection occurs. Preserve UNKNOWN if a launched process cannot be reaped.
"""
import argparse
import copy
import ctypes
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': sha(raw)}


def process_cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def children_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def owned_children():
    raw = Path('/proc/self/task/{}/children'.format(os.getpid())).read_text()
    return [int(x) for x in raw.split()]


def save(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(path)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--native', required=True)
    parser.add_argument('--checker', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    protocol_path = Path(args.protocol).resolve()
    base = protocol_path.parent
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    result = {'schema': 'hepta.wsp.clearance-actual-two-world-qualification.v1', 'status': 'STARTED',
              'automatic_retry': False, 'live_pointer_changed': False, 'production_eligible': False,
              'full_runtime_auth_or_seccomp_executed': False, 'shipping_durable_store_executed': False,
              'new_training_steps': 0, 'new_worlds': 0, 'native_dispatches': [], 'owner_semantic_replays': [],
              'worlds': [], 'cost_partial': False, 'cleanup_incomplete': False,
              'unconfirmed_call_must_not_claim_rollback': True}
    isolated = False
    launched_own_child = False
    child_cpu_at_start = children_cpu()
    protocol = None
    reserve = output/'evidence.reserve'

    def event(name, **data):
        with (output/'JOURNAL.jsonl').open('ab') as log:
            log.write(encode({'event': name, 'since_main_seconds': time.monotonic()-started, **data}))
            log.flush()
            os.fsync(log.fileno())

    def totals():
        own = process_cpu()
        child = children_cpu()-child_cpu_at_start
        return {'whole_owner_cpu_seconds': own, 'complete_waited_children_cpu_seconds': child,
                'combined_cpu_seconds': own+child, 'main_wall_seconds': time.monotonic()-started}

    def aggregate_gate():
        t = totals()
        need(all(math.isfinite(x) and x >= 0 for x in t.values()), 'finite complete cost')
        limits = protocol['budget']
        need(t['whole_owner_cpu_seconds'] <= limits['owner_cpu_acceptance_seconds'], 'owner CPU acceptance bound')
        need(t['combined_cpu_seconds'] <= limits['combined_cpu_acceptance_seconds'], 'complete combined CPU acceptance bound')
        need(t['main_wall_seconds'] <= limits['main_wall_acceptance_seconds'], 'complete owner wall acceptance bound')

    def stop_and_reap_adopted():
        # This gate is never entered before initial child isolation and an owned
        # launch. A pre-existing child cannot be killed on an admission failure.
        if not (isolated and launched_own_child):
            return [], []
        seen = set()
        deadline = time.monotonic()+5
        while time.monotonic() < deadline:
            children = owned_children()
            if not children:
                break
            for pid in children:
                seen.add(pid)
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    pass
            if owned_children():
                time.sleep(0.005)
        return sorted(seen), owned_children()

    def invoke(label, argv, input_path, cpu_limit, wall_limit, kind):
        nonlocal launched_own_child
        aggregate_gate()
        need(not owned_children(), 'no unaccounted child before dispatch')
        remaining = protocol['budget']['combined_cpu_acceptance_seconds']-totals()['combined_cpu_seconds']
        need(remaining >= cpu_limit, 'enough registered CPU envelope before dispatch')
        stdout_path, stderr_path = output/(label+'.stdout'), output/(label+'.stderr')
        record = {'label': label, 'kind': kind, 'argv': argv,
                  'stdin': None if input_path is None else {'path': str(input_path), **pin(input_path)},
                  'child_cpu_limit_seconds': cpu_limit, 'child_wall_limit_seconds': wall_limit,
                  'child_reaped': False, 'cost_partial': False, 'cleanup_incomplete': False}
        collection = result['native_dispatches'] if kind.startswith('native') else result['owner_semantic_replays']
        collection.append(record)
        event('DISPATCH_INTENT', record=record)
        launched_at = time.monotonic()
        usage_before = children_cpu()
        proc = None
        timed_out = False
        launch_error = None
        child_input = None
        try:
            def preexec():
                resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
                resource.setrlimit(resource.RLIMIT_AS, (768*1024*1024, 768*1024*1024))
                resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024*1024, 16*1024*1024))
                resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            child_input = None if input_path is None else input_path.open('rb')
            with stdout_path.open('xb') as out, stderr_path.open('xb') as err:
                proc = subprocess.Popen(argv, stdin=child_input or subprocess.DEVNULL, stdout=out, stderr=err,
                                        start_new_session=True, preexec_fn=preexec, close_fds=True,
                                        env={**os.environ, 'OMP_NUM_THREADS':'1', 'OPENBLAS_NUM_THREADS':'1',
                                             'MKL_NUM_THREADS':'1', 'RAYON_NUM_THREADS':'1', 'CUDA_VISIBLE_DEVICES':'',
                                             'HIP_VISIBLE_DEVICES':'', 'ROCR_VISIBLE_DEVICES':'',
                                             'PYTHONDONTWRITEBYTECODE':'1'})
                launched_own_child = True
                record['pid'] = proc.pid
                event('OWNED_PROCESS_STARTED', label=label, pid=proc.pid)
                try:
                    proc.communicate(timeout=max(0.001, wall_limit-(time.monotonic()-launched_at)))
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    try:
                        proc.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        record['cleanup_incomplete'] = True
                        record['cost_partial'] = True
                record['child_reaped'] = proc.returncode is not None
                record['exit_code'] = proc.returncode
        except Exception as error:
            launch_error = repr(error)
            if proc is not None:
                if proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        proc.communicate(timeout=5)
                    except subprocess.TimeoutExpired:
                        record['cleanup_incomplete'] = True
                        record['cost_partial'] = True
                record['child_reaped'] = proc.returncode is not None
                record['exit_code'] = proc.returncode
        finally:
            if child_input is not None:
                child_input.close()
            adopted, survivors = stop_and_reap_adopted()
            record.update(timed_out=timed_out, launch_error=launch_error, adopted_children=adopted,
                          survivors=survivors, complete_child_wall_seconds=time.monotonic()-launched_at,
                          complete_waited_child_cpu_seconds=children_cpu()-usage_before)
            if survivors or not record['child_reaped']:
                record['cleanup_incomplete'] = True
                record['cost_partial'] = True
            for name, path in [('stdout', stdout_path), ('stderr', stderr_path)]:
                if path.exists():
                    record[name] = {'path': path.name, **pin(path)}
            result['cost_partial'] |= record['cost_partial']
            result['cleanup_incomplete'] |= record['cleanup_incomplete']
            event('PROCESS_OBSERVED', record=record)
        need(launch_error is None and not timed_out and record['child_reaped'] and not record['cleanup_incomplete'] and not adopted,
             'dispatch failed/unconfirmed; no automatic retry or unobserved rollback: '+label)
        need(record['complete_child_wall_seconds'] <= wall_limit and record['complete_waited_child_cpu_seconds'] <= cpu_limit, 'complete per-child acceptance bound')
        aggregate_gate()
        return stdout_path, stderr_path, record

    try:
        need(not owned_children(), 'fresh isolated owner initially has no children')
        need(ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0, 'subreaper admission')
        isolated = True
        protocol_raw = protocol_path.read_bytes()
        need(sha(protocol_raw) == args.protocol_sha256, 'frozen protocol identity')
        protocol = json.loads(protocol_raw)
        need(protocol['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW', 'scientific execution requires reviewed frozen protocol')
        python = {'realpath':os.path.realpath(sys.executable), 'version':sys.version,
                  'sha256':sha(Path(sys.executable).read_bytes())}
        need(python == protocol['python_identity'], 'qualified independent reference interpreter')
        result['python_identity'] = python
        need(pin(Path(__file__)) == protocol['sources']['qualify_once_v1.py'], 'owner source')
        for name, expected in protocol['sources'].items():
            need(pin(base/name) == expected, 'whole frozen source: '+name)
        result['volumes'] = []
        for role, path in [('inputs',base/'inputs'),('evidence_output',output)]:
            stat = os.statvfs(path)
            free = stat.f_bavail*stat.f_frsize
            result['volumes'].append({'role':role,'path':str(path),'device':path.stat().st_dev,'free_bytes':free})
            need(free>=protocol['budget']['minimum_volume_free_bytes'],'insufficient actual-volume evidence headroom')
        reserve_data = hashlib.shake_256(b'hepta.strict-actual.receipt-reserve.v1').digest(protocol['budget']['receipt_reserve_bytes'])
        need(sha(reserve_data)==protocol['budget']['receipt_reserve_sha256'],'registered reserve bytes')
        with reserve.open('xb') as file:
            os.posix_fallocate(file.fileno(),0,len(reserve_data))
            need(file.write(reserve_data)==len(reserve_data),'complete physical reserve write')
            file.flush(); os.fsync(file.fileno())
        need(reserve.read_bytes()==reserve_data and reserve.stat().st_blocks*512>=len(reserve_data),'reserve full readback/physical allocation')
        result['receipt_reserve']={'bytes':len(reserve_data),'sha256':sha(reserve_data),'allocated_bytes':reserve.stat().st_blocks*512,'fsync_and_readback_verified':True}
        actual_inputs = {str(p.relative_to(base/'inputs')):pin(p) for p in sorted((base/'inputs').rglob('*')) if p.is_file()}
        need(actual_inputs == protocol['inputs'], 'complete frozen input set')
        need(pin(Path(args.native)) == protocol['native_binary'] and pin(Path(args.checker)) == protocol['checker_binary'], 'qualified ELF identities')
        need(protocol['world_order'] == ['IID_000', 'IID_001'] and protocol['native_strict_calls'] == 2, 'fixed two-world experiment')
        # Owner acceptance remains20; hard25 admits the original25-CPU child.
        resource.setrlimit(resource.RLIMIT_CPU, (22, 25))
        resource.setrlimit(resource.RLIMIT_AS, (2*1024**3, 2*1024**3))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        spec = importlib.util.spec_from_file_location('frozen_reference', base/'reference_strict_v1.py')
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        helper = reference.load_helpers(base/'legacy_helpers_v1.py', protocol['sources']['legacy_helpers_v1.py']['sha256'])
        rn = helper.load_reader(base/'inputs/q147_catalogue_reader.py')
        save(output/'CLAIM.json', encode({'protocol_sha256':args.protocol_sha256, 'sources':protocol['sources'], 'native_binary':protocol['native_binary'], 'checker_binary':protocol['checker_binary'],
             'old_evidence_is_same_parameter_recovery_not_lost_original_receipt': True,
             'scientific_calls_dispatched_so_far':0, 'no_production_owner_or_auth_claim':True}))
        event('FROZEN_INPUTS_ADMITTED', protocol_sha256=args.protocol_sha256)
        first_path = base/'inputs/IID_000/REQUEST.private.json'
        first = helper.parse(first_path.read_bytes())
        # Six registered refusals, statically before hidden/head/DP/QR. The
        # feature corruption still performs typed model/norm admission first.
        controls = []
        item = copy.deepcopy(first); item['gate']['require_all_states_nondecreasing'] = False
        controls.append(('floor_disabled',item,'strict operation requires the complete all-state floor'))
        item = copy.deepcopy(first); item['objective_profile'] = 'unregistered-normalized-objective'
        controls.append(('objective_substitution',item,'strict operation requires the exact objective'))
        item = copy.deepcopy(first); item['planning_profile'] = 'zero-charge-column.fixed-B49.original-anchor-Q147-delta.v1'
        controls.append(('planning_profile_substitution',item,'strict operation requires the exact objective'))
        item = copy.deepcopy(first); item['goal_profile'] = 'caller-chosen-positive-target'
        controls.append(('goal_profile_substitution',item,'strict operation requires the exact objective'))
        item = copy.deepcopy(first); item['summary'] = {}
        controls.append(('caller_teacher_injection',item,'unknown field'))
        item = copy.deepcopy(first); text = item['gate']['feature_f64_le_hex']; item['gate']['feature_f64_le_hex'] = ('1' if text[0]!='1' else '2')+text[1:]
        controls.append(('captured_feature_word_corrupted',item,'complete SHA-256 binding mismatch'))
        need([name for name,_,_ in controls]==protocol['native_preflight_controls'],'registered native refusals')
        for name,request,expected in controls:
            path=output/('control_native_'+name+'.request.private.json')
            save(path,encode(request))
            stdout,stderr,call=invoke('control_native_'+name,[args.native],path,2,10,'native_preflight_refusal')
            r=helper.parse(stdout.read_bytes())
            need(call['exit_code']==2 and r['schema']=='hepta.weight.native-owner-rejection.v1' and expected in r['error'],'normal registered admission refusal: '+name)
            need(r['accepted'] is False and r['source_modified'] is False and r['production_eligible'] is False,'preflight refusal scope')
            call['registered_pre_qr_nn_dp_refusal_verified']=True
        reports={}
        for world in protocol['world_order']:
            directory=base/'inputs'/world
            request_path=directory/'REQUEST.private.json'
            stdout,stderr,call=invoke(world+'_native',[args.native],request_path,25,45,'native_strict_scientific')
            need(call['exit_code']==0,'fixed strict native call did not produce a confirmed result: '+world)
            reports[world]=helper.parse(stdout.read_bytes())
            outcome=reference.verify_world(directory,stdout.read_bytes(),rn,helper,output)
            call['verified_native_report_and_independent_reference']=True
            result['worlds'].append(outcome)
            aggregate_gate()
            check_out,check_err,check_call=invoke(world+'_owner_replay',[args.checker,str(request_path),str(stdout)],None,3,10,'owner_semantic_good')
            checked=helper.parse(check_out.read_bytes())
            need(check_call['exit_code']==0 and checked['status']==outcome['status'],'shipping strict semantic replay')
            need(checked['captured_request_sha256']==sha(request_path.read_bytes()) and checked['final_checkpoint_sha256']==reports[world]['final_sha256'],'owner original capture/final artifact joins')
            for flag in ['authentication_or_seccomp_executed','durable_owner_storage_executed','full_runtime_build_claimed','source_law_or_summary_derivation_proved','synthetic_worker_frame_manufactured']:
                need(checked[flag] is False,'honest pure-owner replay scope')
            need(checked['limits_are_test_fixtures'] is True and checked['new_nn_calls']==checked['new_dp_calls']==checked['new_qr_calls']==0,'owner replay does not repeat science')
            outcome['shipping_semantic_replay_passed']=True
        original_report=reports['IID_000']
        owner_controls=[]
        def report_control(name,change,expected):
            report=copy.deepcopy(original_report);change(report)
            owner_controls.append((name,first,report,expected))
        def request_control(name,change,expected):
            request=copy.deepcopy(first);change(request)
            owner_controls.append((name,request,original_report,expected))
        report_control('semantic_scope_forged',lambda r:r.__setitem__('semantic_law_verified',True),'strict scope exceeded: semantic_law_verified')
        report_control('general_ndu_scope_forged',lambda r:r.__setitem__('NDU_general_verified',True),'strict scope exceeded: NDU_general_verified')
        report_control('goal_profile_substituted',lambda r:r.__setitem__('goal_profile','caller-chosen-positive-target'),'strict operation identity differs')
        report_control('safe_mask_empty',lambda r:r['goal']['safe_masks'].__setitem__(0,0),'strict fixed-B cover, safe subset or KEEP witness differs')
        report_control('required_action_array_truncated',lambda r:r['goal']['required_actions'].pop(),'strict complete array extent differs: required_actions')
        report_control('terminal_winner_nonterminal',lambda r:r['goal']['terminal_winners'].__setitem__(0,1),'strict terminal first-index winner differs')
        report_control('stored_delta_gate_disabled',lambda r:r.__setitem__('stored_candidate_halfspaces_mandatory',False),'strict parent/floor/norm identity differs')
        report_control('norm_radius_forged',lambda r:r['domain'].__setitem__('stored_delta_squared_radius',{'coefficient_hex':'0','exponent':0}),'strict original-word Q norm or stored-delta radius differs')
        report_control('complete_final_bytes_truncated',lambda r:r.__setitem__('final_checkpoint_hex',r['final_checkpoint_hex'][:-2]),'strict final byte identity differs')
        request_control('captured_x_word_corrupted',lambda r:r['gate'].__setitem__('feature_f64_le_hex',('1' if r['gate']['feature_f64_le_hex'][0]!='1' else '2')+r['gate']['feature_f64_le_hex'][1:]),'strict captured gate request binding differs')
        request_control('captured_state_order_corrupted',lambda r:r['gate']['state_ids'].__setitem__(-1,'f'*64),'strict captured gate request binding differs')
        request_control('caller_teacher_injection',lambda r:r.__setitem__('summary',{}),'unknown field')
        report_control('numerical_profile_substituted',lambda r:r.__setitem__('numerical_profile','unregistered-clearance'),
                       'strict numerical profile differs')
        report_control('solver_reads_semantic_instead_of_numerical',
                       lambda r:r['composed']['planning']['solver'].__setitem__('input_problem_sha256',r['numerical_planning']['semantic_problem_sha256']),
                       'strict semantic acceptance and actual numerical solve problem identities differ')
        def mutate_numerical_word(report, rhs):
            n=report['numerical_planning']
            raw=bytearray.fromhex(n['numerical_problem_wire_hex'])
            if rhs:
                word=int.from_bytes(raw[16:24],'little')
                previous=((1<<63)|1) if word & ((1<<63)-1)==0 else (word+1 if word>>63 else word-1)
                raw[16:24]=previous.to_bytes(8,'little')
                n['relation_rows'][0]['numerical_rhs_word']=format(previous,'016x')
            else:
                replacement=0x3fe0000000000000
                if int.from_bytes(raw[24:32],'little')==replacement:
                    replacement=0x3fd0000000000000
                raw[24:32]=replacement.to_bytes(8,'little')
            n['numerical_problem_wire_hex']=raw.hex()
            n['numerical_problem_sha256']=sha(raw)
            n['relation_rows'][0]['numerical_row_sha256']=sha(raw[16:16+148*8])
        report_control('numerical_rhs_not_least_upward',lambda r:mutate_numerical_word(r,True),
                       'strict P+ RHS is not the least finite F64')
        report_control('numerical_coefficient_substituted',lambda r:mutate_numerical_word(r,False),
                       'strict numerical row commitment differs')
        need([name for name,_,_,_ in owner_controls]==protocol['owner_refusal_controls'],'registered pure owner controls')
        # Deliberately forged reports are only inputs to the pure semantic
        # checker; they are not authenticated worker frames or new model edits.
        for name,request,report,expected in owner_controls:
            request_path=output/('control_owner_'+name+'.request.private.json')
            report_path=output/('control_owner_'+name+'.report.private.json')
            save(request_path,encode(request));save(report_path,encode(report))
            out,err,call=invoke('control_owner_'+name,[args.checker,str(request_path),str(report_path)],None,3,10,'owner_semantic_refusal')
            error_text=err.read_text()
            need(call['exit_code']==1 and expected in error_text,'normal typed semantic refusal at registered boundary, not panic/signal: '+name)
            call['registered_mutation_refused']=True;call['expected_error_fragment']=expected;call['error_text']=error_text
        need(len(result['native_dispatches'])==8 and len(result['owner_semantic_replays'])==18,'exact complete call counts')
        need({str(p.relative_to(base/'inputs')):pin(p) for p in sorted((base/'inputs').rglob('*')) if p.is_file()}==protocol['inputs'],'complete immutable input file set unchanged, including no pycache')
        for name,expected in protocol['sources'].items():
            need(pin(base/name)==expected,'source remained frozen: '+name)
        need(pin(Path(args.native))==protocol['native_binary'] and pin(Path(args.checker))==protocol['checker_binary'],'qualified ELF bytes unchanged')
        total_work={}
        for world in result['worlds']:
            for key,value in world['work'].items():
                total_work[key]=total_work.get(key,0)+value
        for key,limit in protocol['independent_work_maxima'].items():
            need(total_work.get(key,0)<=limit,'registered independent work cap: '+key)
        aggregate_gate()
        result.update(status='PASS_REGISTERED_MECHANICAL_QUALIFICATION',
                      both_full_value_gates_exercised=all(w['full_value_gate_exercised'] for w in result['worlds']),
                      accepted_candidates=sum(w['accepted'] for w in result['worlds']),committed_to_production=0,
                      total_native_hidden_rows=sum(w['native_hidden_rows'] for w in result['worlds']),
                      total_native_head_rows=sum(w['native_head_rows'] for w in result['worlds']),
                      total_native_exact_DP_calls=sum(w['native_exact_DP_calls'] for w in result['worlds']),
                      total_native_QR_calls=sum(w['native_QR_invocations'] for w in result['worlds']),
                      independent_work=total_work,semantic_controls_verified=16,pre_qr_native_controls_verified=6,
                      abstract_sufficient_family_is_not_global_feasibility=True,
                      actual_accepted_branch_verified=any(w['accepted'] for w in result['worlds']),
                      no_reselection_after_abstention_or_rejection=True)
    except BaseException as error:
        result.update(status='FAILED_OR_EXECUTION_UNCONFIRMED', error=repr(error))
        event('ATTEMPT_FAILED_NO_AUTOMATIC_RETRY', error=repr(error))
    finally:
        adopted, survivors = stop_and_reap_adopted()
        result['final_adopted_children'] = adopted
        result['live_children_after_final_cleanup'] = survivors
        if survivors:
            result['cost_partial'] = True
            result['cleanup_incomplete'] = True
        if adopted or survivors or result['cost_partial'] or result['cleanup_incomplete']:
            result['status'] = 'FAILED_OR_EXECUTION_UNCONFIRMED'
        # Hash/read back every bulk artifact before taking the final complete
        # cost snapshot. The many large private control requests/replies are
        # substantive evidence work, not final receipt serialization.
        reserve.unlink(missing_ok=True)
        result['receipt_reserve_released_before_cost_snapshot'] = True
        event('BULK_EVIDENCE_SEAL_STARTED')
        bulk_manifest = {str(p.relative_to(output)):pin(p) for p in sorted(output.rglob('*'))
                         if p.is_file() and p.name != 'JOURNAL.jsonl'}
        bulk_manifest_pin = save(output/'BULK_MANIFEST.json', encode(bulk_manifest))
        cost = totals()
        cost.update(schema='hepta.wsp.clearance-actual-complete-cost.v1', cost_partial=result['cost_partial'],
                    cleanup_incomplete=result['cleanup_incomplete'],
                    measurement_scope='Whole owner process CPU including imports plus all waited descendant CPU; wall starts at main entry, excludes process startup before main. Source/input verification, physical reserve write/fsync/readback/release, request-control construction, references, logs, cleanup and complete bulk-output manifest hashing/readback included. Only bounded final COST/RESULT/JOURNAL/manifest metadata serialization/output excluded; no bulk artifact is reread after the snapshot.',
                    hard_aggregate_tree_limit_claimed=False,
                    registered_native_dispatches=len(result['native_dispatches']), registered_owner_replays=len(result['owner_semantic_replays']))
        if protocol is not None:
            b = protocol['budget']
            cost['complete_aggregate_acceptance_passed'] = all(math.isfinite(v) and v >= 0 for k,v in cost.items() if k.endswith('_seconds')) and cost['whole_owner_cpu_seconds'] <= b['owner_cpu_acceptance_seconds'] and cost['combined_cpu_seconds'] <= b['combined_cpu_acceptance_seconds'] and cost['main_wall_seconds'] <= b['main_wall_acceptance_seconds'] and not cost['cost_partial'] and not cost['cleanup_incomplete']
        else:
            cost['complete_aggregate_acceptance_passed'] = False
        if not cost['complete_aggregate_acceptance_passed']:
            result['status'] = 'FAILED_OR_EXECUTION_UNCONFIRMED'
        result['protocol_sha256'] = args.protocol_sha256
        result['cost'] = cost
        result['unexecuted_registered_scientific_calls'] = max(0, 2-sum(c['kind']=='native_strict_scientific' for c in result['native_dispatches']))
        result['scientific_work_for_unconfirmed_calls_is_unknown'] = any(not c.get('child_reaped') or c.get('timed_out') or c.get('launch_error') or c.get('exit_code') != 0 or not c.get('verified_native_report_and_independent_reference') for c in result['native_dispatches'] if c['kind']=='native_strict_scientific')
        cost_raw, result_raw = encode(cost), encode(result)
        need(max(len(cost_raw), len(result_raw)) <= 256*1024, 'bounded final small receipt metadata')
        cost_pin = save(output/'COMPLETE_COST.json', cost_raw)
        result_pin = save(output/'RESULT.json', result_raw)
        event('EVIDENCE_TERMINAL', status=result['status'], result=result_pin, cost=cost_pin)
        need((output/'JOURNAL.jsonl').stat().st_size <= 256*1024, 'bounded final journal metadata')
        manifest = {**bulk_manifest, 'BULK_MANIFEST.json':bulk_manifest_pin,
                    'COMPLETE_COST.json':cost_pin, 'RESULT.json':result_pin,
                    'JOURNAL.jsonl':pin(output/'JOURNAL.jsonl')}
        manifest_raw = encode(manifest)
        need(len(manifest_raw) <= 256*1024, 'bounded final manifest metadata')
        save(output/'OUTPUT_MANIFEST.json', manifest_raw)
        print(json.dumps({'status': result['status'], 'cost':cost, 'worlds':result['worlds'], 'result':result_pin}, sort_keys=True), flush=True)
    return 0 if result['status']=='PASS_REGISTERED_MECHANICAL_QUALIFICATION' else 1


if __name__ == '__main__':
    sys.exit(main())
