"""Check recorded HCSN NDU reports. No experiment code, prediction or training executes."""
import argparse
import csv
from hashlib import sha1,sha256
import json
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
SEEDS = [1103,2207,3301]
ARMS = ['plain_mlp','phase_fixed','phase_trainable']
METRIC = 'expected_joint_quality'


def check(ok,title):
    if not ok:
        raise ValueError(title)


def same(x,y):
    check(abs(x-y)<1.e-12, 'arithmetic mismatch')


def load(folder):
    work = {}
    with (HERE/'sources.tsv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f,delimiter='\t'))
    for row in rows:
        k = row['blob']
        path = next((folder/n for n in (k,'extra-'+k) if (folder/n).is_file()),None)
        check(path is not None,k)
        raw = path.read_bytes()
        check(len(raw)==int(row['bytes']) and sha256(raw).hexdigest()==row['sha256'],'bytes')
        check(sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==k,'Git object')
        check(k not in work,'duplicate')
        work[k] = raw
    check(len(work)==22 and sum(map(len,work.values()))==453819,'object totals')
    def body(name):
        found = [work[r['blob']] for r in rows if Path(r['path']).name==name]
        check(len(found)==1,name)
        return found[0]
    a = body('AUDIT_SUMMARY.json')
    c = json.loads(body('posthoc_diagnostics.json'))
    check(sha256(a).hexdigest()==c['independent_summary_sha256'],'diagnostics link')
    return (json.loads(a),c,json.loads(body('ROOT_INDEPENDENT_AUDIT_SUMMARY.json')),
            json.loads(body('independent_audit.json')))


def compare(a,c):
    check(a['epochs']==4 and a['verified_epoch_checkpoints']==45 and
          a['selected_seed_arm_checkpoints']==9,'checkpoint totals')
    check(a['distinct_test_image_ids']==c['distinct_test_images']==360 and
          a['seed_predictions_per_arm']==1080 and a['total_seed_arm_predictions']==3240 and
          a['seed_predictions_are_independent_samples'] is False,'sample unit')
    check(a['fixed_and_trainable_initial_body_bytes_equal'] and not c['new_training']
          and not c['model_or_policy_changed'],'phase status')
    selected = {(r['arm'],r['seed']):r for r in a['selected_metrics']}
    check(len(selected)==len(a['selected_metrics'])==12,'metrics')
    summary = {}
    for arm in ARMS:
        pooled = selected[arm,'pooled']
        for seed in SEEDS:
            item = selected[arm,seed]
            check(item['selected_epoch']==4 and item['distinct_image_ids']==360,'selection')
        summary[arm] = {}
        for name in [METRIC,'expected_correct_label_probability','argmax_accuracy','weighted_pixel_mse']:
            same(fmean(selected[arm,i][name] for i in SEEDS), pooled[name])
            summary[arm][name] = pooled[name]
    bodies = {}
    for row in a['checkpoint_selection_and_parameter_changes']:
        arm,seed = row['arm'],row['seed']
        last = row['parameter_changes']['last_update']
        check(last['body_l2']>=0 and (last['body_l2']>0)==(arm=='phase_trainable')
              and last['encoder_head_l2']>0,'parameter changes')
        bodies[arm,seed] = last['body_l2']
    check(set(bodies)=={(a,s) for a in ARMS for s in SEEDS},'body records')
    d = {(r['left'],r['right'],r['seed']):r for r in c['decompositions']}
    q = {(r['left'],r['right'],r['seed']):r for r in a['paired_comparisons'] if r['metric']==METRIC}
    check(len(d)==len(q)==12 and d.keys()==q.keys(),'pair keys')
    results = []
    for left,right in [('phase_trainable','phase_fixed'),('phase_trainable','plain_mlp'),
                       ('phase_fixed','plain_mlp')]:
        deltas = []
        for seed in SEEDS+['pooled']:
            r = q[left,right,seed]
            v = d[left,right,seed]
            actual = selected[left,seed][METRIC]-selected[right,seed][METRIC]
            same(r['mean'],actual)
            same(v['delta_quality'],actual)
            same(v['correct_probability_component']+v['reconstruction_component'],actual)
            check(r['image_ids']==v['distinct_images']==360 and
                  sum(r[k+'_count'] for k in ['positive','negative','zero'])==360,'paired count')
            if seed!='pooled':
                deltas.append(actual)
        same(fmean(deltas),actual)
        results.append(dict(left=left,right=right,mean=actual,delta_by_seed=deltas,
            positive_seeds=sum(x>0 for x in deltas),positive_images=r['positive_count'],
            negative_images=r['negative_count'],tied_images=r['zero_count'],
            correct_component=v['correct_probability_component'],reconstruction_component=v['reconstruction_component']))
    cost = {r['arm']:r for r in c['current_implementation_cost']}
    check(set(cost)==set(ARMS),'cost arms')
    return dict(seed_order=SEEDS,arms=summary,comparisons=results,
                distinct_test_images=360,checkpoints=45,selected=9,
                last_body_l2={k:[bodies[k,i] for i in SEEDS] for k in ARMS},
                recorded_cost=cost)


def other(b,d):
    keys = {'numerical':'numerical_comparisons','invalid':'invalid_records','structure':'structure_records'}
    counts = {keys.get(k,k):v for k,v in b['expected_counts'].items()}
    check(counts==b['observed_counts'],'case counts')
    total = sum(counts.values())-counts['independent_objectives']
    check(total==493 and counts['independent_objectives']==1344,'case totals')
    check(not b['scientific_reexecution'] and b['independent_saved_array_gates_passed'],'scope')
    numeric = b['numeric_maxima_by_dtype']
    check(all(numeric[d]['cases']==48 and numeric[d]['max_tolerance_fraction']<=1.
              for d in ('float32','float64')),'precision')
    bench = d['independent_recorded_timing_summary']
    check([r['batch_size'] for r in bench]==[1,32,128],'batch sizes')
    for r in bench:
        v = r['mean_ms_per_row']
        same(v['reference']/v['candidate'],r['reference_over_candidate_factor'])
        check(r['paired_calls']==18 and r['rows_per_implementation']==18*r['batch_size'],'calls')
    return dict(recorded_vector_timing=bench,torch_records=counts,torch_cases=total,torch_numeric=numeric)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('--write',type=Path)
    options = p.parse_args()
    a,c,b,d = load(options.source)
    result = dict(bridge=compare(a,c),**other(b,d))
    if options.write:
        options.write.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    else:
        check(json.loads((HERE/'summary.json').read_bytes())==result,'summary')
    print('Verified 22 historical objects and three recorded arms')
