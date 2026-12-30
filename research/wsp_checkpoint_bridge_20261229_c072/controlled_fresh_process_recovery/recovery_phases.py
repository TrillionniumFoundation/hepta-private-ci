"""Controlled interruption after verified candidate and normal Rust EOF only."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

from recovery_support import (TASK, INPUTS, OUTPUT, SOURCE, CHILD_SHA, CANDIDATE_SHA,
    BINARY_SHA, CONFIG_SHA, canonical, parsed, require, directory, fsync_dir, make_dir,
    save, load_record, read_file, file_record, Journal, process_identity,
    original_process_absent, same_config_processes, resource_gate, limits, assert_coordinator)
from recovery_bindings import preflight, verify_artifact, reverse_plan, assert_unchanged, start_native
from recovery_transport import Stdio, tool_value

CONTROLLED_HISTORICAL_ARTIFACT_ONLY = True


def interrupt(_signum, _frame):
    raise RuntimeError('CONTROLLED_HARNESS_DEADLINE_OR_TERMINATION')


def public_value(value):
    from recovery_support import sha
    if isinstance(value,dict):
        return {(k+'_sha256' if k == 'boot_id' else k):
                (sha(str(v).encode()) if k == 'boot_id' else public_value(v)) for k,v in value.items()}
    if isinstance(value,list):
        return [public_value(x) for x in value]
    return value


def recovery_chain(protocol_sha, current_process, snapshots, request, plan, source):
    coordinator, coordinator_ref = assert_coordinator(protocol_sha)
    waited, waited_ref = load_record(OUTPUT,'PHASE1_WAIT.private.json')
    require(waited['protocol_sha256'] == protocol_sha and waited['exit_code'] == 76 and
            waited['wait_and_reap_completed'] is True and waited['expected_exit_code'] == 76 and
            waited['phase'] == 'patch_handoff' and waited['coordinator'] == coordinator['process'],
            'ACTUAL_REAPED_EXPECTED_PHASE1_TERMINAL_REQUIRED')
    require(waited['process']['pid'] != current_process['pid'] and
            original_process_absent(waited['process']), 'ORIGINAL_PYTHON_OWNER_MUST_BE_TERMINATED')
    prior, prior_ref = load_record(OUTPUT/'phase1','RESULT.private.json',waited['phase_result'])
    require(prior['protocol_sha256'] == protocol_sha and
            prior['status'] == 'HANDOFF_READY_FOR_EXPECTED_EXIT76' and
            prior['expected_process_exit'] == 76 and
            prior['python_process'] == waited['process'] and prior['before'] == snapshots and
            prior['native_tool_call_counts'] == {'weight_artifact_patch':1,'weight_artifact_restore':0}
            and prior['HIA_calls'] == 0 and prior['quality_status'] is None,
            'PHASE1_READY_NOT_A_QUALITY_DECISION')
    intent, intent_ref = load_record(OUTPUT/'phase1','CANDIDATE_INTENT.private.json',prior['candidate_intent'])
    require(intent['schema'] == 'hepta.controlled-candidate-handoff-intent.v1' and
            intent['protocol_sha256'] == protocol_sha and intent['python_process'] == waited['process']
            and intent['coordinator'] == coordinator['process'] and intent['before'] == snapshots and
            intent['policy'] == 'PREDECLARED_INTERRUPTION_IS_REJECT' and intent['quality_status'] is None,
            'EXACT_PERSISTED_INTENT_BINDING')
    original_request, _ = load_record(OUTPUT/'phase1','effective_patch_request.private.json',intent['request'])
    require(original_request == request,'ORIGINAL_EXACT_REQUEST_AND_SOURCE_PATH')
    raw_reply, _ = load_record(OUTPUT/'phase1','native_patch.response.private.json',intent['patch_RPC'])
    receipt = tool_value(raw_reply)
    require(receipt['artifact_id'] == intent['artifact_id'] and receipt['reused'] is False,
            'ACTUAL_FRESH_PATCH_ID_FROM_PERSISTED_RPC')
    candidate, candidate_path, verified = verify_artifact(
        receipt,plan,SOURCE,CHILD_SHA,CANDIDATE_SHA,'patch',None)
    require(verified == intent['verified_candidate'] and
            candidate[:6912] == source[:6912] and candidate[9984:] == source[9984:],
            'PERSISTED_CANDIDATE_BYTES_AND_MANIFEST_UNCHANGED')
    eof, eof_ref = load_record(OUTPUT/'phase1','NATIVE_OWNER_EXIT.private.json',prior['native_eof'])
    require(eof['candidate_intent'] == prior['candidate_intent'] and
            eof['process'] == intent['native_process'] and
            eof['protocol_sha256'] == protocol_sha and
            eof['exit']['normal_eof'] is True and eof['exit']['exit_code'] == 0 and
            eof['exit']['cleanup_signals'] == [] and original_process_absent(eof['process']),
            'ORIGINAL_NATIVE_OWNER_NORMAL_EOF_AND_TERMINATED')
    require(not same_config_processes(),'OTHER_NATIVE_OWNER_BEFORE_FRESH_RECOVERY')
    return receipt,candidate_path,{'phase1_wait':waited_ref,'phase1_result':prior_ref,
        'candidate_intent':intent_ref,'native_eof':eof_ref,'original_python':waited['process'],
        'original_native':eof['process'],'candidate':verified,
        'all_chain_records_reloaded_from_disk':True}


def run_phase(mode, protocol, protocol_sha):
    require(mode in ('patch_handoff','recover'),'DECLARED_PHASE')
    os.umask(0o077)
    phase = 'phase1' if mode == 'patch_handoff' else 'phase2'
    out = OUTPUT/phase
    directory(OUTPUT)
    make_dir(out)
    journal = Journal(out,phase)
    result = {'schema':'hepta.controlled-fresh-recovery.phase.v1','phase':mode,
        'status':'STARTED','protocol_sha256':protocol_sha,'HIA_calls':0,'quality_status':None,
        'model_calls':0,'new_candidate_fitting':0,'production_activation':False,
        'controlled_historical_artifact_only':True,'native_patch_completed':False,
        'native_restore_completed':False,'fresh_recovery_from_disk':False}
    client, snapshots = None, {}
    started = time.monotonic()
    try:
        signal.signal(signal.SIGALRM,interrupt)
        signal.signal(signal.SIGTERM,interrupt)
        signal.alarm(55)
        result['limits'] = limits()
        result['resources_before'] = resource_gate()
        snapshots,docs,source,request,plan = preflight(protocol,protocol_sha)
        result['before'] = snapshots
        coordinator,_ = assert_coordinator(protocol_sha)
        result['python_process'] = process_identity(os.getpid())
        require(result['python_process']['executable_sha256'] ==
                coordinator['process']['executable_sha256'],'SAME_PINNED_PYTHON_EXECUTABLE')
        result['same_config_processes_before'] = same_config_processes()
        require(not result['same_config_processes_before'],'EXISTING_NATIVE_OWNER')
        if mode == 'recover':
            patch,candidate_path,chain = recovery_chain(
                protocol_sha,result['python_process'],snapshots,request,plan,source)
            result['reloaded_chain'] = chain
            result['fresh_recovery_from_disk'] = True
            result['recovery_reason'] = 'PREDECLARED_INTERRUPTION_IS_REJECT'
            mutation = 'weight_artifact_restore'
        else:
            request_ref = save(out,'effective_patch_request.private.json',request)
            mutation = 'weight_artifact_patch'
        journal.event('preflight_passed',mode=mode,quality_status=None,HIA_calls=0)
        client = Stdio(out,journal,mutation)
        result['native_process'] = start_native(client,docs)
        if mode == 'patch_handoff':
            response,rpc_ref = client.rpc('tools/call',{'name':mutation,'arguments':request},
                                         'native_patch',mutation=mutation)
            patch = tool_value(response)
            candidate,candidate_path,verified = verify_artifact(
                patch,plan,SOURCE,CHILD_SHA,CANDIDATE_SHA,'patch',None)
            require(patch['reused'] is False and
                    patch['artifact_id'] not in (
                        docs['PRIOR_V2_RESULT.json']['native_patch_receipt']['artifact_id'],
                        docs['PRIOR_V2_RESULT.json']['native_restore_receipt']['artifact_id']),
                    'NEW_PATCH_NOT_PRIOR_ALREADY_RESTORED_WINDOW')
            require(candidate[:6912] == source[:6912] and candidate[9984:] == source[9984:] and
                    all(candidate[6912+4*i:6916+4*i].hex() == edit['replacement_hex']
                        for i,edit in enumerate(request['edits'])),'EXACT_A3_ONLY_BYTES')
            client.mark_verified(patch['artifact_id'])
            result['native_patch_completed'] = True
            result['native_patch_receipt'] = verified
            intent = {'schema':'hepta.controlled-candidate-handoff-intent.v1',
                'protocol_sha256':protocol_sha,'policy':'PREDECLARED_INTERRUPTION_IS_REJECT',
                'quality_status':None,'HIA_calls':0,'python_process':result['python_process'],
                'native_process':result['native_process'],'coordinator':coordinator['process'],
                'before':snapshots,'request':request_ref,'patch_RPC':rpc_ref,
                'artifact_id':patch['artifact_id'],'verified_candidate':verified}
            result['candidate_intent'] = save(out,'CANDIDATE_INTENT.private.json',intent)
            journal.event('candidate_intent_durable',artifact_id=patch['artifact_id'],
                           candidate_intent=result['candidate_intent'],quality_status=None)
        else:
            require(result['native_process']['pid'] != chain['original_native']['pid'],
                    'DISTINCT_FRESH_NATIVE_PROCESS')
            journal.event('interruption_reject_restore_selected',
                artifact_id=patch['artifact_id'],quality_status=None,HIA_calls=0,
                reason='PREDECLARED_INTERRUPTION_IS_REJECT')
            response,rpc_ref = client.rpc('tools/call',
                {'name':mutation,'arguments':{'artifact_id':patch['artifact_id']}},
                'native_restore',mutation=mutation)
            restored = tool_value(response)
            data,restored_path,verified = verify_artifact(
                restored,reverse_plan(plan),candidate_path,CANDIDATE_SHA,CHILD_SHA,
                'restore',patch['artifact_id'])
            require(data == source and restored['reused'] is False,'FRESH_FULL_9988_BYTE_RESTORE')
            require(file_record(candidate_path,private=True) == chain['candidate']['actual_file'],
                    'ORIGINAL_CANDIDATE_CHANGED_DURING_RESTORE')
            client.mark_verified(restored['artifact_id'])
            result['restore_RPC'] = rpc_ref
            result['native_restore_receipt'] = verified
            result['native_restore_completed'] = True
            result['all_9988_bytes_equal_original_child'] = True
        result['native_tool_call_counts'] = dict(client.tool_call_counts)
        result['native_mutation_state'] = client.mutation_state
        result['native_exit'] = client.close()
        client = None
        require(result['native_exit']['normal_eof'] and result['native_exit']['exit_code'] == 0,
                'NORMAL_EOF_WITHOUT_FORCED_CLEANUP_REQUIRED')
        require(original_process_absent(result['native_process']),'NATIVE_OWNER_STILL_PRESENT')
        if mode == 'patch_handoff':
            result['native_eof'] = save(out,'NATIVE_OWNER_EXIT.private.json',
                {'protocol_sha256':protocol_sha,'process':result['native_process'],
                 'candidate_intent':result['candidate_intent'],'exit':result['native_exit']})
        journal.event('normal_native_eof',exit_code=0)
        result['after'] = assert_unchanged(snapshots)
        result['same_config_processes_after'] = same_config_processes()
        require(not result['same_config_processes_after'],'UNRELATED_OR_REMAINING_NATIVE_OWNER')
        result['resources_after'] = resource_gate()
        result['status'] = ('HANDOFF_READY_FOR_EXPECTED_EXIT76' if mode == 'patch_handoff'
                            else 'PASS_FRESH_PROCESS_NATIVE_RESTORE')
        result['expected_process_exit'] = 76 if mode == 'patch_handoff' else 0
    except Exception as error:
        state = client.mutation_state if client is not None else result.get('native_mutation_state','NOT_DISPATCHED')
        result['status'] = ('UNKNOWN_PARTIAL_EFFECT' if state in
            ('DISPATCHED_UNVERIFIED','RESPONSE_RECEIVED_UNVERIFIED') else 'FAILED_OR_BLOCKED_RETAINED')
        result['error_code'] = str(error) if type(error) is RuntimeError else 'NON_CONTRACT_EXCEPTION'
        result['error_type'] = type(error).__name__
        save(out,'FAILURE.private.json',{'type':type(error).__name__,'message':str(error),
                                       'traceback':traceback.format_exc()})
        journal.event('failure_retained',status=result['status'],mutation_state=state)
    finally:
        signal.alarm(0)
        if client is not None:
            result['native_tool_call_counts'] = dict(client.tool_call_counts)
            result['native_mutation_state'] = client.mutation_state
            result['pending_mutation'] = client.pending_mutation
            try:
                result['native_exit'] = client.close()
            except Exception as error:
                result['native_cleanup_error_type'] = type(error).__name__
                result['status'] = 'UNKNOWN_NATIVE_OWNER_OR_EFFECT'
        result['wall_seconds'] = time.monotonic()-started
        journal.event('phase_terminal_record',status=result['status'],HIA_calls=0)
        journal.close()
        ref = save(out,'RESULT.private.json',result)
        save(out,'RESULT.public.json',public_value(result))
        print(canonical({'phase':mode,'status':result['status'],'private_result':ref,
                         'HIA_calls':0,'quality_status':None}).decode(),flush=True)
    return result.get('expected_process_exit',1) if result['status'] in (
        'HANDOFF_READY_FOR_EXPECTED_EXIT76','PASS_FRESH_PROCESS_NATIVE_RESTORE') else 1


def run_one(mode, protocol_sha, journal):
    prefix = 'phase1' if mode == 'patch_handoff' else 'phase2'
    streams = []
    proc = None
    try:
        for suffix in ('stdout','stderr'):
            fd = os.open(OUTPUT/(prefix+'.'+suffix+'.private'),
                         os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            streams.append(os.fdopen(fd,'wb'))
        fsync_dir(OUTPUT)
        proc = subprocess.Popen([sys.executable,'-I','-S',str(TASK/'run_recovery.py'),
            '--mode',mode,'--protocol-sha256',protocol_sha],cwd=TASK,
            stdin=subprocess.DEVNULL,stdout=streams[0],stderr=streams[1],start_new_session=True)
        identity = process_identity(proc.pid)
        journal.event('fresh_python_started',phase_mode=mode,pid=proc.pid,start_ticks=identity['start_ticks'])
        code = proc.wait(timeout=85)
    except BaseException:
        signal.alarm(0)
        if proc is not None and proc.poll() is None:
            journal.event('owned_python_cleanup_on_failure',phase_mode=mode,pid=proc.pid)
            try:
                os.killpg(proc.pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait(timeout=5)
        raise
    finally:
        for stream in streams:
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
        fsync_dir(OUTPUT)
    directory(OUTPUT/prefix)
    phase_result, result_ref = load_record(OUTPUT/prefix,'RESULT.private.json')
    require(phase_result['python_process'] == identity,'CHILD_PROCESS_RESULT_BINDING')
    wait = {'schema':'hepta.controlled-owned-python-wait.v1','protocol_sha256':protocol_sha,
            'phase':mode,'process':identity,'exit_code':code,
            'expected_exit_code':76 if mode == 'patch_handoff' else 0,
            'wait_and_reap_completed':True,'coordinator':process_identity(os.getpid()),
            'phase_result':{'filename':'RESULT.private.json','bytes':result_ref['bytes'],
                            'sha256':result_ref['sha256']},
            'stdout':file_record(OUTPUT/(prefix+'.stdout.private'),private=True),
            'stderr':file_record(OUTPUT/(prefix+'.stderr.private'),private=True)}
    name = 'PHASE1_WAIT.private.json' if mode == 'patch_handoff' else 'PHASE2_WAIT.private.json'
    ref = save(OUTPUT,name,wait)
    journal.event('fresh_python_reaped',phase_mode=mode,exit_code=code,wait_record=ref)
    return wait,phase_result,ref


def run_coordinator(protocol, protocol_sha):
    os.umask(0o077)
    directory(TASK)
    make_dir(OUTPUT)
    journal = Journal(OUTPUT,'coordinator')
    lock_fd = None
    started = time.monotonic()
    result = {'schema':'hepta.controlled-fresh-process-recovery.v1','status':'STARTED',
        'protocol_sha256':protocol_sha,'controlled_historical_artifact_only':True,
        'HIA_calls':0,'quality_status':None,'model_calls':0,'new_parameter_proposals':0,
        'production_activation':False,'active_pointer_created':False,
        'MCP_recovery_route_implemented':False,'trusted_external_receipt':False,
        'production_crash_recovery_qualified':False,'automatic_retries':0,
        'quality_policy':'PREDECLARED_INTERRUPTION_IS_REJECT'}
    snapshots = {}
    try:
        signal.signal(signal.SIGALRM,interrupt)
        signal.signal(signal.SIGTERM,interrupt)
        signal.alarm(140)
        result['limits'] = limits()
        result['resources_before'] = resource_gate()
        snapshots,_,_,_,_ = preflight(protocol,protocol_sha)
        result['before'] = snapshots
        require(not same_config_processes(),'EXISTING_NATIVE_OWNER')
        lock_fd = os.open(OUTPUT/'coordinator.lock',
                          os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        fcntl.flock(lock_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        os.fsync(lock_fd)
        fsync_dir(OUTPUT)
        identity = process_identity(os.getpid())
        result['coordinator'] = identity
        save(OUTPUT,'COORDINATOR.private.json',{'protocol_sha256':protocol_sha,
            'process':identity,'lock_record':file_record(OUTPUT/'coordinator.lock',private=True)})
        wait1,first,ref1 = run_one('patch_handoff',protocol_sha,journal)
        result['phase1_wait'], result['phase1'] = ref1,first
        require(wait1['exit_code'] == 76 and first['status'] == 'HANDOFF_READY_FOR_EXPECTED_EXIT76'
                and original_process_absent(wait1['process']),'PLANNED_76_HANDOFF_NOT_OBSERVED')
        require(not same_config_processes(),'NATIVE_OWNER_REMAINED_AFTER_HANDOFF')
        wait2,second,ref2 = run_one('recover',protocol_sha,journal)
        result['phase2_wait'], result['phase2'] = ref2,second
        require(wait2['exit_code'] == 0 and second['status'] == 'PASS_FRESH_PROCESS_NATIVE_RESTORE'
                and original_process_absent(wait2['process']),'FRESH_RECOVERY_NOT_COMPLETE')
        require(first['python_process']['pid'] != second['python_process']['pid'] and
                first['native_process']['pid'] != second['native_process']['pid'],
                'FRESH_PROCESS_IDS_REQUIRED')
        counts = {k:first['native_tool_call_counts'][k]+second['native_tool_call_counts'][k]
                  for k in ('weight_artifact_patch','weight_artifact_restore')}
        require(counts == {'weight_artifact_patch':1,'weight_artifact_restore':1},'EXACT_MUTATION_COUNTS')
        result['native_tool_call_counts'] = counts
        result['after'] = assert_unchanged(snapshots)
        result['same_config_processes_after'] = same_config_processes()
        require(not result['same_config_processes_after'],'NATIVE_OWNER_REMAINS')
        result['resources_after'] = resource_gate()
        result['status'] = 'PASS_CONTROLLED_FRESH_PROCESS_NATIVE_RESTORE'
    except Exception as error:
        result['status'] = 'FAILED_OR_UNVERIFIED_RETAINED'
        result['error_code'] = str(error) if type(error) is RuntimeError else 'NON_CONTRACT_EXCEPTION'
        result['error_type'] = type(error).__name__
        save(OUTPUT,'FAILURE.private.json',{'type':type(error).__name__,'message':str(error),
                                          'traceback':traceback.format_exc()})
        journal.event('coordinator_failure_retained',error_type=type(error).__name__)
    finally:
        signal.alarm(0)
        result['wall_seconds'] = time.monotonic()-started
        journal.event('coordinator_terminal',status=result['status'],HIA_calls=0,quality_status=None)
        journal.close()
        save(OUTPUT,'RESULT.private.json',result)
        reference = save(OUTPUT,'RESULT.public.json',public_value(result))
        if lock_fd is not None:
            fcntl.flock(lock_fd,fcntl.LOCK_UN)
            os.close(lock_fd)
        print(canonical({'status':result['status'],'result':reference,
                         'HIA_calls':0,'quality_status':None}).decode(),flush=True)
    return 0 if result['status'] == 'PASS_CONTROLLED_FRESH_PROCESS_NATIVE_RESTORE' else 1
