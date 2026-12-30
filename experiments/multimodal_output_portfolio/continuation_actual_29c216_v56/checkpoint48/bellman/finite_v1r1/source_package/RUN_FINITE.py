"""One finite synthetic host qualification; 8 graphs and all legal policies."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import shutil
import sys
import traceback

PACKAGE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(PACKAGE/'source'),str(PACKAGE/'saved')]
from finite_runtime import ROOT,Budget,Writer,pin,plain,source_check
from finite_io import dumps,loads


def negative(case,result,kind):
    bad=deepcopy(result)
    if kind=='optimal_children_substituted':
        bad['own']['actions']['r0']['flow:U']=deepcopy(bad['optimal']['actions']['r0']['flow:U'])
    elif kind=='unselected_action_omitted':del bad['own']['actions']['r0']['reset']
    elif kind=='residual_forged_zero':bad['residuals_from_all_own_children']['r0']=(F(0),F(0))
    elif kind=='error_bound_forged_zero':bad['node_error_bounds']['r0']=F(0)
    elif kind=='reset_discounted':bad['continuation_bounds']['r0']['reset']['value']*=F(4,5)
    elif kind=='lp_physical_law_substituted':
        lp=bad['continuation_bounds']['r0']['flow:U']['lp'];lp['weights']=lp['p']
        lp['value']=sum(p*e for p,e in zip(lp['p'],lp['errors']))
    elif kind=='sixteenth_atom_omitted':
        q=bad['own']['actions']['r0']['flow:U'];q['children']=q['children'][:-1]
    elif kind=='reset_charged_entry':
        q=bad['own']['actions']['r0']['reset'];q['value']=tuple(v-F(1,2000) for v in q['value'])
    elif kind=='flow_tariff_moved':
        q=bad['own']['actions']['r0']['flow:U'];q['value']=tuple(v+F(1,1000) for v in q['value'])
    elif kind=='invalid_square_root_lower':
        p=bad['own']['actions']['r0']['flow:U']['risk']['low_point']
        p['square_root']=(p['square_root'][0]+F(1,64),p['square_root'][1])
    elif kind=='root_prefix_omitted':
        bad['own']['root_values_after_prefix']=tuple(bad['own']['values'][r] for r in ('r0','r1'))
    elif kind=='request_weights_changed':bad['own']['initial']['low_point']['p']=(F(3,4),F(1,4))
    elif kind=='encoder_conflict_erased':
        record=next(a for a in bad['feature_aliases'] if a['nodes']==('r0','r1'))
        record['eta']=(F(0),F(0));record['strict_no_common_optimal_action']=False
    elif kind=='continuous_optimum_overclaimed':bad['continuous_parameter_optimum_claimed']=True
    elif kind=='tie_changed_old_action':bad['interval_safe_policy']['r0']='stop'
    elif kind=='whole_policy_domain_missing':del bad['whole_policy_domain']['values']['l15']
    elif kind=='bool_variance_alias':bad['own']['actions']['b0']['flow:U']['risk']['low_point']['variance']=False
    elif kind=='bool_radical_alias':bad['own']['actions']['b0']['flow:U']['risk']['low_point']['radical']=True
    else:raise ValueError('Unknown predeclared negative')
    return bad


NEGATIVES=(('all_action_own_children','optimal_children_substituted'),
 ('all_action_own_children','unselected_action_omitted'),
 ('all_action_own_children','residual_forged_zero'),
 ('all_action_own_children','error_bound_forged_zero'),('shared_reset','reset_discounted'),
 ('skew_probability','lp_physical_law_substituted'),
 ('all_action_own_children','sixteenth_atom_omitted'),('shared_reset','reset_charged_entry'),
 ('all_action_own_children','flow_tariff_moved'),('all_action_own_children','invalid_square_root_lower'),
 ('all_action_own_children','root_prefix_omitted'),('all_action_own_children','request_weights_changed'),
 ('alias_opposite_reset','encoder_conflict_erased'),('equal_stops','continuous_optimum_overclaimed'),
 ('reset_exact_tie','tie_changed_old_action'),('equal_stops','whole_policy_domain_missing'),
 ('equal_stops','bool_variance_alias'),('equal_stops','bool_radical_alias'))


def semantic_checks(graph,result,enumerated):
    own=result['own']['initial']['value'];optimal=result['optimal']['initial']['value']
    ref=enumerated['optimal_initial']
    if not (ref[0]<=optimal[1] and optimal[0]<=ref[1]):raise ValueError('Exhaustive optimum mismatch')
    current=next(r for r in enumerated['policies'] if r['policy']==graph['policy'])
    if not (current['initial'][0]<=own[1] and own[0]<=current['initial'][1]):
        raise ValueError('Independent current-policy mismatch')
    for policy in enumerated['policies']:
        if any(policy['values'][k][0]>result['optimal']['values'][k][1] for k in graph['nodes']):
            raise ValueError('A legal policy exceeds the alleged optimum enclosure')
    case=graph['case'];checks={}
    if case in ('equal_stops','reset_exact_tie'):
        checks['exact_zero_gap']=result['initial_gap_interval']==(F(0),F(0))
        checks['ties_keep_original_policy']=result['interval_safe_policy']==graph['policy']
    if case=='all_action_own_children':
        checks['own_and_optimal_child_backups_differ']=result['own']['actions']['r0']['flow:U']!=result['optimal']['actions']['r0']['flow:U']
        checks['positive_initial_gap']=result['initial_gap_interval'][0]>0
    if case=='alias_opposite_reset':
        checks['strict_local_alias_conflict']=any(x['nodes']==('r0','r1') and x['eta'][0]>0 for x in result['feature_aliases'])
        checks['strict_enumerated_feature_gap']=enumerated['feature_gap'][0]>0
    if case=='shared_reset':
        checks['reset_error_coefficient_one']=result['node_error_bounds']['r0']==result['node_error_bounds']['r1']==result['node_error_bounds']['b0']>0
    if case=='unreachable_local_improvement':
        checks['strict_local_change']=bool(result['strict_local_changes'])
        checks['no_global_change']=result['improved']['initial']['value']==own
        checks['exact_global_optimality']=result['initial_gap_interval']==(F(0),F(0))
    if case=='skew_probability':
        lp=result['continuation_bounds']['r0']['flow:U']['lp']
        checks['probability_sensitive_bound_is_tighter']=lp['value']<max(lp['errors'])
    if not all(checks.values()):raise ValueError('Declared semantic case failed: '+case)
    return {'case':case,'checks':checks,'policies':enumerated['complete_policy_count'],
            'all_enumerated_policies_checked':True,'initial_gap_interval':result['initial_gap_interval'],
            'feature_gap':enumerated['feature_gap']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-manifest-sha256',required=True);args=parser.parse_args()
    budget=Budget();writer=None;error=None;result=None;archive=None;preservation=[]
    before=source_check(PACKAGE,args.source_manifest_sha256)
    if PACKAGE!=ROOT/'source_package':raise ValueError('Exact task-owned source root')
    writer=Writer(ROOT/'run_v1',budget)
    try:
        if shutil.disk_usage(ROOT).free<128<<20:raise ValueError('Finite evidence disk reserve')
        writer.raw('REQUEST.json',plain({'argv':sys.argv,'source_manifest':before['manifest'],
            'provider':'host','host':'rog','cloud_execution_claimed':False,'automatic_retry':False}))
        writer.raw('SOURCE_BEFORE.json',plain(before))
        writer.raw('SOURCE_ORIGINALS.zip',(ROOT/'SOURCE_ORIGINALS.zip').read_bytes())
        writer.raw('RESOURCE_BEFORE.json',plain(budget.record()))
        from finite_control import analyze
        from finite_cases import fixtures
        from verify_control import verify
        from reference_enumeration import enumerate_all
        data={};positive=[];semantic=[]
        for i,graph in enumerate(fixtures()):
            budget.check();stem='CASE%02d'%i
            raw=dumps(graph);writer.raw(stem+'.INPUT.json',raw);input_copy=loads(raw)
            analysis=analyze(input_copy);raw=dumps(analysis)
            writer.raw(stem+'.ANALYSIS.json',raw);saved=loads(raw)
            if dumps(saved)!=raw:raise ValueError('Exact durable rational round trip')
            checked=verify(input_copy,saved);writer.raw(stem+'.CHECKS.json',dumps(checked))
            budget.check();exhaustive=enumerate_all(input_copy)
            writer.raw(stem+'.ENUMERATION.json',dumps(exhaustive))
            qualification=semantic_checks(input_copy,saved,exhaustive)
            positive.append(checked);semantic.append(qualification)
            data[graph['case']]={'graph':input_copy,'analysis':saved,'stem':stem}
        a=data['skew_probability']['analysis'];b=data['skew_atom_permutation']['analysis']
        permutation=all(a[k]==b[k] for k in ('node_error_bounds','initial_gap_interval')) and all(
            a[phase]['values']==b[phase]['values'] for phase in ('own','optimal','improved'))
        if not permutation:raise ValueError('Atom permutation invariance')
        rejected=[]
        for i,(case,kind) in enumerate(NEGATIVES):
            budget.check();item=data[case];bad=negative(case,item['analysis'],kind);message=None
            try:verify(item['graph'],bad)
            except ValueError as ex:message=str(ex)
            if message is None:raise ValueError('Negative accepted: '+kind)
            record={'kind':kind,'case':case,'input_file':item['stem']+'.INPUT.json',
                    'base_analysis_file':item['stem']+'.ANALYSIS.json','mutated_analysis':bad,
                    'rejected':True,'reason':message}
            writer.raw('NEGATIVE%02d.json'%i,dumps(record));rejected.append({'kind':kind,'reason':message})
        after=source_check(PACKAGE,args.source_manifest_sha256)
        if before!=after:raise ValueError('Scientific source changed')
        writer.raw('SOURCE_AFTER.json',plain(after))
        if len(positive)!=8 or len(rejected)!=18 or sum(x['policies'] for x in semantic)!=168:
            raise ValueError('Complete predeclared finite scope')
        result={'schema':'ndu.finite-bellman.result.v1','passed':True,'source_manifest':before['manifest'],
                'positive':positive,'semantic':semantic,'negative':rejected,'permutation_invariant':permutation,
                'graphs':8,'enumerated_policies':168,'new_model_or_codec_calls':0,
                'actual_runtime_host':'rog','cloud_runtime_attestation':None,
                'real_DS_actual_qualified':False,'all_originals_retained':True}
        writer.raw('RESULT.json',dumps(result))
    except BaseException as ex:
        error={'type':type(ex).__name__,'message':str(ex),'traceback':traceback.format_exc()}
    finally:
        budget.close()
        for name,payload in [('FAILURE.json',error),('PROCESS.json',{'passed':error is None,
                'error':error,'resources':budget.record(),'source_manifest':before['manifest']})]:
            if payload is not None:
                try:writer.raw(name,plain(payload))
                except BaseException as ex:preservation.append({'stage':name,'error':repr(ex)})
        try:archive=writer.archive()
        except BaseException as ex:preservation.append({'stage':'archive','error':repr(ex)})
        receipt={'schema':'ndu.finite-bellman.receipt.v1','passed':error is None and not preservation,
                 'error':error,'preservation_errors':preservation,'archive':archive,
                 'source_manifest':before['manifest'],'resources':budget.record(),
                 'actual_runtime_host':'rog','cloud_runtime_attestation':None}
        writer.raw('RECEIPT.json',plain(receipt))
        print(json.dumps(receipt,ensure_ascii=False,allow_nan=False),flush=True)
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
