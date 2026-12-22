"""One closed bounded event: synthetic qualification or separate saved-CSR proof."""
from pathlib import Path
import os
import resource
import sys
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from bounded_io import need,unique,ClosedScope,Reader,Writer
from event_common import (load_contract,numerical_environment,preload_standard,
    loaded_python_paths,raw_file,alarm_after,elapsed_budget,finalize)
from exact_budget import ExactBudget


def sync_root(scope):
    scope.directory_sync.add(str(ROOT))
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)


def main():
    cpu0,wall0=time.process_time(),time.monotonic()
    need(len(sys.argv)==3 and sys.argv[1] in ('synthetic','actual'),'fixed phase and frozen protocol SHA')
    phase,digest=sys.argv[1:];actual=phase=='actual'
    cpu_limit,hard_cpu,wall_limit=(40,41,45) if actual else (15,16,20)
    resource.setrlimit(resource.RLIMIT_CPU,(cpu_limit,hard_cpu))
    resource.setrlimit(resource.RLIMIT_AS,(832<<20,832<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    numerical_environment();alarm_after(wall_limit)
    name='ACTUAL_PROTOCOL_FROZEN.json' if actual else 'SYNTHETIC_PROTOCOL_FROZEN.json'
    protocol,sources=load_contract(ROOT,name,digest,'FROZEN_REVIEWED_ONCE')
    need(protocol['phase']==phase,'frozen phase identity')
    out=ROOT/(phase+'_once');out.mkdir(mode=0o700)
    fd=os.open(out/'ONCE.lock',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:os.fsync(fd)
    finally:os.close(fd)
    preload_standard()
    import numpy
    import numpy.linalg
    import scipy.optimize
    import scipy.sparse
    import scipy.sparse._construct
    import scipy.optimize._highspy._core
    import scipy.optimize._highspy._highs_options
    import solver_profile
    import interval_farkas
    import dual_proposal
    import qualification
    import saved_inputs
    from predecessor_checks import durable_receipt,unwrap
    mandatory=unique(raw_file(ROOT/'SCIPY_STATIC_SOURCE_PINS.json',cap=1<<20,
        expected=protocol['static_solver_source_pins']))['files']
    reads=loaded_python_paths()|{str(ROOT/n) for n in protocol['source_files']}|{'/proc/self/maps'}
    scope=ClosedScope(reads);sys.addaudithook(scope.audit)
    budget=elapsed_budget(cpu0,wall0,cpu_limit-4,wall_limit-4)
    writer=Writer(out,scope,budget,total_cap=8<<20,reserve=1<<20)
    reader=Reader(scope,budget,file_cap=4<<20,bytes_cap=8<<20,reads_cap=32)
    ledger=dict(phase='startup',actual_worlds=0,world_payload_reads=0,new_head=0,new_DP=0,
        dual_LP_calls_started=0,dual_LP_calls_completed=0)
    result=None
    try:
        writer.json('START.json',dict(event=protocol['event'],phase=phase,protocol_sha256=digest,
            source_only_input_domain='four sealed CSR arrays' if actual else 'fixed synthetic cases only'))
        writer.sync_directory();sync_root(scope)
        expected=None
        if actual:
            q=protocol['synthetic_qualification']
            need(type(q) is dict,'one completed new qualification must be frozen')
            names=('start','status','logs','result','profile','protocol','end')
            for name in names:scope.reads.add(q[name]['path'])
            records={name:unique(reader.read(q[name])) for name in names}
            durable_receipt(records['status'],records['logs'],q['job_id'])
            start=unwrap(records['start']);qualified=records['result'];expected=records['profile']
            previous=records['protocol'];end=records['end']
            need(previous['status']=='FROZEN_REVIEWED_ONCE' and previous['phase']=='synthetic' and
                previous['remote_root']==str(ROOT) and previous['source_files']==protocol['source_files'],
                'same exact qualified source closure and isolated execution root')
            need(start['job']['id']==q['job_id'] and start['job']['request_digest']==q['request_digest'] and
                start['job']['idempotency_key']==previous['event'] and
                start['job']['args'][-1]==q['protocol']['sha256'],
                'original uniquely submitted synthetic request and frozen protocol')
            outer=unique(unwrap(records['logs'])['stdout']['text'].encode())
            need(outer['event']==previous['event'] and outer['phase']=='synthetic' and
                outer['complete'] is True and outer['result']==q['result'] and
                end['complete'] is True and end['result']==q['result'] and
                end['protocol_sha256']==q['protocol']['sha256'] and
                qualified['qualified_solver_profile']==q['profile'],
                'full durable qualification logs bind the saved result and solver profile')
            need(qualified['complete'] is True and qualified['synthetic_configurations']==6561 and
                qualified['independent_vertex_evaluations']==26244 and qualified['rejections']==12 and
                qualified['F64_words']==12 and qualified['one_dual_LP']['solver_calls']==1 and
                qualified['actual_payload_reads']==qualified['actual_worlds']==0 and
                qualified['tiny_separator']['verified'] is True,'complete independent qualification')
        profile_cpu,profile_wall=time.process_time(),time.monotonic()
        before=solver_profile.capture(scope,budget,mandatory,expected)
        profile_cost=dict(CPU=time.process_time()-profile_cpu,wall=time.monotonic()-profile_wall,
            bytes=before['read_bytes'],captures=1)
        writer.json('SOLVER_PROFILE_BEFORE.json',before)
        if actual:
            ref=protocol['input_index'];scope.reads.add(ref['path'])
            index=unique(reader.read(ref));payload,matrix,provenance=saved_inputs.load(index,reader)
            writer.json('ORIGINAL_SOURCE_PROVENANCE.json',provenance)
            ledger.update(phase='sole_independent_dual_proposal_started',dual_LP_calls_started=1,
                original_matrix_rows=4569,original_matrix_columns=147,original_matrix_nonzeros=202321,
                original_numeric_array_files=4,original_numeric_array_bytes=2482684)
            writer.json('DUAL_CALL_STARTED.json',dict(calls_started=1,calls_completed=0,
                original_primal_attempts_retained=2,original_primal_replayed=False))
            writer.sync_directory()
            proposal,multiplier=dual_proposal.propose(*payload,rows=4569,columns=147)
            ledger.update(dual_LP_calls_completed=1,phase='sole_dual_proposal_returned')
            proposal_ref=writer.json('DUAL_PROPOSAL.json',proposal)
            witness=dict(complete=True,verified=False,reason='no eligible finite multiplier proposal')
            multiplier_ref=None
            if proposal['exact_check_eligible']:
                multiplier_ref=writer.save('LAMBDA.f64le',multiplier);writer.sync_directory()
                scope.reads.add(multiplier_ref['path'])
                recovered=reader.read(multiplier_ref);need(recovered==multiplier,'full saved multiplier byte readback')
                remaining_cpu=min(12.0,cpu_limit-4-(time.process_time()-cpu0))
                remaining_wall=min(15.0,wall_limit-4-(time.monotonic()-wall0))
                need(remaining_cpu>0 and remaining_wall>0,'no proof stage after elapsed budget exhausted')
                work=ExactBudget(operations=8000000,cpu_seconds=remaining_cpu,wall_seconds=remaining_wall)
                ledger['phase']='exact_interval_verification_started'
                try:witness=interval_farkas.verify(matrix,recovered,work)
                except ValueError as exc:
                    witness=dict(complete=True,verified=False,reason=str(exc),
                        negative_multipliers_never_clipped=True,arithmetic=work.result())
                writer.json('EXACT_WITNESS.json',witness)
            result=dict(complete=True,verified=witness['verified'],witness=witness,proposal=proposal_ref,
                multiplier=multiplier_ref,original_primal_replayed=False,prior_primal_attempts_started=2,
                new_dual_calls=1,weight_candidates=0,new_head=0,new_DP=0,new_BFS=0,new_worlds=0,
                input_reads=reader.log,scope='fixed original strengthened affine coordinate box only')
        else:
            remaining_cpu=cpu_limit-4-(time.process_time()-cpu0)
            remaining_wall=wall_limit-4-(time.monotonic()-wall0)
            need(remaining_cpu>0 and remaining_wall>0,'no qualification after elapsed budget exhausted')
            work=ExactBudget(operations=8000000,cpu_seconds=remaining_cpu,wall_seconds=remaining_wall)
            result=qualification.run(work,ledger)
        profile_cpu,profile_wall=time.process_time(),time.monotonic()
        after=solver_profile.capture(scope,budget,mandatory,before)
        profile_cost['CPU']+=time.process_time()-profile_cpu
        profile_cost['wall']+=time.monotonic()-profile_wall
        profile_cost['bytes']+=after['read_bytes'];profile_cost['captures']=2
        result['qualified_solver_profile']=writer.json('QUALIFIED_SOLVER_PROFILE.json',after)
        result['numerical_profile_cost_in_same_budget']=profile_cost
        result['actual_input_bytes']=reader.bytes_read
        ledger['phase']='complete_saved_result';budget()
    except Exception as exc:
        result=dict(complete=False,verified=False,error_type=type(exc).__name__,error=str(exc)[:4096],
            automatic_retry=False,original_primal_replayed=False,new_head=0,new_DP=0)
    writer.budget=elapsed_budget(cpu0,wall0,cpu_limit,wall_limit)
    finalize(writer,scope,ledger,result,event=protocol['event'],phase=phase,protocol_sha256=digest,
        cpu0=cpu0,wall0=wall0,source_reads=sources)
    return 0 if result['complete'] else 1


if __name__=='__main__':raise SystemExit(main())
