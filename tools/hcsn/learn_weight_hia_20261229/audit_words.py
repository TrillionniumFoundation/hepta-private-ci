"""Verify consistency of the complete record without compiling native code."""
import json
from packer import (HERE,OUT,PARENT,PLAN,PROGRAM,REF,LANES,np,check,sha)
from transport import PINS,STEPS


def audit(report):
    check(sha(REF.read_bytes())==report['reference']==PARENT,'reference')
    check(report['code']==sha((HERE/'native_rows.py').read_bytes()) and
          report['bridge']==sha((HERE/'bridge.cpp').read_bytes()) and
          report['packer']==sha((HERE/'packer.py').read_bytes()),'implementations')
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN==report['plan'],'plan')
    check(report['native']['assembly']==sha((HERE/'pack.hepta').read_bytes())==PROGRAM,'bit packer')
    check(report['production'] is False and report['scored_as_new_data'] is False,'scope')
    reference=json.loads(REF.read_bytes())
    check(set(PINS)==set(report['sizes']),'sizes')
    check(report['diagnostic']['accepted']==4705 and report['diagnostic']['invalid']==10 and
          report['diagnostic']['ties']==228 and report['diagnostic']['vm_runs']==747,'diagnostics')
    counts=dict(rows=0,updated_bytes=0,logical_bytes=0,physical_values=0,mix_calls_weights=0,mix_calls_base=0,packed_words=0)
    result=dict(weight_positions_changed=0,rows_changed=0,predictions_changed=0,max_weight_gap=0.,
                max_output_gap=0.,max_scalar_gap=0.,state_writes=0,state_restore=0,base_writes=0,base_restore=0)
    for name,(n,layers,parent) in PINS.items():
        v=report['sizes'][name]
        r=reference['sizes'][name]
        check(v['size']==name and v['width']==n and v['parent']==r['parent'] and
              v['parent']['full_forward_sha256']==parent and v['parent']['tensors']==16+8*layers,'model')
        check(all(v['hashes'][k]==old for k,old in r['hashes'].items()),'historical outputs')
        check(v['original_writes']==r['hia']['update'] and v['original_restore']==r['hia']['restore'],'base transfers')
        check(report['writer']==r['hia']['write'] and report['prior_mix']==r['hia']['read'],'native')
        check(v['signed_state_lanes']==3*LANES and v['state_writes']['calls']%2==0 and
              v['state_restore']['calls']%2==0,'state transfers')
        check(v['rows']==r['rows']==3*LANES*STEPS and v['updated_bytes']==r['wrote_bytes']==4*v['packed_words'] and
              v['packed_words']==(n+1)*v['rows'] and v['mix_calls_weights']==2*n*v['rows'] and
              v['mix_calls_base']==STEPS*LANES and v['physical_values']==r['scalar_predictions'],'counts')
        check(v['peak_q62_error']<=v['raw_limit'] and v['scalar_peak']<1e-5 and
              v['reference_scalar_peak']==r['scalar_peak'],'numerics')
        changes=sum(v['changed_scalars'])
        affected=sum(v['changed_rows'])
        altered=sum(v['changed_outputs'])
        check(0<=affected<=changes<=affected*n and affected<=v['rows'] and
              0<=altered<=v['physical_values'],'differences')
        check((changes==0)==(v['hashes']['rows']==v['hashes']['packed']) and
              (altered==0)==(v['hashes']['outputs']==v['hashes']['packed_outputs']),'equality')
        for k in counts:counts[k]+=v[k]
        result['weight_positions_changed']+=changes
        result['rows_changed']+=affected
        result['predictions_changed']+=altered
        result['max_weight_gap']=max(result['max_weight_gap'],v['max_weight_gap'])
        result['max_output_gap']=max(result['max_output_gap'],v['max_output_gap'])
        result['max_scalar_gap']=max(result['max_scalar_gap'],v['scalar_peak'])
        for k,j in [('state_writes','state_writes'),('state_restore','state_restore'),
                    ('base_writes','original_writes'),('base_restore','original_restore')]:
            result[k]+=v[j]['calls']
    check(report['total']==counts,'totals')
    for key in ('state_masses','directions','q48','native','inputs','beta'):
        check(len({v['hashes'][key] for v in report['sizes'].values()})==1,'common data')
    return dict(totals=counts,observed=result,weight_positions=counts['packed_words']-counts['rows'],
                bias_positions=counts['rows'],focus='numeric implementation',additional_quality_evidence=False)


if __name__=='__main__':
    raw=(OUT/'RESULT.json').read_bytes()
    result=audit(json.loads(raw))
    print(json.dumps(dict(issue=sha(raw),**result),sort_keys=True,indent=2,allow_nan=False))
