"""Independent decision checks against raw local arrays and optional provider record."""
from pathlib import Path
import os
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
os.environ['OPENBLAS_NUM_THREADS']='1'
import argparse
from hashlib import sha256
import json
import numpy as np

HERE=Path(__file__).resolve().parent
read=lambda f:json.loads(f.read_text())
file_hash=lambda f:sha256(f.read_bytes()).hexdigest()
NAMES=['fresh','guard_fresh','anchored','guard_anchored']
ARMS=['RBF','CountExact','SmoothExact']


def classify(old,candidate,target,other,approve):
    a=old==target
    b=candidate==target
    current=candidate if approve else old
    c=current==target
    u=int(np.count_nonzero(c))
    lost=int(np.count_nonzero(a&~c&other))
    gained=int(np.count_nonzero(~a&c&other))
    score=int(b.sum()-a.sum())
    diff=int((b&other).sum()-(a&other).sum())
    return current,[int(approve),u,lost,gained,score],diff


def inspect(src,gpu=None):
    arr=HERE/'HELD.npz'
    local=read(src)
    assert local['predictions_sha']==file_hash(arr)
    saved=dict(np.load(arr,allow_pickle=False))
    labels=saved['labels']
    assert len(labels)==1797 and local['policies']==NAMES
    assert len(local['folds'])==45
    if gpu is not None:
        remote=read(gpu)
        assert remote['schema']=='hepta.optical.r10' and remote['passed']
        assert remote['input_sha']==local['input_sha'] and remote['root_error']<1.e-9
        assert len(remote['folds'])==45
    report=dict(local_sha=file_hash(src),held_sha=file_hash(arr),fold_arms=45,
                constrained_candidates=0,checked_rows=0,guarded_decisions=0,summary={},
                local_constraint_max=0.,local_stationarity_max=0.,local_anchor_errors=0,
                physical_anchor_equations=0)
    if gpu is not None:
        report['provider']=dict(sha=file_hash(gpu),provider_fields_matched=0,initial_totals_matched=0,
              decision_mismatches=0,assignment_hashes_saved=False,hardware=remote['hardware'],
              torch=remote['torch'],root_error=remote['root_error'],max_constraint=0.,max_stationarity=0.,
              anchor_errors=0)
    condition=[]
    decisions=[]
    for i,fold in enumerate(local['folds']):
        arm=ARMS[i%3]
        seed=[271,577,911][i//15]
        idx=np.array_split(np.arange(1797),5)[(i//3)%5]
        lo=int(idx[0])
        assert fold['arm']==arm and fold['seed']==seed and fold['start']==lo and len(fold['steps'])==5
        prefix=f'{seed}_{lo}'
        ids=np.delete(np.arange(1797),idx)
        remaining=np.delete(ids,np.arange(0,len(ids),5))
        groups=[remaining[labels[remaining]==c] for c in range(10)]
        assert np.array_equal(saved[prefix+'_probe'],np.r_[tuple(x[2:12] for x in groups)])
        assert np.array_equal(saved[prefix+'_anchor'],np.r_[tuple(x[:2] for x in groups)])
        assert len(remaining)-120==fold['n_initial']
        key=prefix+'_'+arm
        y=labels[idx]
        init=saved[key+'_initial']
        assert np.sum(init==y)==fold['initial_correct']
        if gpu is not None:
            out=report['provider']
            start,gseed,garm,series,anchor,station,errors=remote['folds'][i]
            assert [start,gseed,garm]==[lo,seed,arm]
            assert len(series)==6 and series[0]==fold['initial_correct']
            out['initial_totals_matched']+=1
            assert 0<=anchor<1.e-8 and 0<=station<1.e-8 and errors==0
            out['max_constraint']=max(out['max_constraint'],anchor)
            out['max_stationarity']=max(out['max_stationarity'],station)
            out['anchor_errors']+=errors
        old=[init]*4
        for j,step in enumerate(fold['steps']):
            condition.append(step['condition'])
            expected=fold['n_initial']+np.sum(labels[ids[::5]]//2<=j)
            assert step['n_train']==expected
            rows=saved[f'{key}_{j+1}']
            assert np.array_equal(rows[0,0],rows[1,0])
            assert np.array_equal(rows[0,0],rows[0,1]) and np.array_equal(rows[2,0],rows[2,1])
            for k,name in enumerate(NAMES):
                d=step['paths'][name]
                g=d['judged']
                decisions.append(g)
                if k>=2:
                    info=d['solution']
                    report['constrained_candidates']+=1
                    report['physical_anchor_equations']+=160
                    assert info['anchor_label_changes']==0
                    assert info['anchor_residual']<1.e-8 and info['stationarity']<1.e-8
                    report['local_constraint_max']=max(report['local_constraint_max'],info['anchor_residual'])
                    report['local_stationarity_max']=max(report['local_stationarity_max'],info['stationarity'])
                    report['local_anchor_errors']+=info['anchor_label_changes']
                check=g['delta']>=0 and g['nonarrival_delta']>=0 and g['loss_change']<0
                assert check==g['approval']
                guarded=k%2==1
                report['guarded_decisions']+=int(guarded)
                accept=not guarded or check
                assert d['accepted']==accept
                candidate,installed=rows[k]
                curr,evidence,nonarrival=classify(old[k],candidate,y,y//2!=j,accept)
                assert np.array_equal(curr,installed)
                assert evidence==[d[t] for t in ['accepted','total','lost','gained','proposed_gain']]
                assert nonarrival==d['proposed_outside_gain']
                assert d['outside_top1_changes']==np.sum((old[k]!=curr)&(y//2!=j))
                old[k]=curr
                if gpu is not None:
                    assert series[j+1][k]==evidence+[g['delta']],(i,j,k)
                    report['provider']['provider_fields_matched']+=6
                report['checked_rows']+=1
    report['conditions']={k:[min(v[k] for v in condition),max(v[k] for v in condition)] for k in condition[0]}
    report['min_absolute_calibration_loss_change']=float(min(abs(d['loss_change']) for d in decisions))
    for arm in ARMS:
        folds=[z for z in local['folds'] if z['arm']==arm]
        result=dict(initial_correct=sum(z['initial_correct'] for z in folds),strategies={})
        for name in NAMES:
            rows=[u['paths'][name] for z in folds for u in z['steps']]
            ok=[z for z in rows if z['accepted']]
            veto=[z for z in rows if not z['accepted']]
            end=[f['steps'][-1]['paths'][name] for f in folds]
            def direction(block,k='proposed_gain'):
                return [sum(int(np.sign(z[k]))==j for z in block) for j in [1,0,-1]]
            total=[sum(f['steps'][j]['paths'][name]['total'] for f in folds) for j in range(5)]
            assert total[-1]-result['initial_correct']==sum(z['proposed_gain'] for z in ok)
            item=dict(correct_counts=total,accept=len(ok),reject=len(veto),
                      accepted_better_equal_worse=direction(ok),rejected_better_equal_worse=direction(veto),
                      accepted_outside_better_equal_worse=direction(ok,'proposed_outside_gain'),
                      rejected_gain_sum=sum(z['proposed_gain'] for z in veto),
                      installed_gain_sum=sum(z['proposed_gain'] for z in ok),
                      lost=sum(z['lost'] for z in rows),gained=sum(z['gained'] for z in rows),
                      outside_changes=sum(z['outside_top1_changes'] for z in rows),
                      final_different_from_initial_anchor_predictions=sum(z['original_anchor_prediction_changes'] for z in end),
                      final_original_anchor_logit_absmax=max(z['original_anchor_logit_absmax'] for z in end),
                      accepted_with_some_probe_losses=sum(z['judged']['probe_loss_increased_rows']>0 for z in ok),
                      accepted_max_probe_losses=max(z['judged']['probe_loss_increased_rows'] for z in ok),
                      acceptance_mask_by_fold=[''.join(str(row['paths'][name]['accepted']) for row in z['steps']) for z in folds],
                      veto_criteria_counts=[sum(1-z['judged']['tests'][i] for z in veto) for i in range(3)])
            if 'anchored' in name:
                examples=[dict(seed=f['seed'],fold_start=f['start'],step=j+1,
                               accepted=s['paths'][name]['accepted'],**s['paths'][name]['risk']['witness'])
                          for f in folds for j,s in enumerate(f['steps'])]
                item['risk']=dict(outer_nonarriving=sum(z['risk']['n'] for z in rows),
                        initially_correct=sum(z['risk']['initially_correct'] for z in rows),
                        tie_cost_below_001=sum(z['risk']['correct_with_cost_below_001'] for z in rows),
                        minimum_projected_norm=min(z['risk']['min_row_norm'] for z in rows),
                        minimum_residual_fraction=min(z['risk']['fraction_outside_rowspace'] for z in rows),
                        max_witness_anchor_delta=max(e['max_anchor_delta'] for e in examples),
                        max_abs_cross_term=max(abs(e['gradient_cross_term']) for e in examples),
                        nearest=min(examples,key=lambda z:z['minimum_objective']),
                        nearest_accepted=min([e for e in examples if e['accepted']],key=lambda z:z['minimum_objective']))
            result['strategies'][name]=item
        report['summary'][arm]=result
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('output',type=Path)
    ap.add_argument('--provider',type=Path)
    args=ap.parse_args()
    data=inspect(HERE/'CPU.json',args.provider)
    with args.output.open('x') as f:
        json.dump(data,f,indent=2,allow_nan=False)

