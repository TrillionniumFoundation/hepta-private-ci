#!/usr/bin/env python3
"""Independent read-only case/gate assessment of the one original80 run.

Written after the high-level negative outcomes were known. All thresholds,
data and arm order come from the earlier frozen protocol. Does not import
the producer evaluator, execute a model, or change/choose a candidate.
"""
import argparse
from decimal import Decimal
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
FROZEN=ROOT/'rocm_evaluation/semantic_frozen_v2_from_attempt003'
EXPECTED={
    'HOST_RESULT.json':'f7cf6baf08397e79a9f34a3f9884ed3b0ca5202b5ca19059c18f32f363b211bd',
    'BOOTSTRAP_RESULT.json':'364c216ec787caa5146ba17b9bf49fb08877e8983b213a8838f773b337aa9ea4',
    'EVALUATION_RESULT.json':'f811ba554403b03b89c0f4ff23cb2fac4f5d6aea227fc8cb4d1fb53f20e3c87a',
    'SEMANTIC_EVIDENCE_MANIFEST.json':'3839560c4f900dee63c60acd485723aecaa6b55ebcb4dcfa26a9d4c40baecb17',
}
LOCK_SHA='875ef8232f19ace9e5bd7e02289f2c0592b504cf565b73cd1dfbc42980cea580'
CONTRACT_SHA='e583aa42c56c1e0255f5275f000972c7ba73d5eb04ca8eb5801bbef3b6ebccec'

def need(ok,message):
    if not ok:raise ValueError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pairs(rows):
    result={}
    for key,value in rows:
        need(key not in result,'Duplicate JSON member');result[key]=value
    return result
def parse(raw):
    def bad(x):raise ValueError('Nonfinite JSON scalar: '+x)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def number(value):
    need(type(value) in (int,float) and math.isfinite(value),'Finite reported number')
    return Decimal(str(value))
def integer(value,maximum):
    need(type(value) is int and 0<=value<=maximum,'Bounded exact count');return value
def digest_text(value):
    need(type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value),'SHA256 text')
def reduce_cases(cases):
    return {'count':len(cases),'exact_answer_and_eos':sum(c['exact'] for c in cases),
            'first_token_matches':sum(c['first'] for c in cases)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();raw={name:(args.evidence/name).read_bytes() for name in EXPECTED}
    for name,value in raw.items():need(sha(value)==EXPECTED[name],'Exact collected original: '+name)
    obj={name:parse(value) for name,value in raw.items()}
    host=obj['HOST_RESULT.json'];boot=obj['BOOTSTRAP_RESULT.json'];evaluation=obj['EVALUATION_RESULT.json']
    manifest=obj['SEMANTIC_EVIDENCE_MANIFEST.json']
    lock_raw=(FROZEN/'package/EXECUTION_LOCK.json').read_bytes();need(sha(lock_raw)==LOCK_SHA,'Exact execution lock')
    lock=parse(lock_raw);protocol=lock['protocol'];arms=tuple(protocol['arms']);names=('parent',)+arms
    contract_raw=(FROZEN/'SEMANTIC_RUNTIME_CONTRACT_v3.json').read_bytes()
    need(sha(contract_raw)==CONTRACT_SHA,'Exact already-authorized once contract');contract=parse(contract_raw)
    data_raw=(FROZEN/'package'/lock['roles']['data']).read_bytes()
    need(sha(data_raw)==contract['frozen_data_sha256'],'Original frozen80 content');data=parse(data_raw)
    need(arms==('pure_KL','minnorm_numeric','minnorm_95_pureKL_05','margin_preservation'),'All original arms in fixed order')
    need(host['schema']==protocol['schema'] and boot['schema']==contract['bootstrap_schema'],'Explicit ROCm schemas')
    need(host['execution_complete'] is True and host['integrity_passed'] is True and not host['failures'],
         'Actual host and final integrity complete')
    need(boot['execution_complete'] is True and boot['science_exit_code']==0 and boot['failure'] is None
         and not boot['cleanup_failures'],'Actual bootstrap including postguards complete')
    for key in ('source_guard_before_import','dependency_guard_before_host_import','tokenizer_copy_unchanged',
                'frozen_inputs_unchanged','wrapper_helpers_contract_and_input_zip_unchanged','once_only_fence_unchanged'):
        need(boot[key] is True,'Actual bootstrap guard: '+key)
    need(host['frozen_inputs_unchanged'] is True and host['parent_tensors_unchanged'] is True
         and host['parent_before']==host['parent_after'],'Original frozen inputs and learned tensors unchanged')
    need(host['environment']==lock['execution_profile'],'Same qualified real ROCm numeric environment')
    hierarchy=boot['resource_limits']['hierarchy'];cpu=[];memory=[]
    for row in hierarchy:
        if row.get('memory.max','max')!='max':memory.append(int(row['memory.max']))
        quota,period=row.get('cpu.max','max 1').split()
        if quota!='max':cpu.append((int(quota),int(period)))
    need(memory and 0<min(memory)<=6<<30 and any(0<q<=period for q,period in cpu),
         'Actual inherited one-CPU and6GiB cgroup bounds')
    binding=host['rocm_qualification_binding']
    need(binding['qualification_report_sha256']==lock['files'][lock['roles']['rocm_qualification']]['sha256']
         and binding['all_four_complete_candidate_closures_match'] is True
         and binding['shared_source_runtime_environment_transport_closures_match'] is True,
         'Complete actual176 qualification still bound')
    need(boot['runtime_contract']['contract_sha256']==CONTRACT_SHA
         and boot['runtime_contract']['wrapper_sha256']==contract['wrapper_sha256'],'Exact reviewed wrapper identity')
    fence=boot['once_only_fence'];content=fence['content']
    need(content['namespace']==contract['once_only_fence'] and content['execution_lock_sha256']==LOCK_SHA
         and content['runtime_contract_sha256']==CONTRACT_SHA,'Attempt-independent original80 fence identity')
    need(all(fence[k] is True for k in ('file_fsync_completed','parent_directory_fsync_completed','durable_created_before_dispatch')),
         'Durable marker precedes any dispatch')
    fence_raw=(json.dumps(content,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    need(sha(fence_raw)==fence['sha256'] and len(fence_raw)==fence['bytes'],'Exact reservation recorded bytes')
    need(boot['HOST_RESULT.json']['sha256']==EXPECTED['HOST_RESULT.json']
         and boot['EVALUATION_RESULT.json']['sha256']==EXPECTED['EVALUATION_RESULT.json']
         and host['evaluation_result_sha256']==EXPECTED['EVALUATION_RESULT.json'],
         'Independent host/outer/result hash joins')
    need(boot['evidence_manifest_sha256']==EXPECTED['SEMANTIC_EVIDENCE_MANIFEST.json'],
         'Original evidence manifest bound by completed bootstrap')
    indexed={r['path']:r for r in manifest['files']}
    need(len(indexed)==len(manifest['files']) and manifest['complete_inventory'] is True,
         'Unique producer-complete raw manifest')
    for name in ('HOST_RESULT.json','EVALUATION_RESULT.json'):
        need(indexed[name]['sha256']==EXPECTED[name] and indexed[name]['bytes']==len(raw[name]),'Raw report in science inventory')
    qa={};cases_by_panel={};trace_count=0
    need(set(evaluation['qa'])=={'original','train_rewrites','seen_rewrites','fresh_rewrites'},'All four frozen QA panels')
    for panel in ('original','train_rewrites','seen_rewrites','fresh_rewrites'):
        need(set(evaluation['qa'][panel])==set(names),'All parent/four arms in each QA panel')
        qa[panel]={};cases_by_panel[panel]={}
        expected=data[panel]
        for name in names:
            reported=evaluation['qa'][panel][name];cases=reported['cases']
            need(len(cases)==len(expected),'Exact frozen QA row extent')
            fresh=[]
            for i,(case,row) in enumerate(zip(cases,expected)):
                for key in ('fact','family','prompt','expected_ids'):need(case[key]==row[key],'Frozen QA identity: '+key)
                ids=case['prompt_ids'];generated=case['generated_ids']
                need(type(ids) is list and 0<len(ids)<=protocol['maximum_input_context_tokens'],'Frozen prompt token extent')
                need(type(generated) is list and 0<len(generated)<=protocol['max_new_tokens'],'Frozen generation extent')
                for token in ids+generated:integer(token,50303)
                if 'ids' in row:need(ids==row['ids'],'Old exact tokenization preserved')
                need(0 not in generated[:-1],'Generation stops at first EOS')
                exact=generated==row['expected_ids'];first=generated[0]==row['expected_ids'][0]
                need(type(case['exact_answer_and_eos']) is bool and case['exact_answer_and_eos']==exact
                     and type(case['first_token_matches']) is bool and case['first_token_matches']==first,
                     'Recomputed per-case exact answer/EOS and first token')
                trace=case['trace'];need(len(trace)==len(generated),'One trace per emitted token')
                for j,step in enumerate(trace):
                    prefix=ids+generated[:j]
                    key=sha(json.dumps(prefix,separators=(',',':')).encode())
                    need(step['parent_cache_key']==key and step['token']==generated[j],'Actual autoregressive prefix trace identity')
                    integer(step['parent_argmax'],50303);digest_text(step['candidate_logits_f64_sha256'])
                    if name=='parent':need(step['token']==step['parent_argmax'],'Parent greedy trace self-consistency')
                    trace_count+=1
                fresh.append({'index':i,'fact':case['fact'],'family':case['family'],'exact':exact,'first':first,
                    'generated_ids':generated,'generated_text':case['generated_text'],'expected_ids':row['expected_ids'],
                    'prompt':row['prompt'],'correct_first_but_not_exact':first and not exact,
                    'first_token_mismatch':not first})
            sums=reduce_cases(fresh)
            need(all(reported[k]==v and type(reported[k]) is int for k,v in sums.items()),'Recomputed QA aggregate')
            families={f:reduce_cases([c for c in fresh if c['family']==f]) for f in sorted({c['family'] for c in fresh})}
            facts={str(f):reduce_cases([c for c in fresh if c['fact']==f]) for f in sorted({c['fact'] for c in fresh})}
            need(reported['by_family']==families and reported['by_fact']==facts,'Every family/fact aggregate recomputed')
            qa[panel][name]={**sums,'by_family':families,'by_fact':facts,
                'correct_first_but_not_exact':sum(c['correct_first_but_not_exact'] for c in fresh),
                'first_token_mismatch':sum(c['first_token_mismatch'] for c in fresh)}
            cases_by_panel[panel][name]=fresh
    panels={}
    need(set(evaluation['panels'])=={'fresh_rewrites','fresh_neighbors','fresh_neutral',
        'seen_rewrites','seen_neighbors','seen_neutral'},'All six fixed diagnostic panels')
    for panel,block in evaluation['panels'].items():
        need(panel in ('fresh_rewrites','fresh_neighbors','fresh_neutral','seen_rewrites','seen_neighbors','seen_neutral'),
             'Original panel only')
        n=len(data[panel])*(2 if panel.endswith('_neighbors') else 1)
        need(len(block['parent_context_keys'])==n and set(block['arms'])==set(arms),'Complete original panel/arm shape')
        panels[panel]={}
        for arm in arms:
            r=block['arms'][arm];count=integer(r['argmax_agreement_count'],n)
            need(r['contexts']==n and r['vocabulary']==50304 and r['full_group_KL_verified_rows']==n,
                 'Panel extent and whole-vocabulary declaration')
            need(r['argmax_agreement']==count/n,'Panel agreement equals reported integer count')
            need(0<=number(r['full_group_kl_max_abs_error'])<=number(protocol['group_full_kl_absolute_tolerance']),
                 'Producer group/full numeric-integrity tolerance')
            target='panels/'+r['arrays']['path']
            need(indexed[target]['sha256']==r['arrays']['sha256'],'Panel raw array manifest identity')
            panels[panel][arm]={'contexts':n,'mean_kl':str(number(r['mean_kl'])),'min_kl':str(number(r['min_kl'])),
                'max_kl':str(number(r['max_kl'])),'argmax_agreement_count':count,'argmax_changed_count':n-count,
                'argmax_agreement':str(number(r['argmax_agreement'])),
                'novel_edited_answer_argmax_intrusions':r.get('novel_edited_answer_argmax_intrusions'),
                'eos_probability_mean':str(number(r['eos_probability_mean']))}
    gates={}
    general=protocol['prospective_generalization_gate'];retain=protocol['prospective_retention_gate']
    for arm in arms:
        replication=(qa['original'][arm]['exact_answer_and_eos']==protocol['finite_replication_gate']['original_exact_answer_and_EOS']
            and qa['train_rewrites'][arm]['exact_answer_and_eos']==protocol['finite_replication_gate']['train_rewrites_exact_answer_and_EOS'])
        q=qa['fresh_rewrites'][arm]
        need(q['count']==32 and len(q['by_family'])==4,'Fixed four-family32-row design')
        generalizes=q['exact_answer_and_eos']>=general['fresh_exact_answer_and_EOS_at_least'] and all(
            r['exact_answer_and_eos']>=general['each_template_family_at_least'] for r in q['by_family'].values())
        retention=True
        for panel in ('fresh_neighbors','fresh_neutral'):
            r=panels[panel][arm]
            retention=retention and Decimal(r['mean_kl'])<=number(retain['each_fresh_neighbor_and_neutral_mean_KL_at_most'])
            retention=retention and Decimal(r['argmax_agreement_count'])/r['contexts']>=number(
                retain['each_fresh_neighbor_and_neutral_argmax_agreement_at_least'])
        retention=retention and panels['fresh_neighbors'][arm]['novel_edited_answer_argmax_intrusions']<=retain[
            'fresh_neighbor_novel_edited_answer_argmax_intrusions_at_most']
        gates[arm]={'training_replication':replication,'prospective_generalization':generalizes,
            'prospective_retention':retention,'all_three_finite_gates':replication and generalizes and retention,
            'training_calibration_gate_already_failed':arm=='minnorm_numeric'}
    need(gates==evaluation['predeclared_gate_outcomes']==host['predeclared_gate_outcomes']==boot['predeclared_gate_outcomes'],
         'Every original gate recomputed without importing producer outcomes')
    cost=evaluation['cost'];need(cost==host['cost']==boot['evaluation_cost'],'Consistent actual cost report')
    integer(cost['parent_forward_attempts'],protocol['max_parent_forward_attempts'])
    need(cost['parent_forwards_completed']==cost['parent_forward_attempts'],'All attempted parent forwards completed')
    integer(cost['parent_input_tokens'],protocol['max_parent_input_tokens_attempted'])
    integer(cost['native_model_attempts'],protocol['max_native_model_calls'])
    need(number(cost['elapsed_scientific_seconds'])<=number(protocol['max_scientific_seconds']),
         'Actual completed science fits unchanged450-second ceiling')
    need(cost['new_optimization_calls']==cost['new_derivative_calls']==host['new_optimizer_calls']==host['new_derivative_calls']==0,
         'No fitting or derivatives during original80 run')
    fresh=cases_by_panel['fresh_rewrites'];pairwise={}
    for left,right in itertools.combinations(arms,2):
        a=fresh[left];b=fresh[right];ea={r['index'] for r in a if not r['exact']};eb={r['index'] for r in b if not r['exact']}
        pairwise[left+' / '+right]={'same_full_generated_ids_count':sum(x['generated_ids']==y['generated_ids'] for x,y in zip(a,b)),
            'same_first_token_count':sum(x['generated_ids'][0]==y['generated_ids'][0] for x,y in zip(a,b)),
            'shared_exact_failures':len(ea&eb),'union_exact_failures':len(ea|eb),
            'different_exact_failure_indices':sorted(ea^eb)}
    per_row=[]
    for i,row in enumerate(data['fresh_rewrites']):
        per_row.append({'index':i,'fact':row['fact'],'family':row['family'],'prompt':row['prompt'],
            'expected_answer':row['answer'],'expected_ids':row['expected_ids'],
            'by_arm':{name:{k:fresh[name][i][k] for k in ('exact','first','generated_ids','generated_text',
                'correct_first_but_not_exact','first_token_mismatch')} for name in names}})
    report={'schema':'hepta-original80-independent-case-and-gate-review-v1',
        'all_case_and_gate_integrity_checks_passed':True,'input_original_report_sha256':EXPECTED,
        'parser_written_after_high_level_aggregate_known':True,'frozen_thresholds_or_weights_changed':False,
        'execution_lock_sha256':LOCK_SHA,'runtime_contract_sha256':CONTRACT_SHA,
        'frozen_data_sha256':contract['frozen_data_sha256'],'once_marker_sha256':fence['sha256'],
        'qa_case_rows_checked':sum(len(v) for p in cases_by_panel.values() for v in p.values()),
        'autoregressive_trace_steps_checked':trace_count,'qa_recomputed':qa,'reported_panel_metrics_identity_checked':panels,
        'predeclared_gates_independently_recomputed':gates,'actual_scientific_cost':cost,
        'fresh_pairwise_error_patterns':pairwise,'all_fresh_rows':per_row,
        'all_four_same_generated_ids_count':sum(len({tuple(fresh[a][i]['generated_ids']) for a in arms})==1 for i in range(32)),
        'all_four_fail_exact_count':sum(all(not fresh[a][i]['exact'] for a in arms) for i in range(32)),
        'all_four_fail_first_token_count':sum(all(not fresh[a][i]['first'] for a in arms) for i in range(32)),
        'raw_evidence_declared_files':len(indexed),'raw_evidence_declared_bytes':manifest['raw_bytes'],
        'complete_raw_archives_independently_recovered':False,
        'panel_kl_recomputed_from_raw_logit_or_native_arrays_in_this_review':False,
        'new_model_forward_or_training_calls':0,'new_original80_execution':False,
        'inference_limits':[
            'Exact first-token mismatch is an operational token failure, not by itself proof of absent semantic knowledge.',
            'Correct first token with failed answer+EOS isolates a later/termination mismatch on the observed trajectory.',
            'Later wrong tokens after a wrong first token do not independently identify a causal autoregressive failure.',
            'Eight authored facts and four templates are not32 independent new facts or a sampled natural corpus.',
            'All earlier calibration qualifications and local optimization proofs remain distinct from these fresh empirical gates.',
            'Raw array numerical and complete custody reviews remain separate; small-report consistency is not a hostile-issuer proof.'
        ]}
    with args.out.open('x') as stream:stream.write(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps({'checked_cases':report['qa_case_rows_checked'],'checked_trace_steps':trace_count,
        'fresh_QA':{arm:{k:v for k,v in qa['fresh_rewrites'][arm].items() if k!='by_fact'} for arm in arms},
        'fresh_neighbors':panels['fresh_neighbors'],
        'fresh_neutral':panels['fresh_neutral'],'gates':gates,'all_four_same_generated_ids_count':report['all_four_same_generated_ids_count'],
        'all_four_fail_exact_count':report['all_four_fail_exact_count'],
        'all_four_fail_first_token_count':report['all_four_fail_first_token_count']},indent=2,ensure_ascii=False))

if __name__=='__main__':main()
