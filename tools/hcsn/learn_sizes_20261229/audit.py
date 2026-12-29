"""Check all size receipts, exact transfer counts and the original frozen gates."""
import json
from pathlib import Path
from sizes import PINS, CODE, OLD, HERE, delay, sha, check

OUT=HERE.parents[2]/'research/hcsn_learn_sizes_20261229'


def audit(rows):
    check(set(rows)==set(PINS),'sizes')
    anchor=json.loads((delay.OUT/'RESULT.json').read_bytes())
    check(rows['0.1B']['replay']==anchor,'anchor')
    compared={}
    for name,(width,layers,expected) in PINS.items():
        item=rows[name]
        replay=item['replay']
        audit=replay['physical']
        base=audit['parent']
        result=replay['evaluation']
        check(item['size']==base['size']==name and item['root']==base['full_forward_sha256']==expected,'model')
        check(item['checked_tensors']==base['tensors']==layers*8+16,'tensor count')
        check(item['native_steps']==audit['whole_steps']==47 and audit['event_positions']==47*92,'steps')
        check(audit['prediction_slots']==47*92*28 and audit['wrong_or_invalid']==0,'labels')
        check(audit['input']==anchor['physical']['input'] and replay['panels']==anchor['panels']
              and replay['plan']==anchor['plan']==delay.PLAN,'same input')
        check(item['matched_parameters']==(width+1)*6*1472 and
              audit['patch_bytes_all_arms']==4*item['matched_parameters'] and
              audit['patch_bytes_each_step_per_arm_per_stream']==4*(width+1),'traffic')
        check(audit['retained_parent'] and not any(replay[k] for k in ('online','production','authority')),'scope')
        check(audit['peak_f32_integer']<=1e-4 and item['native_simple_peak']<=1e-15,'precision')
        for k in ('counter','ideal','last','laplace','ema','six','compact'):
            check(result['scores'][k]==anchor['evaluation']['scores'][k],'same cheap controls')
        for arm in delay.ARMS:
            a=replay['fallback_totals'][arm]
            b=anchor['fallback_totals'][arm]
            check(all(a[k]==b[k] for k in b if k!='changed_scalars'),'same transition states')
            check(a=={k:sum(entry['groups'][arm][k] for entry in replay['fallback_by_target'])
                      for k in a},'gate totals')
        loss=result['scores']['paired']['brier']
        flags={}
        for k,row in result['comparisons'].items():
            check(row['wins']+row['ties']+row['losses']==28,'owners')
            gain=result['scores'][k]['brier']-loss
            check(abs(gain-row['mean_gain'])<1e-14,'owner aggregation')
            flags[k]=gain>delay.EPS and row['wins']>=15 and row['min_drop_one']>delay.EPS
            check(flags[k]==row['passes'],'gate')
        check(all(flags[k] for k in ('unpaired','reverse','shift','wrong'))==result['primary_pass']
              and flags['frozen']==result['use_of_later_feedback_pass'] and
              all(flags.values())==result['extra_value_pass'],'scope flags')
        compared[name]=dict(loss=loss,main=result['primary_pass'],later=flags['frozen'],
                            beyond=result['extra_value_pass'],flags=flags,
                            scalar_positions=item['matched_parameters'],tensors=item['checked_tensors'],
                            reads=47*base['parameters']*4,parameters=base['parameters'],
                            prediction_bytes=audit['patch_bytes_all_arms'],
                            changes=replay['fallback_totals']['paired']['changed_scalars'])
    losses=[v['loss'] for v in compared.values()]
    return dict(sizes=compared,loss_range=max(losses)-min(losses),same_observations=True,
                totals={k:sum(v[k] for v in compared.values())
                        for k in ('parameters','tensors','scalar_positions','prediction_bytes','reads','changes')})


def read():
    for name,h in CODE.items():
        check(sha((OLD/name).read_bytes())==h,'pin')
    return {name:json.loads((OUT/(name+'.json')).read_bytes()) for name in PINS}


if __name__=='__main__':
    print(json.dumps(audit(read()),indent=2,sort_keys=True,allow_nan=False))
