"""Read-only actual stage acceptance; no model, codec, native or optimizer."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import sys
from actor72_io import read, manifest


def frac(row):
    if type(row) is not dict or set(row) != {'numerator','denominator'}:
        raise ValueError('Explicit exact-rational public projection')
    n, d = int(row['numerator']), int(row['denominator'])
    if d <= 0 or str(n) != row['numerator'] or str(d) != row['denominator']:
        raise ValueError('Canonical finite rational')
    value = F(n,d)
    if (value.numerator,value.denominator) != (n,d): raise ValueError('Reduced rational required')
    return value


def endpoint(report, n):
    if len(report['rows']) != 2: raise ValueError('Two actual rows')
    count = 0
    wanted = [['static',m] for m in range(16)]
    if n == 24: wanted += [['paid',m,s] for m in range(4) for s in (-1,1)]
    for row in report['rows']:
        if [x['key'] for x in row['outputs']] != wanted: raise ValueError('All fixed actual outputs retained')
        for output in row['outputs']:
            quality = output['quality']; modes = [frac(v) for v in quality['per_modality']]
            if (len(modes) != 4 or any(not 0 <= q <= 1 for q in modes)
                    or frac(quality['joint']) != sum(modes,F())/8+min(modes)/2
                    or quality['quality_is_exact_rational'] is not True
                    or quality['soft_gradient_claimed'] is not False):
                raise ValueError('Every joint hard reward and exact bottleneck component')
            parts=output['payloads']
            if len(parts)!=4 or [p['mode'] for p in parts]!=[0,1,2,3]:
                raise ValueError('Every full four-modal serialized output')
            for p in parts:
                if (p['key']!=output['key'] or type(p['bytes']) is not int or p['bytes']<=0
                        or type(p['sha256']) is not str or len(p['sha256'])!=64):
                    raise ValueError('Exact actual payload identities')
            count += 4
    return count


def selection(study):
    reports=[study[k] for k in ('baseline','shared','direct')]
    if [x['phase_id'] for x in reports]!=['baseline','shared','direct']:
        raise ValueError('Complete three-endpoint comparison')
    payloads=endpoint(reports[0],24)+endpoint(reports[1],24)+endpoint(reports[2],16)
    if payloads!=512:raise ValueError('Actual192+192+128 payload closure')
    for i in range(2):
        a=reports[0]['rows'][i]
        for report in reports[1:]:
            b=report['rows'][i]
            if any(a[k]!=b[k] for k in ('packet_identity','base_identity','target_law_identity')):
                raise ValueError('Shared exact observation/owner/target law')
            if a['outputs'][0]['quality']!=b['outputs'][0]['quality'] or a['outputs'][0]['payloads']!=b['outputs'][0]['payloads']:
                raise ValueError('Unchanged original-head static bypass in all candidates')
    s=study['selection'];menu=s['menu'];expected=[]
    for report in reports:
        statics=(report['global_objectives']['static_comparators'] if report['kind']=='full'
                 else report['static_comparators'])
        if len(statics)!=16 or [x['mask'] for x in statics]!=list(range(16)):
            raise ValueError('Every fixed same-mode static subset')
        for row in statics:
            expected.append({'phase':report['phase_id'],'mode':'constant_static_subset','mask':row['mask'],
                'NDU':float(row['value']),'external_CE':float(row['value']),
                'same_mode_for_both_contexts':True,'target_reading_inference_router':False})
        if report['kind']=='full':
            g=report['global_objectives']
            expected.append({'phase':report['phase_id'],'mode':'visible_five_action_policy','mask':None,
                'NDU':float(g['recursive_NDU']),'external_CE':float(g['external_CE']),
                'same_mode_for_both_contexts':True,'target_reading_inference_router':False})
    if menu!=expected or len(menu)!=50 or any(not math.isfinite(x[k]) for x in menu for k in ('NDU','external_CE')):
        raise ValueError('Original actual values in the full frozen50 menu')
    gain=F(1,1<<24);eligible=[0];gates=[]
    for i,row in enumerate(menu):
        risk=F.from_float(row['external_CE'])>=F.from_float(menu[0]['external_CE'])
        improve=F.from_float(row['NDU'])>F.from_float(menu[0]['NDU'])+gain
        allowed=i==0 or risk and improve
        if i and allowed:eligible.append(i)
        gates.append({'index':i,'actual_hard_CE_not_below_original_static':risk,
            'observed_net_NDU_gain_exceeds_frozen_margin':improve,'eligible':allowed})
    chosen=max(eligible,key=lambda i:(F.from_float(menu[i]['NDU']),-i))
    direct=max(range(34,50),key=lambda i:(F.from_float(menu[i]['NDU']),-i))
    shared=max(range(17,33),key=lambda i:(F.from_float(menu[i]['NDU']),-i))
    if (s['gates']!=gates or s['eligible']!=eligible or s['selected_index']!=chosen or s['selected']!=menu[chosen]
            or s['independently_trained_Direct_best_constant_subset_index']!=direct
            or s['same_shared_owner_best_constant_subset_index']!=shared or frac(s['adoption_threshold'])!=gain
            or s['strict_real_or_IEEE_gain_certificate'] is not False or s['automatic_adoption'] is not False):
        raise ValueError('Independent saved-word threshold/tie/reference recomputation')
    return {'saved_word_menu_count':50,'eligible':eligible,'selected_index':chosen,'hard_payloads':payloads,
        'negative_or_incumbent_selected_result_is_complete_success':True,
        'new_model_or_math_primitive_calls':0,'hard_reward_gradient_or_global_gain_claimed':False}


def verify(stage,output,control,*,source_sha,executor_sha,source_files,child):
    output,control=Path(output),Path(control);source=control/'source'
    sys.path[:0]=[str(source/p) for p in ('runner','vendor')]
    from mm4_artifacts import verify_phase
    result=json.loads(read(output/'RESULT.json',16<<20));process=json.loads(read(output/'PROCESS.json',16<<20))
    receipt=json.loads(read(control/'science.RECEIPT.json',16<<20))
    after=json.loads(read(output/'SOURCE_AFTER.json',1<<20))
    if (child['exit_code']!=0 or child['timed_out'] or child['stream_limit_exceeded']
            or process['status']!='PASSED' or process['stage']!=stage or process['error'] is not None
            or process['finalization_errors'] or receipt['passed'] is not True or receipt['error'] is not None
            or receipt['finalization_errors'] or result['schema']!='ndu.modal4.actual-stage-result.v2'
            or result['stage']!=stage or result['passed'] is not True
            or result['source_manifest_sha256']!=source_sha or result['executor_manifest_sha256']!=executor_sha
            or after!={'source_manifest_sha256':source_sha,'files':source_files,'unchanged':True}
            or manifest(source,'SOURCE_MANIFEST.json',source_sha)!=source_files):
        raise ValueError('Complete actual exit/process/source/receipt and retained result')
    study=result['study'];refs=study['phase_references']
    plan=({'inputs':('training',74,None,152,0),'baseline_generation':('full',1028,'generation_only',2216,0)}
        if stage=='A' else {'targets':('training',22,None,49,0),
            'baseline_score':('full',463,'score_saved',976,39),'training':('training',59,None,171,0),
            'shared':('full',1491,None,3187,39),'direct':('direct',749,None,1597,0),'summary':('training',1,None,5,0)})
    if set(refs)!=set(plan):raise ValueError('All exact completed phases, no substitution')
    checks=[]
    for name,(kind,calls,split,logical,native) in plan.items():
        r=refs[name]
        if r['counts']['logical_returns']!=logical or r['counts']['native_callbacks']!=native:
            raise ValueError('All actual logical returns and native original callbacks: '+name)
        checks.append(verify_phase(r,source_sha=source_sha,expected_root=str(output/'phases'/name),
            expected_named=calls,expected_kind=kind,expected_split_role=split))
    if stage=='A':
        if (study['actual_named_calls']!=1102 or study['hard_payloads']!=192 or study['hard_bundles']!=48
                or study['automatic_stage_B_launch'] is not False
                or any(study[k]!=0 for k in ('new_target_descriptor_payload_reads','native_calls','encoder_calls','training_updates'))):
            raise ValueError('A does not infer private release or downstream training success')
        comparison=None
    else:
        target=study['target_source_record'];cache=study['target_cache_record']
        if (study['actual_stage_B_named_calls']!=2785 or study['actual_stage_A_named_calls']!=1102
                or study['actual_named_calls_total']!=3887 or study['native_LINEARIZE']!=16 or study['native_VJP']!=0
                or study['new_stage_B_hard_payloads']!=320 or study['hard_payloads_A_plus_B']!=512
                or target['failed'] or target['descriptor_reads']!=2 or target['payload_reads']!=8 or target['decodes']!=8
                or cache['attempted_reuse']!=['shared','direct'] or cache['source_loads']!=1
                or study['original23_and_kernel_frozen'] is not True or study['automatic_adoption'] is not False):
            raise ValueError('Once-only exact target/training/actual result matrix')
        comparison=selection(study)
    return {'schema':'ndu.modal4.stage-success.v2','stage':stage,'passed':True,'phases':checks,
        'scientific_named_calls':1102 if stage=='A' else 2785,'comparison':comparison,
        'complete_normal_and_whole_archives_still_required':True,'new_candidate_replay':0}
