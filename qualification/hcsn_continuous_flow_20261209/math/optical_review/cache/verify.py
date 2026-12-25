"""R23 and R25 device verification against independent CPU predictions."""
import os
if __name__=='__main__':os.sched_setaffinity(0,{2})
from itertools import combinations
from replay import *
from stats import *

def counts(rows):
    hist=np.array([a['choices']['inverse'] for a in rows])
    assert hist.shape==(15,20)
    pre=hist[:,:-1]
    n=hist.size
    base=len(rows)+n+int(hist.sum())
    schedules={}
    for cut in (0,1,2):
        regen=int(np.sum(pre<cut))
        dropped=int(np.maximum(pre-cut,0).sum())
        schedules[str(cut)]=dict(rebuilt=regen,wasted=dropped,forward=base+regen,graphs=n+dropped)
    if 'adaptive' in rows[0]:
        assert schedules['1']['graphs']==sum(r['adaptive']['graph_forwards'] for r in rows)
        assert schedules['1']['rebuilt']==sum(r['adaptive']['rebuilt'] for r in rows)
    bounds=[]
    for j in range(int(pre.max())+1):
        a=int(np.sum(pre==j)); r=int(np.sum(pre>j))
        bounds.append(dict(level=j,accepted=a,rejected=r,C_over_F_threshold=a/r if r else None))
    return dict(choices=np.bincount(hist.ravel()).tolist(),before_final=np.bincount(pre.ravel()).tolist(),
        trials=int(hist.sum()+hist.size),rejected=int(hist.sum()),ridge_fits=base,forward_only=base,
        reverse=dict(forward=base+n,graphs=n),cached=dict(forward=base,graphs=base),
        adaptive_if_applied=schedules['1'],cutoff_counts=schedules,per_level=bounds)

def timing(ref,arms):
    rows=ref['folds']
    setup=1.e-6*np.array([r['setup_ns'] for r in rows])[:,None]
    assert setup.shape==(15,1) and np.all(setup>0)
    order=np.array([r['order'] for r in rows]).reshape(15,3,len(arms))
    pos,T={},{}
    out=dict(setup_ms=span(setup),methods={},pairs={})
    for arm in arms:
        times=T[arm]=1.e-6*np.array([r['models'][arm][-1] for r in rows])
        assert times.shape==(15,3) and np.all(times>setup)
        slot=pos[arm]=np.argmax(order==arm,axis=2)
        q=np.bincount(slot.ravel(),minlength=len(arms))
        if len(arms)==5:assert q.tolist()==[9]*5
        out['methods'][arm]=dict(total_ms=span(np.median(times,axis=1)),
          without_setup_ms=span(np.median(times-setup,axis=1)),positions=q.tolist(),
          per_position_medians=[np.median(times[slot==j]) for j in range(len(arms))],
          per_rotation_medians=np.median(times,axis=0).tolist())
        print(arm,out['methods'][arm]['total_ms'],q)
    for a,b in combinations([a for a in ('inverse','closed','adaptive','cached','reverse') if a in arms],2):
        first=pos[a]<pos[b]
        p=out['pairs'][a+'_vs_'+b]=dict(total=comparison(T[a],T[b],first),
                      without_setup=comparison(T[a]-setup,T[b]-setup,first))
        r=p['total']
        print(a,b,'med',r['cases']['median'],'wins',r['cases']['faster'],'without',p['without_setup']['cases']['median'],
              'orders',r['earlier']['median'],r['later']['median'],'raw wins',r['all_repeats']['faster'])
    return out

def group(folder,shift,idx,dev=None):
    ver=23 if folder==CACHE else 25
    arms=ARMS+(['adaptive'] if ver==25 else [])
    local,data=archives(folder)
    rows,y,P=start_checks(local,data,shift,idx)
    assert local['arms']==arms and P.shape==(5391,len(arms)) and np.all(P==P[:,:1])
    out=dict(shift=shift,seeds=GROUPS[shift],cpu_sha=checksum(folder/'CPU.json'),held_sha=local['held_sha'],
       correct=int(sum(P[:,0]==y)),per_seed_correct=(P[:,0]==y).reshape(3,-1).sum(axis=1).tolist(),
       loss_mean=np.mean([r['models']['inverse']['loss'] for r in rows]),
       costs=counts(rows),max_replay_error={k:max(r['max_err'][k] for r in rows) for k in rows[0]['max_err']})
    if shift==179:
        pr,ph=archives(HERE)
        d22=read(STUDY/'PAIRED_GPU.json')
        assert d22['passed'] and d22['input_sha']==INPUT
        assert np.array_equal(ph['labels'],data['labels'])
        for tag in ['inverse20','reverse20']:
            assert np.all(P==ph['predictions'][:,pr['order'].index(tag)][:,None])
        out['r22_gpu_max_loss_error']=0.
        if ver==25:
            prior,p0=archives(CACHE)
            assert np.array_equal(P[:,:4],p0['predictions'])
    if dev:
        ref,h=dev
        prv=out['provider']=evidence(ref,h,shift,arms,ver)
        prv['max_direct_delta_to_r22_device']=0. if shift==179 else None
    offset=0
    for j,r in enumerate(rows):
        sl=slice(offset,offset+r['n'])
        if shift==179:
            d=d22['folds'][j]
            for k in ['start','seed','n','center_sha']:assert r[k]==pr['folds'][j][k]==d[k]
            if ver==25:
                assert r['center_sha']==prior['folds'][j]['center_sha']
                for a in ARMS:assert r['choices'][a]==prior['folds'][j]['choices'][a]
        if dev:
            ep=ref['folds'][j]
            for k in ('start','seed','n'):assert r[k]==ep[k]
            check_order(ep,arms,j,3)
            assert set(ep['models'])==set(ep['choices'])==set(arms)
            v=[z[1] for z in ep['models'].values()]
            prv['max_device_loss_spread']=max(prv['max_device_loss_spread'],max(v)-min(v))
        for k,tag in enumerate(arms):
            m=r['models'][tag]
            assert r['choices'][tag]==r['choices']['inverse'] and digest(P[sl,k])==m['sha']
            assert int(sum(P[sl,k]==y[sl]))==m['correct']
            if shift==179:
                for side in ('inverse','reverse'):
                    assert d['choices'][side][:20]==r['choices'][tag]
                    assert d['models'][side+'20'][3]==m['sha']
                    e=abs(m['loss']-d['models'][side+'20'][2])
                    out['r22_gpu_max_loss_error']=max(out['r22_gpu_max_loss_error'],e)
                    assert e<TOL
                    if dev:
                        gap=abs(ep['models'][tag][1]-d['models'][side+'20'][2])
                        prv['max_direct_delta_to_r22_device']=max(prv['max_direct_delta_to_r22_device'],gap)
            if dev:
                choices(r['choices'][tag],ep,prv,tag,20,j)
                checkpoint(r,ep,prv,tag,ver,P[sl,k],y[sl],j)
        offset+=r['n']
    assert offset==5391
    if dev:
        print('checks',prv)
        out['timing']=timing(ref,arms)
    return out
if __name__=='__main__':
    src=STUDY/'CACHE_KAGGLE.json'
    out=group(CACHE,179,0,(read(src),checksum(src)))
    write(CACHE/'RESULT.json',out,True)
    assert not out['provider']['exceptions']
