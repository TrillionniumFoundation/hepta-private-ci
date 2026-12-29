"""Check the transfer receipt without opening any source observations or model artifacts."""
import json
from pathlib import Path
from transport import HERE,OUT,PLAN,RECEIPT,ISSUE,PINS,LANES,STARTS,STEPS,sha,check


def validate(result):
    check(result['plan']==sha((OUT/'PLAN.md').read_bytes())==PLAN,'plan')
    check(result['issue']==sha(RECEIPT.read_bytes())==ISSUE,'source')
    check(result['code']==sha((HERE/'transport.py').read_bytes()) and
          result['cpp']==sha((HERE/'transport.cpp').read_bytes()),'code')
    check(set(result['sizes'])==set(PINS),'sizes')
    anchor=json.loads(RECEIPT.read_bytes())
    check(result['observed_labels_reused'] and not result['scored_as_new_data'],'scope')
    limits={}
    totals=dict(logical_bytes=0,wrote_bytes=0,rows=0,scalar_predictions=0)
    tensors=0
    for name,(n,layers,parent) in PINS.items():
        item=result['sizes'][name]
        model=item['parent']
        check(item['size']==model['size']==name and item['width']==n and item['layers']==layers,'shape')
        check(model['full_forward_sha256']==parent and model['tensors']==16+8*layers,'stream')
        check(tuple(item['starts'])==STARTS and item['steps']==STEPS and item['rows']==3*LANES*STEPS,'blocks')
        check(item['logical_bytes']==model['parameters']*4*STEPS,'logical')
        check(item['wrote_bytes']==item['rows']*(n+1)*4 and item['scalar_predictions']==4*LANES*STEPS,'physical')
        check(item['hia']['read']==anchor['native']['read'] and item['hia']['write']==anchor['native']['write']
              and item['hia']['restored']==LANES,'native')
        check(item['scalar_peak']<1e-5 and item['orthogonality']<1e-6,'precision')
        check(len(item['changed_scalars'])==len(item['unchanged_rows'])==3,'row groups')
        for changes,unchanged in zip(item['changed_scalars'],item['unchanged_rows'],strict=True):
            changed_rows=LANES*STEPS-unchanged
            check(0<=changed_rows<=LANES*STEPS and changed_rows<=changes<=changed_rows*(n+1),'edits')
        eps=2.**-24
        geometry=9/16*item['orthogonality']
        budget=geometry+(2*eps+eps**2)*(5/16+geometry)+1.e-12
        check(item['energy_error']<=budget,'normalized energy')
        limits[name]=dict(measured=item['energy_error'],budget=budget,slack=budget-item['energy_error'])
        tensors+=model['tensors']
        for k in totals:totals[k]+=item[k]
        if name=='0.1B':
            check(max(item['archived_initial_block_peak'],item['archived_reset_peak'])<1e-5,'small anchor')
            check(max(item['versus_small_peak'])==0,'reference')
        check(all(0<=a<=b for a,b in zip(item['versus_small_mean'],item['versus_small_peak'],strict=True)),'means')
        check(not item['production'] and item['control_history']=='fixed_0.1B','no fit')
    for key in ('q48','beta','inputs','native'):
        check(len({v['hashes'][key] for v in result['sizes'].values()})==1,'common '+key)
    for key in ('rows','states','hidden'):
        check(len({v['hashes'][key] for v in result['sizes'].values()})==3,'separate '+key)
    check(totals==result['totals'] and tensors==result['tensors']==784,'totals')
    return dict(energy=limits,traffic=totals,tensors=tensors,readout_scalars_validated=totals['scalar_predictions'],
                archive_positions_per_size=LANES*STEPS,predictive_quality_tested=False)


if __name__=='__main__':
    summary=json.loads((OUT/'RESULT.json').read_bytes())
    print(json.dumps(validate(summary),sort_keys=True,indent=2,allow_nan=False))
