"""Full independent v5 audit of 1,536 saved rows; no inherited numeric certificates."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
if next(Path(__file__).resolve().parent.rglob('*.pyc'),None) is not None:
    raise RuntimeError('Unbound task bytecode caches are prohibited')
import argparse
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from shared5 import *
from dyadic_readout import make_stored_readout

class RefuseModels:
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'torch','laya','transformers','safetensors','scipy'}:
            raise ImportError('No model/training imports: '+fullname)
        if fullname.startswith('tools.hcsn.') and fullname!=MODULE and not fullname.startswith(MODULE+'.'):
            raise ImportError('No historical model imports: '+fullname)
        return None

def refuse_process_and_network(event,args):
    if event in {'subprocess.Popen','os.fork','os.forkpty','os.posix_spawn','os.system','os.exec','socket.__new__'}:
        raise RuntimeError('Leaf cannot create subprocesses or network sockets: '+event)

def run(freeze_path,freeze_sha,output_path):
    entered=time.monotonic()
    if sys.flags.optimize:raise RuntimeError('Assertions required')
    resource.setrlimit(resource.RLIMIT_AS,(402653184,402653184))
    resource.setrlimit(resource.RLIMIT_CPU,(110,115))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[key]='1'
    sys.meta_path.insert(0,RefuseModels())
    sys.addaudithook(refuse_process_and_network)
    f=check_freeze(freeze_path,freeze_sha)
    output=Path(output_path);panel=Path(f['panel_root'])
    read_guard=install_task_input_guard(f,output,metadata_paths=(freeze_path,))
    result=read_json(panel/'RESULTS.json')
    if result['record_kind']!='LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT':
        raise ValueError('Typed logical panel required')
    V=importlib.import_module(MODULE+'.verify')
    original_here=Path(f['original_source_root'])/'tools/hcsn/posterior_nonnegative_validation_20261231_bd7197'
    for module,name in ((V,'verify.py'),(V.A,'admission.py'),(V.C,'contract.py')):
        if Path(module.__file__).resolve()!=original_here/name:raise ValueError('Actual imported source parent changed')
    namespace=dict(vars(V))
    calls={'readout_attempts':0,'readout_completed':0,'pair_checkpoints':0,'family_checkpoints':0}
    state={'pair_start':None,'last_certificate':None,'bound_fields':None}
    pair_dir=output/'verified_pairs';pair_dir.mkdir(exist_ok=False)
    family_dir=output/'verified_families';family_dir.mkdir(exist_ok=False)
    intent_dir=output/'pair_intents';intent_dir.mkdir(exist_ok=False)
    fsync_dir(output)
    legacy_file=output/'ORIGINAL_RULES_NEW_EXECUTION_REPORT.json'
    typed=dict(schema='hepta.saved-data-full-numeric-audit.bd7197.v5',execution_id=EXECUTION_ID,status='running',
        record_kind='NEW_INDEPENDENT_SAVED_DATA_AUDIT_NOT_RESTORED_V4_RESULT',utc=utc(),freeze_sha256=freeze_sha,
        original_source_freeze_sha256=ORIGINAL_FREEZE,source_result_sha256=digest(panel/'RESULTS.json'),
        source_episodes_gzip_sha256=digest(panel/'EPISODES.jsonl.gz'),source_logical_panel_execution_id=result['execution_id'],
        environment=environment(),original_360_second_contract_status='CLOSED_FAILED',
        v4_external_exit0_observation_retained=True,v4_inner_numeric_certificate_bytes_recovered=False,
        inherited_numeric_certificates=0,inherited_mechanical_rows=0,inherited_statistic_families=0,
        expected_rows=1536,core_calls=0,model_forwards=0,cold_replays=0,main_replays=0,
        lp_calls=0,optimizer_calls=0,new_independent_seeds=0,new_sample_generation=0,
        new_private_business_label_reads=0,saved_synthetic_rows_expected=1536,
        scientific_retries=0,production_writes=0,counts_finalized=False)
    durable_json(output/'NUMERIC_COMPLETION.json',typed)

    def bind_fields(fields):
        if state['bound_fields'] is not None:raise ValueError('Fields bound more than once')
        if set(fields)!=set(V.A.ARRAYS):raise ValueError('Fixed six fields required')
        if any(a.flags.writeable for a in fields.values()):raise ValueError('Read-only fields required')
        state['bound_fields']=fields
        fast=make_stored_readout(fields)
        def counted(field,h,observed):
            calls['readout_attempts']+=1
            value=fast(field,h,observed)
            calls['readout_completed']+=1
            return value
        namespace['stored_readout']=counted

    def row_start(g,j,row,counters):
        if j%2:return
        index=g*128+j//2
        if index!=calls['pair_checkpoints']:raise ValueError('Pair order changed')
        value=dict(schema='hepta.saved-audit-pair-intent.v5',execution_id=EXECUTION_ID,
            freeze_sha256=freeze_sha,pair_index=index,scenario_index=g,pair=j//2,
            seed=row['seed'],first_row_id=row['row_id'],reference_counters_before=dict(counters),
            readout_attempts_before=calls['readout_attempts'],readout_completed_before=calls['readout_completed'])
        durable_json(intent_dir/('PAIR_'+format(index,'04d')+'.json'),value,exclusive=True)
        state['pair_start']=value

    def row_complete(g,j,row,max_q,max_readout,report,counters):
        if j%2==0:return
        index=g*128+j//2
        if state['pair_start']['pair_index']!=index:raise ValueError('Pair receipt mismatch')
        certificate=dict(schema='hepta.saved-audit-verified-pair.v5',execution_id=EXECUTION_ID,
            freeze_sha256=freeze_sha,source_result_sha256=typed['source_result_sha256'],
            source_episodes_gzip_sha256=typed['source_episodes_gzip_sha256'],
            pair_index=index,scenario_index=g,pair=j//2,seed=row['seed'],
            row_ids=[state['pair_start']['first_row_id'],row['row_id']],complete_rows=2*(index+1),
            family_statistics_pending=True,cumulative_maximum_q_error_exact_hex=exact_fraction(max_q),
            cumulative_observed_maximum_readout_bound_exact_hex=exact_fraction(max_readout),
            ideal_q_decision_ambiguous=dict(report['ideal_q_decision_ambiguous']),
            exact_bank_vs_float_decision_changes=report['exact_bank_vs_float_decision_changes'],
            actual_reference_counters=dict(counters),actual_readout_attempts=calls['readout_attempts'],
            actual_readout_enclosures_completed=calls['readout_completed'])
        durable_json(pair_dir/('PAIR_'+format(index,'04d')+'.json'),certificate,exclusive=True)
        calls['pair_checkpoints']=index+1;state['last_certificate']=certificate

    def family_complete(g,report,counters,summaries):
        if calls['pair_checkpoints']!=(g+1)*128:raise ValueError('Family pair count')
        certificate=dict(schema='hepta.saved-audit-verified-family.v5',execution_id=EXECUTION_ID,
            freeze_sha256=freeze_sha,scenario_index=g,completed_families=g+1,
            completed_mechanical_rows=256*(g+1),completed_bootstrap_replays=g+1,
            verified_summary_changes=summaries,actual_reference_counters=dict(counters),
            actual_readout_enclosures_completed=calls['readout_completed'],
            last_pair_certificate_sha256=digest(pair_dir/('PAIR_'+format((g+1)*128-1,'04d')+'.json')))
        durable_json(family_dir/('FAMILY_'+str(g)+'.json'),certificate,exclusive=True)
        calls['family_checkpoints']=g+1

    namespace.update(_audit_bind_fields=bind_fields,_audit_row_start=row_start,
        _audit_row_complete=row_complete,_audit_family_complete=family_complete)
    try:
        rules=Path(f['adapter_root'])/'original_verify_rules.py'
        exec(compile(rules.read_text(),str(rules),'exec'),namespace,namespace)
        namespace['verify'](panel,legacy_file)
        original=read_json(legacy_file)
        c=original['reference_counters']
        assert original['status']=='completed' and original['mechanical_checks_pass']
        assert (c['reference_histories_completed'],c['reference_event_updates'],
                c['reference_hypothesis_updates'],c['deterministic_generator_replays'])==(1536,122880,1474560,1536)
        assert calls==dict(readout_attempts=24576,readout_completed=24576,pair_checkpoints=768,family_checkpoints=6)
        assert set(state['bound_fields'])==set(V.A.ARRAYS)
        for field in state['bound_fields'].values():assert not field.flags.writeable
        check_freeze(freeze_path,freeze_sha)
        if read_guard['unbound_task_file_read_attempts'] or read_guard['immutable_task_file_write_attempts']:
            raise ValueError('Task input guard recorded a refused I/O attempt')
        numeric=bool(original['q_reference_tolerance_pass'] and
            all(v==0 for v in original['ideal_q_decision_ambiguous'].values()))
        typed.update(status='completed',counts_finalized=True,mechanical_checks_pass=True,
            original_rules_new_execution_report_sha256=digest(legacy_file),
            original_rules_execution_id=original['execution_id'],reference_counters=c,
            explicit_rng_activity=full_panel_explicit_rng_activity(),
            actual_readout_attempts=calls['readout_attempts'],actual_readout_enclosures_completed=calls['readout_completed'],
            deterministic_bootstrap_replays=6,completed_pair_checkpoints=768,completed_family_checkpoints=6,
            saved_synthetic_rows_checked=1536,full_panel_numeric_qualification_pass=numeric,
            q_reference_tolerance_pass=original['q_reference_tolerance_pass'],
            maximum_q_error_upper=original['maximum_q_error_upper'],
            maximum_q_error_exact_hex=original['maximum_q_error_exact_hex'],
            observed_full_panel_maximum_readout_enclosure_bound_upper=original['maximum_readout_error_upper'],
            observed_full_panel_maximum_readout_enclosure_bound_exact_hex=state['last_certificate']['cumulative_observed_maximum_readout_bound_exact_hex'],
            maximum_readout_bound_is_observed_full_panel_not_prefix_conservative_bound=True,
            ideal_q_decision_ambiguous=original['ideal_q_decision_ambiguous'],
            exact_bank_vs_float_decision_changes=original['exact_bank_vs_float_decision_changes'],
            field_qualification=original['field_qualification'],
            original_task_gates={r:result['task_admission'][r]['gates'] for r in V.C.PRIMARY},
            logical_unique_panel_core_calls=252034,actual_new_core_calls=0)
        if not numeric:raise ValueError('Full saved-data numerical qualification failed')
    except BaseException as error:
        typed.update(status='failed',error=type(error).__name__+': '+str(error))
        raise
    finally:
        typed.update(runtime_task_input_read_guard=dict(read_guard),
            elapsed_since_leaf_entry_seconds=time.monotonic()-entered,
            maximum_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            progress_counters=dict(calls),last_durable_pair=(state['last_certificate']['pair_index'] if state['last_certificate'] else None))
        if legacy_file.exists():
            with legacy_file.open('rb') as fd:os.fsync(fd.fileno())
            fsync_dir(legacy_file.parent)
        durable_json(output/'NUMERIC_COMPLETION.json',typed)
        print(json.dumps(dict(schema=typed['schema'],execution_id=EXECUTION_ID,status=typed['status'],
            counts_finalized=typed['counts_finalized'],full_panel_numeric_qualification_pass=typed.get('full_panel_numeric_qualification_pass',False))),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('freeze','freeze-sha256','output'):p.add_argument('--'+key,required=True)
    a=p.parse_args();run(a.freeze,a.freeze_sha256,a.output)
