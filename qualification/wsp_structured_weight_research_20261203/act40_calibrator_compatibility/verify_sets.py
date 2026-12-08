"""Fixed old40 metadata set checks using a previously completed class certificate."""
import time
ENTRY = time.monotonic()
import hashlib
import json
from pathlib import Path

P = Path(__file__).resolve().parent

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(f):
    b=f.read_bytes()
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def main():
    protocol=json.loads((P/'METADATA_BINDINGS.json').read_bytes())
    for name,spec in protocol['inputs'].items():
        need(pin(P/'inputs'/name)==spec,'complete metadata input:'+name)
    need(pin(Path(__file__))==protocol['source'],'fixed set-audit source')
    src=json.loads((P/'inputs/closed_action_source.private.json').read_bytes())
    c=json.loads((P/'inputs/candidate.private.json').read_bytes())
    prior=json.loads((P/'inputs/ACT40_AUDIT_PRIVATE.json').read_bytes())
    r=json.loads((P/'inputs/PRICE_CERTIFICATE_RESULT.json').read_bytes())
    cost=json.loads((P/'inputs/PRICE_CERTIFICATE_COST.json').read_bytes())
    job=json.loads((P/'inputs/current_job.private.json').read_bytes())
    need(cost['status']=='COMPLETE_WITHIN_BUDGET' and cost['error'] is None and
         cost['result']==pin(P/'inputs/PRICE_CERTIFICATE_RESULT.json') and
         r['status']=='COMPLETE_FIXED_CALIBRATOR_CLASS_CERTIFICATE','reused complete certificate')
    need(r['candidate_id']==c['candidate_id']==prior['candidate_id'] and
         r['adapter_sha256']==c['adapter_sha256'] and r['profile_id']==c['price_calibration']['profile_id'],
         'same fixed candidate/adapter/calibration')
    need(prior['complete_source']==pin(P/'inputs/closed_action_source.private.json') and
         prior['complete_actual_job']==pin(P/'inputs/current_job.private.json') and
         prior['source_id']==src['source_id']==job['closed_action_source_id'], 'same original40 source')
    for key,name in [('dispatch_source','resident_price_calibration.py'),('v3_source','resident_price_calibration_v3.py'),
                     ('predict_source','resident_predict.py')]:
        need(job['runtime_sha256']['learn/laya_cell/'+name]==r['input_pins'][key]['sha256'],
             'actual job and certificate source pin:'+name)
    admitted=set(r['source_RN_not_excluded_classes'])
    need(admitted=={2,3},'reused source-RN not-excluded set, not ideal-only support')
    rows={x['row_id']:x for x in src['closed_source']['rows']}
    ids=src['calibration_row_ids']
    need(len(ids)==len(set(ids))==40 and set(ids)==set(c['action_phase']['unique_row_ids']), 'all fixed40, no subset')
    details=[]
    for rid in ids:
        x=rows[rid];old=max(range(7),key=lambda k:x['frozen_parent_probs'][k])
        need(x['parent_correct']==(old==x['target_class']),'unchanged valid old-parent target')
        outside=x['target_class'] not in admitted
        details.append({'row_id':rid,'target_class':x['target_class'],'frozen_parent_first_argmax':old,
            'parent_correct':x['parent_correct'],'current_calibrator_target_outside_certified_cover':outside,
            'current_answer_must_be_wrong_if_source_RN_contract_holds':outside,
            'forced_target_incompatibility':bool(x['parent_correct'] and outside),
            'current_answer_correctness_unresolved_by_cover':not outside})
    classes=[]
    for k in range(7):
        selected=[x for x in details if x['target_class']==k]
        classes.append({'class':k,'true_label_rows':len(selected),
            'frozen_parent_prediction_rows':sum(x['frozen_parent_first_argmax']==k for x in details),
            'parent_correct_rows':sum(x['parent_correct'] for x in selected),
            'outside_current_calibrator_cover':k not in admitted,
            'forced_incompatible_rows':sum(x['forced_target_incompatibility'] for x in selected)})
    total=sum(x['forced_target_incompatibility'] for x in details)
    impossible=sum(x['current_calibrator_target_outside_certified_cover'] for x in details)
    result={'schema':'hepta.actual40.parent-vs-current-calibrated-answer-target.compatibility.v1',
      'status':'COMPLETE_FIXED_METADATA_SET_AUDIT','candidate_id':c['candidate_id'],
      'adapter_sha256':c['adapter_sha256'],'calibration_profile_id':r['profile_id'],
      'action_profile_id':c['action_training_profile']['profile_id'],'source_id':src['source_id'],
      'rows':40,'classes':classes,'source_RN_not_excluded_classes':sorted(admitted),
      'old_parent_correct_rows':sum(x['parent_correct'] for x in details),
      'forced_incompatible_rows':total,'current_correctness_unresolved_rows':40-impossible,
      'targets_outside_certified_cover':impossible,'conditional_current_accuracy_upper_bound_count':40-impossible,
      'all40_row_checks':details,
      'precise_claim':'If ACT is intended to predict correctness of the current frozen-calibrator answer, the old frozen-parent correctness labels disagree on at least the forced rows, conditional on the existing source-RN probability/normalization contract. The old-parent labels themselves remain correctly computed.',
      'not_claimed':['current40 neural predictions evaluated','ACT input confidence features are calibrated','all compatible-label rows known','actual trading permissions','fresh data or quality improvement'],
      'new_NN':0,'new_softmax':0,'new_fit':0,'new_weights':0,'new_class_certificate_run':0,
      'input_pins':protocol['inputs'],'source':protocol['source'],
      'CPU_seconds':time.process_time(),'wall_seconds':time.monotonic()-ENTRY,
      'cost_scope':'Complete local fixed metadata reads/hashes/sets before final result serialization/write/readback/print/exit; prior class certification costs are reused separately.'}
    b=(json.dumps(result,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with (P/'RESULT_PRIVATE.json').open('xb') as f:f.write(b)
    need((P/'RESULT_PRIVATE.json').read_bytes()==b,'complete result')
    print(json.dumps({k:v for k,v in result.items() if k not in ('all40_row_checks','input_pins')},sort_keys=True))

if __name__=='__main__':
    main()
