"""Independent static-root CLI; original scientific sources and role table stay unchanged."""
import argparse
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from static_artifacts import (CORE_SHA,ENV_SHA,CORE_COMMIT,verify_sources,preparation,
                             prior_training,verify_stored_files,digest)
from static_policy import PROFILE,PLANS,MODEL_SHA,select
from static_ledger import aggregate


def run(args):
    started=time.perf_counter()
    root=Path(__file__).resolve().parent
    checked_sources=verify_sources(root,args.profile_source_sha256)
    sys.path.insert(0,str(root/'vendor/core'))
    from memory_bootstrap import bootstrap
    engine,original_admission=bootstrap(SimpleNamespace(
        freeze_commit=CORE_COMMIT,source_manifest_sha256=CORE_SHA,
        upstream_root=root/'vendor/upstream',environment_lock=root/'ENVIRONMENT_LOCK.json',
        environment_lock_sha256=ENV_SHA))
    from memory_store import Store
    from memory_restore import restore
    from memory_parameters import snapshot
    from memory_inputs import Bank,BANK_SHA
    from memory_codec import reward_corruption_check
    from static_runtime import execute,ExecutionFailure
    from static_score import score,panel,align_original_baselines
    store=Store(args.output,total_cap=32<<20,file_cap=3000,work_seconds=570)
    store.json('ADMISSION.json',{'profile':PROFILE,'phase':args.phase,
        'execution_identity':'ndu418-natural-static-root-local-first-v1',
        'profile_source_sha256':args.profile_source_sha256,
        'original_core_admission':original_admission,'model_sha256':MODEL_SHA,
        'source_files_verified':len(checked_sources),'both_splits_development':True,
        'colab_identity_claimed':False,'old_runner_modified':False})
    try:
        selected=None
        if args.phase=='eval':
            selected=prior_training(args.training_root,args.training_manifest_sha256,
                                    args.selection_sha256,args.profile_source_sha256)
            store.json('SELECTION_BINDING.json',{'training_manifest_sha256':args.training_manifest_sha256,
                'selection_sha256':args.selection_sha256,'selection':selected,
                'before_any_eval_observation':True,'evaluation_reselects':False})
        identity=preparation(args.preparation_root)
        parameters=restore(Path(args.preparation_root),'memory_anchor',identity,engine)
        frozen=snapshot(*parameters)
        if digest(frozen[0])!=identity:
            raise ValueError('Full 22-block original anchor words')
        store.write('model/anchor.words',frozen[0])
        store.json('model/anchor.json',frozen[1])
        bank=Bank(args.bank_root)
        observations=bank.observations(args.phase)
        context_order=list(range(8,16) if args.phase=='train' else range(8))
        if [o.index for o in observations]!=context_order:
            raise ValueError('Original complete ordered development split')
        setup_seconds=time.perf_counter()-started
        deliveries,failures={},{}
        generation_started=time.perf_counter()
        for plan in PLANS:
            deliveries[plan],failures[plan]=[],[]
            for observation in observations:
                prefix=f'plans/{plan}/context_{observation.index:02d}'
                store.check_time('actual new static request '+prefix)
                try:
                    value=execute(parameters[0],parameters[1],observation,plan,store,prefix)
                    deliveries[plan].append(value)
                    failures[plan].append(None)
                except ExecutionFailure as error:
                    deliveries[plan].append(None)
                    failures[plan].append({'completed':False,'context_index':observation.index,
                        'plan':plan,'error_type':error.original_type,'error_message':str(error),
                        'expected_fee_exact':error.ledger['paid_exact'],'paid_ledger':error.ledger})
            if snapshot(*parameters)!=frozen:
                raise ValueError('A static plan changed model words')
        generation_seconds=time.perf_counter()-generation_started
        if any(r['kind']=='reward-target' for r in bank.reads):
            raise AssertionError('Reward target accessed before complete generation seal')
        verify_stored_files(store)
        generation_files=store.json('GENERATION_FILE_MANIFEST.json',{'files':dict(store.files),
            'model_sha256':MODEL_SHA,'plans':list(PLANS),'context_order':context_order})
        generation_seal=store.json('GENERATION_SEAL.json',{
            'generation_file_manifest':generation_files,'deliveries_attempted':128,
            'completed_deliveries':sum(v is not None for values in deliveries.values() for v in values),
            'reward_target_reads_before_seal':0,'successful_payloads_frozen_before_scoring':True,
            'failed_delivery_receipts_also_retained':True,
            'input_access_before_seal':list(bank.reads),'seconds':generation_seconds})
        verify_stored_files(store)
        scoring_started=time.perf_counter()
        targets=bank.reward_targets(args.phase)
        for observed,target in zip(observations,targets):
            reward_corruption_check(observed.memories,target)
        scores,panels={},{}
        for plan in PLANS:
            records=[]
            for position,(delivery,target) in enumerate(zip(deliveries[plan],targets)):
                store.check_time('post-seal scoring '+plan)
                record=score(delivery,target) if delivery is not None else failures[plan][position]
                records.append(record)
                store.json(f'plans/{plan}/context_{context_order[position]:02d}/SCORE.json',record)
            scores[plan]=records
            panels[plan]=panel(records)
            store.json(f'plans/{plan}/PANEL.json',panels[plan])
        store.json('PANELS.json',panels)
        alignment=align_original_baselines(args.original_baseline_root,args.phase,deliveries,scores)
        store.json('ORIGINAL_BASELINE_ALIGNMENT.json',alignment)
        scoring_seconds=time.perf_counter()-scoring_started
        if args.phase=='train':
            selected={'decision':select(panels),'target_split':'train',
                'profile':PROFILE,'profile_source_sha256':args.profile_source_sha256,
                'model_sha256':MODEL_SHA,'bank_manifest_sha256':BANK_SHA,
                'context_order':context_order,'generation_seal':generation_seal,
                'all_sixteen_plans_retained':True,'eval_observation_access':0,
                'old_eight_candidate_gate_used':False,'both_splits_development':True}
            selection_identity=store.json('TRAIN_SELECTION.json',selected)
        else:
            selection_identity={'sha256':args.selection_sha256,
                                'identity_from_completed_training':True}
        result=finish_result(args,store,checked_sources,parameters,frozen,bank,deliveries,
            failures,panels,selected,selection_identity,generation_seal,alignment,
            context_order,started,setup_seconds,generation_seconds,scoring_seconds)
        store.json('COMPLETE.json',result)
        store.seal()
        print(json.dumps({'completed':True,'phase':args.phase,'selected_plan':result['selected_plan'],
            'all_deliveries_successful':result['all_deliveries_successful'],
            'wall_seconds':result['wall_seconds'],
            'file_manifest':digest((store.root/'FILE_MANIFEST.json').read_bytes())},sort_keys=True),flush=True)
    except Exception as error:
        store.json('FAILURE.json',{'phase':args.phase,'completed':False,'type':type(error).__name__,
            'message':str(error),'all_existing_outputs_retained':True,'automatic_retry':False})
        store.seal()
        raise


def finish_result(args,store,checked_sources,parameters,frozen,bank,deliveries,failures,
                  panels,selected,selection_identity,generation_seal,alignment,context_order,
                  started,setup_seconds,generation_seconds,scoring_seconds):
    from memory_parameters import snapshot
    ledgers=[]
    for plan in PLANS:
        for position,delivery in enumerate(deliveries[plan]):
            ledgers.append(delivery.receipt['ledger'] if delivery is not None
                           else failures[plan][position]['paid_ledger'])
    actual_work=aggregate(ledgers)
    completed=actual_work['completed_operations']
    all_successful=all(v is not None for values in deliveries.values() for v in values)
    if all_successful and (completed.get('begin',0)!=120
            or completed.get('initial_carry',0)!=120
            or any(completed.get(f'head_{m}',0)!=64 for m in range(4))
            or any(completed.get(f'compose_{m}',0)!=64 for m in range(4))):
        raise AssertionError('Actual complete new cohort work differs')
    if snapshot(*parameters)!=frozen:
        raise ValueError('Full 22-block model changed after scoring')
    bank.postcheck()
    if verify_sources(Path(__file__).resolve().parent,args.profile_source_sha256)!=checked_sources:
        raise ValueError('Frozen scientific sources changed during phase')
    store.json('INPUT_ACCESS.json',{'reads':bank.reads,'both_splits_development':True,
                                  'generation_seal':generation_seal})
    return {'schema':'natural-static-root-result-v1','completed':True,'phase':args.phase,
        'profile':PROFILE,'profile_source_sha256':args.profile_source_sha256,
        'model_sha256':MODEL_SHA,'model_all22_unchanged':True,'plans':list(PLANS),
        'context_order':context_order,'selection':selected,'selection_identity':selection_identity,
        'selected_plan':selected['decision']['selected_plan'],'eval_reselected':False,
        'all_deliveries_successful':all_successful,'generation_seal':generation_seal,
        'candidate_summaries':{plan:{k:v for k,v in p.items() if k!='contexts'} for plan,p in panels.items()},
        'actual_work':{**actual_work,'actor_calls':0,'continuation_calls':0,
                       'new_foundation_encoder_calls':0},
        'wall_seconds':time.perf_counter()-started,'shared_setup_seconds':setup_seconds,
        'generation_seconds':generation_seconds,'scoring_and_baseline_alignment_seconds':scoring_seconds,
        'shared_setup_and_offline_work_not_claimed_as_single_request_tariff':True,
        'original_baseline_alignment_passed':alignment['passed'],
        'both_splits_development':True,'general_nonentropic_recursive_ndu':False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--phase',required=True,choices=('train','eval'))
    for name in ('profile-source-sha256','bank-root','preparation-root','original-baseline-root','output'):
        p.add_argument('--'+name,required=True)
    for name in ('training-root','training-manifest-sha256','selection-sha256'):
        p.add_argument('--'+name)
    args=p.parse_args()
    prior=(args.training_root,args.training_manifest_sha256,args.selection_sha256)
    if args.phase=='eval' and not all(prior) or args.phase=='train' and any(prior):
        p.error('Exactly eval binds a complete immutable new training selection')
    run(args)


if __name__=='__main__':
    main()
