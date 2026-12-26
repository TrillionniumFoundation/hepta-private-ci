"""Frozen repair/validation flow; no fitting after all-choice seal."""
from datetime import datetime,timezone
import json
import time
from execution_io import dump,sha
from prepare_case import prepare,load_train_only,identity
from public_inputs import prepare as prepare_public,prepare_dataset,load_test
from matched_fit import fit_case
from evaluate_frozen import network_class,evaluate,choose

def run(base,out,a,persist,start,np,torch):
    spec=json.loads((base/'reused/ASSET_SPEC.json').read_text());inputs=base/'inputs';receipts=[]
    try:
        assert [x['id'] for x in spec['cases']]==['MNIST_7_1001','FashionMNIST_9_1001','FashionMNIST_2_1001']
        a['phase']='public_input_preparation';persist()
        prep=prepare_public(inputs,spec,receipts);dump(out/'PUBLIC_INPUT_PREPARATION.json',prep)
        MLP32=network_class(base/'reused/original/train_small_models.py');train={};splits={}
        for dataset in ['MNIST','Fashion-MNIST']:
            train[dataset],_=load_train_only(inputs,dataset,spec)
            splits[dataset]=json.loads((base/'reused'/spec['split_files'][dataset]).read_text());p=splits[dataset]
            assert len(p['repair_indices'])==200 and len(p['validation_indices'])==(5979 if dataset=='MNIST' else 5980)
            assert not set(p['repair_indices']) & set(p['validation_indices'])
        results=[];states={};all_weights={};sealed={}
        for case in spec['cases']:
            if time.perf_counter()-start>450:raise TimeoutError('NEXT_CASE_RESOURCE_BOUND')
            folder=out/case['id'];a['phase']='capture:'+case['id'];persist()
            common=prepare(case['id'],inputs,folder)
            a['actual_full_model_forward_calls']+=common['full_model_calls'];a['common_feature_calls']+=common['feature_extractor_calls'];a['common_head_noop_calls']+=common['head_noop_calls']
            fit,weights=fit_case(folder,a,persist)
            assert fit['real_updates']==fit['eligible_real_update_ceiling'];a['eligible_update_ceiling']+=fit['eligible_real_update_ceiling']
            reloaded={}
            for name,item in fit['candidates'].items():
                path=folder/item['artifact'];assert sha(path.read_bytes())==item['artifact_SHA256']
                with np.load(path,allow_pickle=False) as bank:reloaded[name]=bank['classifier_weight'].copy()
                assert reloaded[name].tobytes()==weights[name].tobytes()
            path=inputs/'original'/case['path'];assert sha(path.read_bytes())==case['sha256']
            state=torch.load(path,map_location='cpu',weights_only=True);assert identity(state)==common['source_tensor_identity']
            images,labels=train[case['dataset']];p=splits[case['dataset']]
            rid=np.asarray(p['repair_indices']);vid=np.asarray(p['validation_indices'])
            a['phase']='fixed_validation:'+case['id'];persist()
            repair=evaluate(state,reloaded,images[rid],labels[rid],MLP32,folder,'repair')
            validation=evaluate(state,reloaded,images[vid],labels[vid],MLP32,folder,'validation')
            a['actual_full_model_forward_calls']+=repair['physical_full_model_forward_calls']+validation['physical_full_model_forward_calls']
            choices=choose(fit,validation)
            selection={'case':case['id'],'choices':choices,'logical_validation_slots':8,'test_access_started':False,
                       'physical_validation_states':validation['distinct_serialized_states']}
            dump(folder/'SELECTION.json',selection);a['selected_cases']+=1;persist()
            result={'case':case['id'],'source_tensor_identity':common['source_tensor_identity'],'radius':fit['radius'],
                    'pairs':fit['pairs'],'choices':choices,'repair':repair,'validation':validation,'fit_result':'FIT_RESULT.json'}
            results.append(result);states[case['id']]=state;all_weights[case['id']]=reloaded
            for path in [folder/'SELECTION.json',folder/'FIT_RESULT.json']+[folder/x['artifact'] for x in fit['candidates'].values()]:
                sealed[str(path.relative_to(out))]=sha(path.read_bytes())
        assert a['selected_cases']==3 and a['completed_Adam_updates']==a['eligible_update_ceiling']<=6144
        seal={'at_utc':datetime.now(timezone.utc).isoformat(),'files':sealed,'all12_family_choices_fixed':True,
              'logical_validation_slots':24,'test_access_started':False,'further_fitting_forbidden':True,
              'test_replay_menu':'source and all four frozen finals; selected references share these bytes; already exposed audit'}
        dump(out/'SELECTION_SEAL.json',seal);a['selection_seal_SHA256']=sha((out/'SELECTION_SEAL.json').read_bytes())
        a['phase']='exposed_test_repeat';a['test_access_started']=True;persist()
        for dataset in ['MNIST','Fashion-MNIST']:
            prepare_dataset(inputs,dataset,False,spec,receipts);images,labels=load_test(inputs,dataset,spec,np)
            for case,result in zip(spec['cases'],results):
                if case['dataset']!=dataset:continue
                for name,pin in sealed.items():assert sha((out/name).read_bytes())==pin,'SEALED_BYTES_CHANGED'
                replay=evaluate(states[case['id']],all_weights[case['id']],images,labels,MLP32,out/case['id'],'exposed_test_repeat')
                result['exposed_test_repeat']=replay;a['actual_full_model_forward_calls']+=replay['physical_full_model_forward_calls']
                a['test_replayed_cases']+=1;persist()
        dump(out/'RESULT.json',{'cases':results,'quality_scope':'already exposed official tests; no new independent generalization',
             'source_training_updates':0,'new_LLM_calls':0,'actual_Adam_updates':a['completed_Adam_updates'],
             'synthetic_Torch_updates':a['synthetic_Torch_updates'],'selection_seal_SHA256':a['selection_seal_SHA256']})
    finally:
        dump(out/'PUBLIC_DOWNLOAD_RECEIPTS_FINAL.json',receipts)
