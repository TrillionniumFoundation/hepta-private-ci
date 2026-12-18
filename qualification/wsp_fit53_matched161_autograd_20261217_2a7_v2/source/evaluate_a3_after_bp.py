"""Fixed direct-A3 comparison only after irrevocable BP experiment finalization."""
import json,traceback
from evidence_io import save,sha,canonical
from tensor_io import from_safetensors,physical_template
from replay import replay_candidate,word_equal

def file_manifest(directory):
    return [{'path':str(f.relative_to(directory)),'bytes':f.stat().st_size,'sha256':sha(f.read_bytes())}
        for f in sorted(directory.rglob('*')) if f.is_file()]

def finalize_bp(out,arm,cost):
    raw=(out/'ARM_RESULT.json').read_bytes()
    if json.loads(raw)!=json.loads(canonical(arm)):raise ValueError('complete BP selection identity')
    frozen={'schema':'matched161-bp-finalization-before-direct-comparator-v2',
        'ARM_RESULT_sha256':sha(raw),'all_existing_BP_and_migration_files':file_manifest(out),
        'BP_cost_at_finalization':cost.copy(),'further_training_or_CE_updates_permitted':False,
        'candidate_selection_is_final':True,'comparator_cannot_modify_BP_gate_or_selection':True}
    pin=save(out/'BP_FINALIZATION.json',frozen);return pin

def evaluate_fixed_a3(root,out,worlds,Actor,carrier,p,cost,budget,ledger):
    final_raw=(out/'BP_FINALIZATION.json').read_bytes();final=json.loads(final_raw)
    if final['further_training_or_CE_updates_permitted'] is not False:raise ValueError('BP finalization required')
    if sha((out/'ARM_RESULT.json').read_bytes())!=final['ARM_RESULT_sha256']:raise ValueError('selection changed')
    d=out/'same_platform_directA3';d.mkdir(exist_ok=False)
    a3cost={'candidate_actor_calls':0,'fresh_value_passes':0,'fresh_value_updates':0}
    cost['directA3_after_BP']=a3cost
    try:
        budget();path=root/'inputs/eval_only/directA3.safetensors';raw=path.read_bytes()
        if sha(raw)!=p['model_sha256']['directA3_eval_only'] or len(raw)!=17592:raise ValueError('frozen direct A3 pin')
        ledger.append({'path':str(path.relative_to(root)),'bytes':len(raw),'sha256':sha(raw),
            'role':'eval-only-after-BP-finalization','BP_FINALIZATION_sha256':sha(final_raw)})
        model=from_safetensors(carrier,path,p['model_sha256']['directA3_eval_only'])
        if canonical(physical_template(model))!=canonical(physical_template(carrier)):raise ValueError('A3 template')
        if any(not word_equal(model['network'][k],carrier['network'][k]) for k in ('w1','b1')):raise ValueError('A3 fixed R body')
        r=d/'replay';r.mkdir(exist_ok=False)
        limits={'candidate_actor_calls':71433,'value_passes':322,'value_updates':142866}
        _,_,quality=replay_candidate(worlds,Actor,model,r,a3cost,limits,budget)
        result={'status':'completed','candidate_sha256':sha(raw),'quality':quality,'cost':a3cost,
            'BP_FINALIZATION_sha256':sha(final_raw),'selection_or_training_effect':False,
            'same_target_platform_original_Actor_and_exact_known_laws':True,
            'source_A3_selected_before_this_BP_experiment':True}
    except BaseException as e:
        result={'status':'comparator_failed_or_budget_exhausted','type':type(e).__name__,'message':str(e),
            'traceback':traceback.format_exc(),'cost':a3cost,'BP_FINALIZATION_sha256':sha(final_raw),
            'BP_results_remain_frozen_and_retained':True,'no_retry':True}
    for row in final['all_existing_BP_and_migration_files']:
        path=out/row['path'];raw=path.read_bytes()
        if (len(raw),sha(raw))!=(row['bytes'],row['sha256']):raise ValueError('BP artifact changed after finalization')
    if (out/'BP_FINALIZATION.json').read_bytes()!=final_raw:raise ValueError('BP finalization changed')
    save(d/'RESULT.json',result);return result

