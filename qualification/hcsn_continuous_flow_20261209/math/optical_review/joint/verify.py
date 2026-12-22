"""Re-evaluate 195 archived R17 endpoints and optional device timing frontiers."""
import os,sys,json
from hashlib import sha256
from pathlib import Path
if __name__=='__main__': os.sched_setaffinity(0,{2})
import numpy as np
HERE=Path(__file__).resolve().parent
sha=lambda b:sha256(b).hexdigest()
file_sha=lambda p:sha(p.read_bytes())
def compare(a,b,y):
    u=a==y; v=b==y
    return dict(changes=int(sum(a!=b)),lost=int(sum(u&~v)),gained=int(sum(v&~u)))
def front(summary,metric):
    def value(v):return -v['correct'] if metric=='accuracy' else v['loss_mean']
    out=[]
    for name,x in summary.items():
        dominated=[k for k,v in summary.items() if v['median_ms']<=x['median_ms'] and value(v)<=value(x)
                   and (v['median_ms']<x['median_ms'] or value(v)<value(x))]
        if not dominated:out.append(name)
    return sorted(out,key=lambda k:summary[k]['median_ms'])
def report(gpu=None):
    src=HERE/'CPU.json'
    cpu=json.loads(src.read_bytes())
    f=HERE/'HELD.npz'
    assert cpu['held_sha']==file_sha(f)
    raw=np.load(f,allow_pickle=False)
    labels=raw['labels']; Y=np.tile(labels,3); data=raw['predictions']
    assert data.shape==(5391,13,2) and len(cpu['folds'])==15
    tags=cpu['order']
    expected=['direct']+[k+str(n) for k in ['head','joint','warm','project'] for n in [10,50,200]]
    assert tags==expected
    local=cpu['folds']
    out=dict(cpu_sha=file_sha(src),held_sha=cpu['held_sha'],folds=15,checkpoints=195,
             held_predictions=5391*13,conditional_refit_predictions=5391*13,
             finite_differences=max(x['abs_error'] for x in local[0]['differences']),
             max_across_initial_dictionaries={k:max(q['audit'][k] for q in local)
               for k in local[0]['audit'] if k not in ('physical_pred_sha','min_deviation')},
             summary={})
    if gpu:
        reference=json.loads(gpu.read_bytes())
        assert reference['schema']=='hepta.optical.r17' and reference['passed']
        assert reference['input_sha']==cpu['input_sha']
        assert len(reference['folds'])==15
        out['provider']=provider=dict(sha=file_sha(gpu),hardware=reference['hardware'],torch=reference['torch'],
           agreeing_predictions=0,agreeing_checksums=0,max_loss_error=0.,max_gradient_error=0.,max_initial_objective_error=0.,
           original_loss_threshold=1e-8,threshold_exceptions=[],loss_errors_by_tag={k:0. for k in tags})
    offset=0
    for j,r in enumerate(local):
        n=r['n']; sub=data[offset:offset+n]; y=Y[offset:offset+n]
        assert r['seed']==[271,577,911][j//5] and r['start']==offset%len(labels)
        assert r['audit']['physical_pred_sha']==r['models']['direct']['sha']
        if gpu:
            o=reference['folds'][j]
            for k in ('center_sha','seed','start','n'):assert o[k]==r[k]
            assert o['center_ns']>0 and set(o['models'])==set(tags)
            provider['max_gradient_error']=max(provider['max_gradient_error'],max(o['derivative_error']))
            provider['max_initial_objective_error']=max(provider['max_initial_objective_error'],o['objective_error'])
        for k,name in enumerate(tags):
            row=r['models'][name]
            p,h=sub[:,k,0],sub[:,k,1]
            assert sha(p.tobytes())==row['sha'] and int(sum(p==y))==row['correct']
            assert int(sum(h==y))==row['refit_correct'] and int(sum(p!=h))==row['refit_changed']
            assert int(sum(p!=sub[:,0,0]))==row['drift']
            assert abs(row['loss']-row['projected_loss']-row['gap'])<1e-10
            if name.startswith('head'):
                assert np.array_equal(h,sub[:,0,0]) and row['loss']>=r['models']['direct']['loss']-1.e-10
            if name=='direct' or name.startswith('project'):
                assert row['gap']==0 and np.array_equal(p,h)
            if gpu:
                c,t,loss,drift,digest=o['models'][name]
                assert t>o['center_ns'] and c==row['correct'] and drift==row['drift']
                assert digest==row['sha'],(j,name)
                provider['agreeing_predictions']+=n
                provider['agreeing_checksums']+=1
                provider['max_loss_error']=max(provider['max_loss_error'],abs(loss-row['loss']))
                diff=abs(loss-row['loss'])
                provider['loss_errors_by_tag'][name]=max(provider['loss_errors_by_tag'][name],diff)
                if diff>=provider['original_loss_threshold']:
                    provider['threshold_exceptions'].append(dict(seed=r['seed'],start=r['start'],tag=name,
                       cpu=row['loss'],device=loss,absolute_difference=diff))
        offset+=n
    assert offset==len(Y)
    if gpu:
        # Keep the original threshold and all its failures visible, without
        # suppressing independent count, timing and derivative diagnostics.
        provider['all_loss_checks_passed']=not bool(provider['threshold_exceptions'])
        assert provider['max_gradient_error']<1.e-9
        assert provider['max_initial_objective_error']<1.e-10
        center_ms=np.array([z['center_ns'] for z in reference['folds']])*1.e-6
        times={k:np.array([z['models'][k][1] for z in reference['folds']])*1.e-6 for k in tags}
        provider['center_median_ms']=float(np.median(center_ms))
    for k,name in enumerate(tags):
        z=data[:,k,0]
        q=data[:,k,1]
        losses=np.array([x['models'][name]['loss'] for x in local])
        gaps=np.array([x['models'][name]['gap'] for x in local])
        rec=dict(correct=int(sum(z==Y)),per_seed=(z==Y).reshape(3,-1).sum(axis=1).tolist(),
                  loss_mean=float(losses.mean()),gap_mean=float(gaps.mean()),projected_correct=int(sum(q==Y)),
                  drift=compare(data[:,0,0],z,Y),refit_change=compare(z,q,Y))
        if gpu:
            t=times[name]
            rec.update(median_ms=float(np.median(t)),iqr_ms=np.quantile(t,[.25,.75]).tolist(),
                       without_center_ms=float(np.median(t-center_ms)),ratio_to_direct=float(np.median(t/times['direct'])),
                       faster_than_direct=int(sum(t<times['direct'])))
        out['summary'][name]=rec
    if gpu:
        out['frontiers']={name:front(out['summary'],name) for name in ('accuracy','loss')}
    out['paired']={}
    for a,b in [('warm50','project50'),('joint200','warm50'),('project50','project200'),('direct','head200')]:
        i=tags.index(a); j=tags.index(b)
        rec=compare(data[:,i,0],data[:,j,0],Y)
        if gpu:
            rec.update(median_ratio=float(np.median(times[a]/times[b])),a_faster=int(sum(times[a]<times[b])))
        out['paired'][a+'_to_'+b]=rec
    return out
if __name__=='__main__':
    r=report(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    print({k:v for k,v in r.items() if k!='summary'})
    for k,v in r['summary'].items():print(k,v['correct'],v['per_seed'],v['loss_mean'],v['gap_mean'],v.get('median_ms'))
    (HERE/'RESULT.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')

