"""Reconstruct R12 counts from held predictions and compare CPU and provider fields."""
from pathlib import Path
import os,json,sys,numpy as np
from hashlib import sha256
if __name__=='__main__': os.sched_setaffinity(0,{2})
HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]/'optical_study'
R11=HERE.parent/'support'
sha=lambda f:sha256(f.read_bytes()).hexdigest()
read=lambda f:json.loads(f.read_bytes())
peak=lambda x:float(abs(x).max())

def report(gpu):
    a=read(HERE/'CPU.json')
    ref=read(STUDY/'MASS_CPU.json')
    assert ref['version']==12 and ref['source']==sha(STUDY/'mass.py')
    assert a['held_sha']==sha(HERE/'HELD.npz')
    assert a['r11_sha']==sha(R11/'CPU.json') and read(R11/'CPU.json')['predictions_sha']==sha(R11/'HELD.npz')
    b=np.load(HERE/'HELD.npz',allow_pickle=False)
    old=np.load(R11/'HELD.npz',allow_pickle=False)
    Y=b['labels']
    assert np.array_equal(Y,old['labels']) and len(Y)==1797
    assert len(a['records'])==len(ref['records'])==90
    result=dict(cpu_sha=sha(HERE/'CPU.json'),held_sha=a['held_sha'],reference_sha=sha(STUDY/'MASS_CPU.json'),
                experiments=90,ledger=0,held_predictions=0,initial_records=0,cpu_max_deviations={},
                mode_order=a['modes'],summary={})
    if gpu:
        g=read(gpu)
        assert g['schema']=='hepta.optical.r12' and g['passed'] and g['input_sha']==a['input_sha']
        assert len(g['folds'])==45 and g['root_error']<1e-9
        result['provider']=dict(sha=sha(gpu),hardware=g['hardware'],torch=g['torch'],root_error=g['root_error'],
              compared_blocks=0,checked_integer_fields=0,peak_outside_error=0.,peak_held_ce_delta=0.,
              peak_solver_sum_delta=0.,peak_fraction_delta=0.,individual_predictions_recorded=False)
    for j,(r,s) in enumerate(zip(a['records'],ref['records'])):
        assert r[:6]==s[:6]
        start,seed,arm,policy,pairs,correct,loss,after,rows=r
        assert seed==[271,577,911][j//30] and arm==['RBF','CountExact','SmoothExact'][(j//2)%3] and policy==j%2
        idx=np.array_split(np.arange(len(Y)),5)[j//6%5]
        assert start==idx[0]
        y=Y[idx]
        key=f'{seed}_{start}_{arm}'
        p=old[key+'_initial']
        assert sum(p==y)==correct
        pred=b[key][policy]
        assert pred.shape==(3,5,len(y))
        for k in range(3):
            prev=p
            for t,pair in enumerate(pairs):
                now=pred[k,t]
                external=~np.isin(y,pair)
                lost=(prev==y)&(now!=y)
                gained=(prev!=y)&(now==y)
                flip=(np.isin(prev,pair)!=np.isin(now,pair))
                events=[sum(lost),sum(gained),sum(external&lost),sum(external&gained),sum(flip)]
                assert rows[t][k][6:]==events
                if k<2:assert events[2]==0
                if k==0:assert events[4]==events[3]==0
                assert sum(now==y)-sum(prev==y)==events[1]-events[0]
                result['ledger']+=1
                result['held_predictions']+=len(y)
                prev=now
            assert sum(prev==y)==after[k][0]
        result['initial_records']+=1
        A=np.array(rows); B=np.array(s[8])
        assert np.array_equal(A[:,:,6:],B[:,:,6:]) and np.array_equal(np.array(after)[:,0],np.array(s[7])[:,0])
        dev={'base_nll':abs(loss-s[6]),'held_nll':peak(np.subtract(after,s[7])),
             'scalars':peak(A[:,:,0]-B[:,:,0]),'train_improvements':peak(A[:,:,1]-B[:,:,1]),
             'derivatives':peak(A[:,:,2:5]-B[:,:,2:5]),'outside':peak(A[:,:,5]-B[:,:,5])}
        for field,d in dev.items():
            assert d<1e-8
            result['cpu_max_deviations'][field]=max(result['cpu_max_deviations'].get(field,0),d)
        if gpu:
            source=g['folds'][j//2]
            assert source[:3]==r[:3]
            n,nll,counts,stats,err,worst=source[3+policy]
            assert np.array_equal(n,np.array(after)[:,0])
            assert np.array_equal(counts,A[:,:,6:].sum(axis=0))
            gp=result['provider']
            gp['compared_blocks']+=1
            gp['checked_integer_fields']+=18
            gp['peak_outside_error']=max(gp['peak_outside_error'],float(err))
            gp['peak_held_ce_delta']=max(gp['peak_held_ce_delta'],peak(np.array(nll)-np.array(after)[:,1]))
            gp['peak_solver_sum_delta']=max(gp['peak_solver_sum_delta'],peak(np.array(stats)-A[:,:,:5].sum(axis=0)))
            gp['peak_fraction_delta']=max(gp['peak_fraction_delta'],peak(np.array(worst)-abs(A[:,:,0]-1).max(axis=0)))
            assert gp['peak_outside_error']<2e-13 and max(gp['peak_held_ce_delta'],gp['peak_solver_sum_delta'],gp['peak_fraction_delta'])<1e-8
    allrows=np.array([r[8] for r in a['records']]).reshape(-1,3,11)
    assert np.all(allrows[:,:,0]==1.) and np.all(allrows[:,:,4]<0)
    assert (allrows[:,:,5]<2e-13).all() and (allrows[:,:,1]>0).all()
    result['controls']=dict(all_fraction_one=True,max_terminal_derivative=allrows[:,:,4].max(axis=0).tolist(),
             min_train_improvement=allrows[:,:,1].min(axis=0).tolist(),max_outside=float(allrows[:,:,5].max()))
    for name,x in ref['summary'].items():
        select=[i for i,r in enumerate(a['records']) if r[2]+str(r[3])==name]
        subset=[a['records'][i] for i in select]
        assert len(subset)==15
        uv=np.array([r[8] for r in subset]).reshape(-1,3,11)
        final=np.array([r[7] for r in subset])
        diagnostics=[a['diagnostics'][i] for i in select]
        item=dict(initial=sum(r[5] for r in subset),initial_nll=sum(r[6] for r in subset)/5391,modes={})
        assert abs(item['initial_nll']-x['base'][1])<1e-10 and item['initial']==x['base'][0]
        for k,mode in enumerate(a['modes']):
            q=uv[:,k]
            diags=[z[k] for z in diagnostics]
            rec={j:(max if j.endswith('error') else sum)(r[j] for r in diags) for j in diags[0]}
            rec.update(correct=int(sum(final[:,k,0])),per_seed=final[:,k,0].reshape(3,5).sum(axis=1).astype(int).tolist(),
                  nll=float(sum(final[:,k,1])/5391),train_drop=float(sum(q[:,1])),events=q[:,6:].sum(axis=0).astype(int).tolist())
            assert rec['correct']==x['correct'][k] and abs(rec['nll']-x['nll'][k])<1e-10
            assert abs(rec['train_drop']-x['train_decrease'][k])<1e-8
            assert rec['events']==x['transitions'][k] and x['no_op'][k]==0
            assert abs(float(q[:,5].max())-x['max_outside'][k])<2e-13
            item['modes'][mode]=rec
        result['summary'][name]=item
    return result
if __name__=='__main__':
    z=report(None)
    for name in sys.argv[1:]:
        path=Path(name)
        r=report(path)
        z.setdefault('providers',{})[path.name]=r['provider']
    print({k:v for k,v in z.items() if k!='summary'})
    for k,d in z['summary'].items():
        print(k,d['initial'],[(q['correct'],q['events'],q['held_loss_up'],q['positive_support'],q['outside_pred_changes']) for q in d['modes'].values()])
    (HERE/'RESULT.json').write_text(json.dumps(z,indent=2,allow_nan=False)+'\n')

