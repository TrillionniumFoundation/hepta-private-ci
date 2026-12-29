"""Post-registration checks of the frozen report. No model selection."""
import argparse
import json
import math
import numpy as np
from pathlib import Path

from trial import (frozen,model,verified,GROUPS,ARMS,LAGS,need,sha,screening,signature,
                   development,metrics,HERE)
from hia import State
from check import check_ppm


def check_row(block,weights):
    state=State(block[:64],weights)
    visible=block[64:]
    state.observe(visible[0])
    losses=[]
    for y in visible[1:]:
        before=state.query()
        loss=[-math.log(x) for x in before.probability(y)]
        losses.append(loss)
        state.observe(y)
    return np.array([[math.fsum(col)/len(col) for col in zip(*losses[start:stop],strict=True)]
                    for start,stop in ((0,64),(32,96),(128,192),(256,320),(0,320))])



def decisions(loss,keep,record):
    # Independently derive every passing threshold and aggregate, without metrics().
    errors=[]
    passes={}
    for label,mask in [('primary_all',np.ones_like(keep)),('robust',keep)]:
        n=len(loss)
        viable=bool(mask.sum(1).min()>=8)
        if label=='robust':
            need(viable==record['robust_available'],'strict viability')
        if not viable:
            need(record[label] is None,'unavailable strict arm')
            passes[label]=False
            continue
        flags={}
        for i,lag in enumerate(LAGS):
            for j,arm in enumerate(ARMS):
                baseline=[]
                diffs=[]
                for b,k in zip(loss,mask,strict=True):
                    delta=b[k,i,j]-b[k,i,0]
                    diffs.append(math.fsum(delta)/len(delta))
                    baseline.append(math.fsum(b[k,i,j])/len(delta))
                g=math.fsum(diffs)/n
                w=sum(v>1e-10 for v in diffs)
                l=sum(v< -1e-10 for v in diffs)
                lo=(math.fsum(diffs)-max(diffs))/(n-1)
                hi=(math.fsum(diffs)-min(diffs))/(n-1)
                yes=(g>.001 and w>=math.ceil(.75*n) and lo>0)
                item=record[label][lag][arm]
                need((w,l,yes)==(item['wins'],item['losses'],item['passed']),'independent verdict')
                errors.extend([abs(item['nats']-math.fsum(baseline)/n),
                    abs(item['baseline_minus_mix']-g),abs(item['bits_saved']-g/math.log(2)),
                    abs(item['min_delete']-lo),abs(item['max_delete']-hi)])
                if lag=='256':flags[arm]=yes
        passes[label]=flags['ppm_c'] and flags['ppm_d']
        if label=='primary_all':
            need(flags['direct_mix']==record['beats_direct'],'direct verdict')
    need(max(errors)<1e-11 and passes['primary_all']==record['primary'] and
             passes['robust']==record['robust_pass'],'group verdict')
    return max(errors)

def audit(cache,dev,result):
    roster=frozen()['groups']
    m,head=model()
    report=json.loads((result/'report.json').read_bytes())
    need(report['model']==head and tuple(report['methods'])==ARMS and tuple(report['lags'])==LAGS,
         'method identity')
    prev=[signature(b) for _,blocks in development(dev) for b in blocks]
    signatures={g:[[signature(b) for b in verified(cache,r)] for r in roster[g]['files']] for g in GROUPS}
    checks={}
    with np.load(result/'panel.npz',allow_pickle=False) as data:
        for g,other in zip(GROUPS,reversed(GROUPS),strict=True):
            loss,keep=data[g],data[g+'_keep']
            r=report['groups'][g]
            need(sha(loss.tobytes())==r['loss_sha256'] and sha(keep.tobytes())==r['keep_sha256'],'arrays')
            verify_keep,summary=screening(g,signatures[g],signatures[other],prev)
            need(np.array_equal(keep,verify_keep) and summary==r['screen'],'screen')
            original=metrics(g,loss,keep)
            need(all(r[k]==v for k,v in original.items()),'stored metrics')
            score_gap=0.
            ppm_gap=0.
            ppm_tests=0
            for i,entry in enumerate(roster[g]['files']):
                blocks=verified(cache,entry)
                independent=np.stack([check_row(b,m) for b in blocks])
                score_gap=max(score_gap,float(abs(independent-loss[i]).max()))
                gap,n=check_ppm(blocks[0])
                ppm_gap=max(ppm_gap,gap)
                ppm_tests+=n
            need(max(score_gap,ppm_gap)<1e-11,'replay gap')
            checks[g]=dict(max_aggregate_gap=decisions(loss,keep,r),replayed_means=int(loss.size),max_scalar_mean_gap=score_gap,
                independent_ppm_distributions=ppm_tests,max_ppm_point_gap=ppm_gap)
    for key,group_key in [('primary','primary'),('robust','robust_pass'),('beats_direct','beats_direct')]:
        need(report[key]==all(report['groups'][g][group_key] for g in GROUPS),'joint verdict')
    return checks


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache',type=Path)
    p.add_argument('prior',type=Path)
    p.add_argument('result',type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.cache,a.prior,a.result),sort_keys=True,indent=2))

