"""Portable exact count/checkpoint audit over retained public evidence, without pixels or Torch."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import time
import checkpoint_words
from reconstruct_artifacts import reconstruct


def main():
    start=time.perf_counter();checks=0
    def ck(x):
        nonlocal checks
        checks+=1;assert x,checks
    def sha(raw):return hashlib.sha256(raw).hexdigest()
    root=Path(__file__).resolve().parent
    data=reconstruct(root)
    result=json.loads(data['quality/RESULT.json'])
    plan=json.loads(data['QUALITY_PLAN.json'])
    audit=json.loads(data['independent/RESULT.json'])
    ck(result['status']=='COMPLETE_FIXED_PUBLIC_REPLAY' and result['inputs_unchanged'])
    ck(audit['status']=='PASS' and audit['checks']==167128 and audit['new_model_calls']==0)
    ck(result['plan_sha256']==sha(data['QUALITY_PLAN.json']))
    ck(audit['source_sha256']==sha(data['independent_counts.py']))
    ck(audit['plan_sha256']==sha(data['INDEPENDENT_PLAN.json']))
    ck(result['training_steps']==result['agent_search_calls']==result['new_quality_selected_parameters']==0)
    before,bmap=checkpoint_words.read_state(data['capture_v3/author/networks/crack500/m1/model.pt'],result['model_build_and_edit']['original']['tensors'])
    after,amap=checkpoint_words.read_state(data['quality/FIXED_EDITED_STATE.pt'],result['model_build_and_edit']['edited']['tensors'])
    patch=checkpoint_words.compare(before,after)
    ck(patch==json.loads((root/'EXACT_PARAMETER_PATCH.json').read_bytes()))
    ck(patch['original_f32_words']==157117 and patch['edited_f32_words']==157123)
    ck(sha(data['quality/FIXED_EDITED_STATE.pt'])==result['serialized_public_candidate']['sha256'])
    for name in ('FORWARD_JOURNAL.jsonl','PREDICTION_COUNTS.jsonl','PREPROCESSING.jsonl'):
        ck(sha(data['quality/'+name])==result[name]['sha256'])
        ck(len(data['quality/'+name])==result[name]['bytes'])
    pre=[json.loads(line) for line in data['quality/PREPROCESSING.jsonl'].splitlines()]
    preds=[json.loads(line) for line in data['quality/PREDICTION_COUNTS.jsonl'].splitlines()]
    journal=[json.loads(line) for line in data['quality/FORWARD_JOURNAL.jsonl'].splitlines()]
    ck((len(pre),len(preds),len(journal))==(1472,5888,11776))
    lists={split:[line.split() for line in data['capture_v3/'+split+'.txt'].decode().splitlines() if line.split()] for split in ('val','test')}
    ck({s:len(v) for s,v in lists.items()}=={'val':348,'test':1124})
    truth={}
    for row in pre:
        key=row['split'],row['index']
        ck(key not in truth and [row['image'],row['mask']]==lists[key[0]][key[1]])
        truth[key]=row['target_positive_pixels']
    expected=[(s,i,c,m) for s in ('val','test') for i in range(len(lists[s]))
              for c in ('clean','lowlight') for m in ('original','fixed_author_edited')]
    groups={};input_hashes={}
    for n,(row,identity) in enumerate(zip(preds,expected)):
        ck((row['split'],row['index'],row['condition'],row['model'])==identity and row['ordinal']==n)
        for status,record in zip(('STARTED','RETURNED'),journal[2*n:2*n+2]):
            ck(record['status']==status and record['ordinal']==n)
            ck(tuple(record[k] for k in ('split','index','condition','model'))==identity)
            ck(record['input_f32_sha256']==row['input_f32_sha256'])
        key=identity[:3]
        if key in input_hashes:ck(input_hashes[key]==row['input_f32_sha256'])
        input_hashes[key]=row['input_f32_sha256']
        ck([r['threshold'] for r in row['thresholds']]==([.5,.95] if identity[3]=='original' else [.5]))
        for counts in row['thresholds']:
            tp,ps,gs=(counts[k] for k in ('intersection_pixels','predicted_positive_pixels','target_positive_pixels'))
            ck(all(type(v) is int for v in (tp,ps,gs)) and 0<=tp<=ps<=448*448 and 0<=tp<=gs<=448*448)
            ck(gs==truth[identity[:2]])
            groups.setdefault((identity[0],identity[2],identity[3],counts['threshold']),[]).append(counts)
        if identity[3]=='original':
            a,b=row['thresholds']
            ck(b['predicted_positive_pixels']<=a['predicted_positive_pixels'])
            ck(b['intersection_pixels']<=a['intersection_pixels'])
            ck(b['predicted_positive_pixels']-b['intersection_pixels']<=a['predicted_positive_pixels']-a['intersection_pixels'])
    def dice(row):
        tp,ps,gs=(row[k] for k in ('intersection_pixels','predicted_positive_pixels','target_positive_pixels'))
        return Q(1) if ps+gs==0 else Q(2*tp,ps+gs)
    def iou(row):
        tp,ps,gs=(row[k] for k in ('intersection_pixels','predicted_positive_pixels','target_positive_pixels'))
        return Q(1) if ps+gs==0 else Q(tp,ps+gs-tp)
    ck(len(groups)==len(result['metrics'])==12)
    for row in result['metrics']:
        key=tuple(row[k] for k in ('split','condition','model','threshold'));rows=groups[key]
        ck(len(rows)==len(lists[key[0]]))
        ck(Q(row['mean_dice_percent_exact'])==100*sum(map(dice,rows),Q())/len(rows))
        ck(Q(row['mean_iou_percent_exact'])==100*sum(map(iou,rows),Q())/len(rows))
        ck(row['intersection_pixels']==sum(r['intersection_pixels'] for r in rows))
        ck(row['false_positive_pixels']==sum(r['predicted_positive_pixels']-r['intersection_pixels'] for r in rows))
        ck(row['false_negative_pixels']==sum(r['target_positive_pixels']-r['intersection_pixels'] for r in rows))
    ck(len(result['paired_comparisons'])==8)
    for row in result['paired_comparisons']:
        key=row['split'],row['condition'];threshold=float(row['contrast'].rsplit('@',1)[1])
        old=groups[*key,'original',threshold];new=groups[*key,'fixed_author_edited',.5]
        delta=[100*(dice(b)-dice(a)) for a,b in zip(old,new)]
        ck(Q(row['mean_dice_gain_percentage_points_exact'])==sum(delta,Q())/len(delta))
        ck(row['mean_dice_gain_percentage_points']==float(sum(delta,Q())/len(delta)))
        ck(row['improved_images']==sum(x>0 for x in delta))
        ck(row['declined_images']==sum(x<0 for x in delta))
        ck(row['exact_tied_images']==sum(x==0 for x in delta))
    ck(result['real_image_forward_calls_started']==result['real_image_forward_calls_completed']==5888)
    ck(result['samples_fully_completed']==1472)
    print(json.dumps({'status':'PASS','checks':checks,'wall_seconds':time.perf_counter()-start,
        'original_files_exactly_rebuilt':len(data),'checkpoint_words_checked':157117+157123,
        'existing_f32_words_changed':325,'added_f32_words':6,'real_forward_tuples':5888,
        'journal_records':11776,'metric_groups':12,'paired_contrasts':8,
        'model_calls':0,'torch_imports':0,'prediction_pixels_recomputed':False,
        'retained_image_pixels_decoded':False,'whole_source_image_zips_rechecked_offline':False},sort_keys=True,indent=2))


if __name__=='__main__':
    main()
