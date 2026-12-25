"""New PGD fits with immutable v2 direct bridge and identical validation gate."""
from datetime import datetime, timezone
import json
import time
from execution_io import dump, sha
from prepare_case import prepare, load_train_only, identity
from public_inputs import prepare as prepare_public, prepare_dataset, load_test
from evaluate_frozen import network_class, evaluate
from validation_contract import select
from fit_pgd import fit_case

def check_bridge(folder, split, pin, np):
    started=time.process_time();wall=time.perf_counter();checks=[]
    with np.load(folder/(split+'_predictions.npz'),allow_pickle=False) as bank:
        for key,expected in pin['prediction_bridge'][split]['arrays'].items():
            value=np.ascontiguousarray(bank[key])
            checks.append({'array':key,'shape_equal':list(value.shape)==expected['shape'],
                'dtype_equal':str(value.dtype)==expected['dtype'],'SHA256':sha(value.tobytes()),
                'byte_hash_equal':sha(value.tobytes())==expected['sha256']})
    receipt={'split':split,'checks':checks,'passed':all(c['shape_equal'] and c['dtype_equal'] and c['byte_hash_equal'] for c in checks),
             'new_model_calls':0,'CPU_seconds':time.process_time()-started,'wall_seconds':time.perf_counter()-wall}
    dump(folder/(split+'_V2_BRIDGE.json'),receipt)
    assert receipt['passed'],'ORIGINAL_F32_PREDICTION_BRIDGE_FAILED:'+pin['case']+':'+split
    return receipt

def run(base,out,a,persist,start,np,torch):
    spec=json.loads((base/'reused/ASSET_SPEC.json').read_text());protocol=json.loads((base/'PROTOCOL.json').read_text())
    inputs=base/'inputs';receipts=[];pins={x['case']:x for x in protocol['cases']}
    try:
        a['phase']='public_input_preparation';persist()
        prep=prepare_public(inputs,spec,receipts);dump(out/'PUBLIC_INPUT_PREPARATION.json',prep)
        MLP32=network_class(base/'reused/original/train_small_models.py');train={};splits={}
        for dataset in ['MNIST','Fashion-MNIST']:
            train[dataset],_=load_train_only(inputs,dataset,spec)
            splits[dataset]=json.loads((base/'reused'/spec['split_files'][dataset]).read_text())
        # All three actual repair H/T bridges pass before the first real update.
        for case in spec['cases']:
            a['phase']='capture_bridge:'+case['id'];persist();pin=pins[case['id']]
            common=prepare(case['id'],inputs,out/case['id'])
            a['actual_full_model_forward_calls']+=common['full_model_calls']
            a['common_feature_calls']+=common['feature_extractor_calls'];a['common_head_noop_calls']+=common['head_noop_calls']
            for key in ['checkpoint_SHA256','source_tensor_identity','H_F32_SHA256','T_F64_SHA256','diagnosed_row']:
                assert common[key]==pin[key],'CAPTURE_BRIDGE:'+case['id']+':'+key
            a['captured_and_bridged_cases']+=1;persist()
        assert a['captured_and_bridged_cases']==3 and a['completed_PGD_updates']==0
        results=[];states={};all_weights={};sealed={}
        for case in spec['cases']:
            if time.perf_counter()-start>450:raise TimeoutError('NEXT_CASE_RESOURCE_BOUND')
            pin=pins[case['id']];folder=out/case['id'];fit,weights=fit_case(base,folder,pin,a,persist)
            assert fit['new_PGD_updates']==fit['eligible_real_update_ceiling']
            a['eligible_update_ceiling']+=fit['eligible_real_update_ceiling']
            for name,item in fit['candidates'].items():
                assert sha((folder/item['artifact']).read_bytes())==item['artifact_SHA256']
                with np.load(folder/item['artifact'],allow_pickle=False) as bank:
                    assert weights[name].tobytes()==bank['classifier_weight'].tobytes()
            state=torch.load(inputs/'original'/case['path'],map_location='cpu',weights_only=True)
            assert identity(state)==pin['source_tensor_identity']
            images,labels=train[case['dataset']];split=splits[case['dataset']]
            rid=np.asarray(split['repair_indices']);vid=np.asarray(split['validation_indices'])
            a['phase']='fixed_validation:'+case['id'];persist()
            repair=evaluate(state,weights,images[rid],labels[rid],MLP32,folder,'repair')
            a['actual_full_model_forward_calls']+=repair['physical_full_model_forward_calls'];persist()
            repair_bridge=check_bridge(folder,'repair',pin,np)
            validation=evaluate(state,weights,images[vid],labels[vid],MLP32,folder,'validation')
            a['actual_full_model_forward_calls']+=validation['physical_full_model_forward_calls'];persist()
            val_bridge=check_bridge(folder,'validation',pin,np)
            choices={}
            for domain in ['full','row']:
                old_name=domain+'_direct';new_name=domain+'_PGD'
                choices[old_name]=pin['direct_candidates'][old_name]['choice']
                old_now=select(validation['metrics']['source']['confusion'],validation['metrics'][old_name]['confusion'],True)
                assert old_now['selected']==choices[old_name]['selected']
                choice=select(validation['metrics']['source']['confusion'],validation['metrics'][new_name]['confusion'],fit['pairs'][domain]['qualified'])
                choice['selected_state']='source' if choice['selected']=='source' else new_name
                choice['selected_weight_SHA256']=validation['metrics'][choice['selected_state']]['weight_SHA256']
                choices[new_name]=choice
            selection={'case':case['id'],'choices':choices,'logical_new_PGD_validation_slots':4,
                       'logical_retained_direct_validation_slots':4,'test_access_started':False,'retained_direct_not_reselected':True}
            dump(folder/'SELECTION.json',selection);a['selected_cases']+=1;persist()
            results.append({'case':case['id'],'radius':fit['radius'],'pairs':fit['pairs'],'choices':choices,
                            'repair':repair,'validation':validation,'repair_bridge':repair_bridge,'validation_bridge':val_bridge})
            states[case['id']]=state;all_weights[case['id']]=weights
            for path in [folder/'SELECTION.json',folder/'FIT_RESULT.json']+[folder/x['artifact'] for x in fit['candidates'].values()]:
                sealed[str(path.relative_to(out))]=sha(path.read_bytes())
        assert a['completed_PGD_updates']==a['eligible_update_ceiling']<=6144
        seal={'at_utc':datetime.now(timezone.utc).isoformat(),'files':sealed,'new_PGD_choices':6,'retained_direct_choices':6,
              'logical_new_PGD_validation_slots':12,'logical_retained_direct_validation_slots':12,'test_access_started':False,
              'further_fitting_forbidden':True,'test_previously_exposed':True}
        dump(out/'SELECTION_SEAL.json',seal);a['selection_seal_SHA256']=sha((out/'SELECTION_SEAL.json').read_bytes())
        a['phase']='exposed_test_repeat';a['test_access_started']=True;persist()
        for dataset in ['MNIST','Fashion-MNIST']:
            prepare_dataset(inputs,dataset,False,spec,receipts);images,labels=load_test(inputs,dataset,spec,np)
            for case,result in zip(spec['cases'],results):
                if case['dataset']!=dataset:continue
                for name,pin_hash in sealed.items():assert sha((out/name).read_bytes())==pin_hash,'SEALED_BYTES_CHANGED'
                replay=evaluate(states[case['id']],all_weights[case['id']],images,labels,MLP32,out/case['id'],'exposed_test_repeat')
                a['actual_full_model_forward_calls']+=replay['physical_full_model_forward_calls'];persist()
                bridge=check_bridge(out/case['id'],'exposed_test_repeat',pins[case['id']],np)
                result['exposed_test_repeat']=replay;result['test_bridge']=bridge;a['test_replayed_cases']+=1;persist()
        dump(out/'RESULT.json',{'cases':results,'quality_scope':'Previously exposed official tests; post-v2 geometry correction, no new holdout',
             'actual_PGD_updates':a['completed_PGD_updates'],'new_direct_solves':0,'new_Adam_updates':0,'source_training_updates':0,
             'new_LLM_calls':0,'synthetic_Torch_updates':a['synthetic_Torch_updates'],'selection_seal_SHA256':a['selection_seal_SHA256']})
    finally:
        dump(out/'PUBLIC_DOWNLOAD_RECEIPTS_FINAL.json',receipts)
