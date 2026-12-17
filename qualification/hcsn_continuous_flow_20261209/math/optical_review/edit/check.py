"""Verify independent classification transitions and, separately, provider evidence."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
if __name__=='__main__':
    os.sched_setaffinity(0,{2})
import argparse
import json
import hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
ARMS=['RBF','CountExact','SmoothExact']
MODES=['edit','head']
FIELDS=['n','before','after','lost','gained','changed']
hashbytes=lambda b:hashlib.sha256(b).hexdigest()
digest=lambda p:hashbytes(p.read_bytes())
read=lambda p:json.loads(p.read_text())


def confusion(truth,prev,pred,mask):
    table=np.bincount(2*(prev==truth)[mask].astype(int)+(pred==truth)[mask].astype(int),minlength=4)
    return [int(mask.sum()),int(table[2]+table[3]),int(table[1]+table[3]),
            int(table[2]),int(table[1]),int(np.sum(pred[mask]!=prev[mask]))]


def stats(x):
    x=np.asarray(x)
    assert np.all(np.isfinite(x))
    return dict(zip(['min','q25','median','q75','max','mean'],map(float,[*np.percentile(x,[0,25,50,75,100]),x.mean()])))


def cpu_summary(data,file):
    assert data['held_sha']==digest(file)
    stored=dict(np.load(file,allow_pickle=False))
    labels=stored['labels'].astype(np.int64)
    assert len(labels)==1797 and data['arms']==ARMS and data['transition_fields']==FIELDS
    assert len(data['folds'])==15 and len(stored)==271
    n=[];worst=np.zeros(4)
    pairs=['outside','future','previous','arriving','all']
    out=dict(input_sha=data['input_sha'],held_sha=data['held_sha'],arms={},
             initial_and_updates_fitted=0,steps_per_strategy=0,step_held_predictions=0)
    for a in ARMS:
        trajectories=[]
        transitions=np.zeros((2,5,5,6),int)
        unstable=np.zeros((2,2),int)
        disagreement=np.zeros((6,3),int)
        for k,fold in enumerate(data['folds']):
            seed,lo,m=fold['seed'],fold['start'],fold['n']
            assert seed==[271,577,911][k//5]
            assert (lo,m)==[(0,360),(360,360),(720,359),(1079,359),(1438,359)][k%5]
            left=np.r_[np.arange(lo),np.arange(lo+m,len(labels))]
            stream=left[np.arange(len(left))%5==0]
            init=left[np.arange(len(left))%5!=0]
            class_counts=np.bincount(labels[init],minlength=10)
            assert min(class_counts)>0
            n.append(class_counts)
            ids=[init]+[stream[(labels[stream]//2)==i] for i in range(5)]
            assert hashbytes(np.concatenate(ids).astype('<i8').tobytes())==fold['stream_sha']
            y=labels[lo:lo+m]
            tag=f'{seed}_{lo}_'
            predictions=np.stack([stored[f'{tag}{step}_{a}'] for step in range(6)])
            assert predictions.shape==(6,2,m) and np.array_equal(*predictions[0])
            ok=predictions==y[None,None,:]
            trajectories.append(ok.sum(-1))
            lost=np.zeros((2,m),bool)
            touched=lost.copy()
            for j,r in enumerate(fold['steps']):
                assert r['n_train']==len(np.concatenate(ids[:j+1]))
                assert r['changed_centers']<=10
                rec=r['models'][a]
                worst=np.maximum(worst,[r['design_absmax']]+rec['full_edit_error'])
                before=predictions[max(0,j-1)]
                now=predictions[j]
                fields=['disagreement_full_head','full_correct_head_wrong','head_correct_full_wrong']
                counts=[np.sum(now[0]!=now[1]),np.sum(ok[j,0]&~ok[j,1]),np.sum(~ok[j,0]&ok[j,1])]
                assert [rec[t] for t in fields]==counts
                disagreement[j]+=counts
                out['initial_and_updates_fitted']+=1
                if j:
                    out['steps_per_strategy']+=1
                    out['step_held_predictions']+=m
                for s,mode in enumerate(MODES):
                    d=rec[mode]
                    assert hashbytes(now[s].tobytes())==d['pred_sha'] and int(ok[j,s].sum())==d['correct']
                    if j:
                        current=(y==2*j-2)|(y==2*j-1)
                        masks=[~current,y>=2*j,y<2*j-2,current,np.ones(m,bool)]
                        for l,(name,mask) in enumerate(zip(pairs,masks)):
                            actual=confusion(y,before[s],now[s],mask)
                            assert d['change'][name]==actual
                            transitions[s,j-1,l]+=actual
                        assert d['vs_initial']==confusion(y,predictions[0,s],now[s],masks[-1])
                        lost[s]|=~current & ok[j-1,s] & ~ok[j,s]
                        touched[s]|=~current & (before[s]!=now[s])
            unstable[:,0]+=lost.sum(1)
            unstable[:,1]+=touched.sum(1)
        totals=np.stack(trajectories)
        d=dict(full_vs_head_by_step=disagreement.tolist())
        for i,mode in enumerate(MODES):
            z=totals[:,:,i]
            delta=z[:,5]-z[:,0]
            events={name:dict(zip(FIELDS,transitions[i,:,j,:].sum(0).tolist())) for j,name in enumerate(pairs)}
            assert events['arriving']['n']==5391 and events['outside']['n']==21564
            assert events['all']['after']-events['all']['before']==delta.sum()
            sub=dict(correct=z.sum(0).tolist(),per_seed=z.reshape(3,5,6).sum(1).tolist(),
                     delta_per_fold=delta.reshape(3,5).sum(0).tolist(),
                     delta_better_equal_worse=[int(np.sum(t)) for t in (delta>0,delta==0,delta<0)],
                     outside_ever_lost=int(unstable[i,0]),outside_ever_changed=int(unstable[i,1]),
                     transitions=events,per_step={name:transitions[i,:,j,:].tolist() for j,name in enumerate(pairs)})
            d[mode]=sub
        out['arms'][a]=d
    out['smallest_initial_per_class']=int(np.min(n))
    out['max_error']=dict(zip(['design','slope','intercept','score'],worst.tolist()))
    return out


def gpu_summary(local,remote):
    assert remote['schema']=='hepta.optical.r9' and remote['passed'] and remote['device']=='cuda'
    assert remote['input_sha']==local['input_sha'] and len(remote['folds'])==len(local['folds'])==15
    assert 0<=remote['root_error']<1.e-9
    out=dict(hardware=remote['hardware'],torch=remote['torch'],setup_ms=remote['setup_ns']/1e6,
             gpu_update_max_error=0.,edit_hash_matches=0,edit_top1_count=0,head_aggregate_matches=0,
             bp=[],arms={},separate_frozen_hash_saved=False)
    times={arm:[] for arm in ARMS}
    order=[]
    for i,(cpu,gpu) in enumerate(zip(local['folds'],remote['folds'])):
        assert [cpu[v] for v in ['seed','start','n']]==[gpu[v] for v in ['seed','start','n']]
        assert len(gpu['rows'])==5
        first=cpu['steps'][0]
        for arm in ARMS:
            assert gpu['initial'][arm][1]==first['models'][arm]['edit']['correct']
        bp_init_ns,bp_init_ok=gpu['initial']['bp']
        track=dict(initial=[bp_init_ns,bp_init_ok],history=[])
        for j,row in enumerate(gpu['rows']):
            assert len(row)==6 and len(row[2])==4
            step=cpu['steps'][j+1]
            assert row[0]==step['n_train']
            assert 0<row[2][0] and 0<=row[2][1]<=gpu['n'] and 0<=sum(row[2][2:])<=row[1]
            track['history'].append(row[2])
            order.append((j+1+i%5+i//5)%2)
            for a,line in zip(ARMS,row[3:]):
                assert len(line)==11 and min(line[:3])>0
                target=step['models'][a]
                for m,start in [('edit',3),('head',6)]:
                    src=target[m]
                    f=src['change']['outside']
                    assert f[0]==row[1]
                    assert line[start:start+3]==[src['correct'],f[3],f[4]],(i,j,a,m)
                assert line[10]==target['edit']['pred_sha'],(i,j,a)
                assert 0<=line[9]<1.e-8
                out['edit_hash_matches']+=1
                out['head_aggregate_matches']+=1
                out['edit_top1_count']+=gpu['n']
                out['gpu_update_max_error']=max(out['gpu_update_max_error'],line[9])
                times[a].append(line[:3])
        out['bp'].append(track)
    pre=np.array([r['initial'] for r in out['bp']])
    after=np.array([r['history'] for r in out['bp']])
    t_bp=after[:,:,0].reshape(-1)*1.e-6
    bp_total=[int(pre[:,1].sum())]+after[:,:,1].sum(0).tolist()
    lost,gain=after[:,:,2:].sum((0,1)).tolist()
    out['bp_result']=dict(correct=bp_total,outside_lost=lost,outside_gain=gain,
                 arriving_net=int(bp_total[-1]-bp_total[0]+lost-gain),
                 paired_initial_ms=stats(pre[:,0]*1.e-6),step_ms=stats(t_bp))
    for a in ARMS:
        vals=np.array(times[a])*1.e-6
        edit,full,head=vals.T
        ratio=full/edit
        out['arms'][a]=dict(initial_ms=stats([r['initial'][a][0]*1e-6 for r in remote['folds']]),
                edit_ms=stats(edit),full_ms=stats(full),head_ms=stats(head),
                ratio_full_over_edit=stats(ratio),ratio_bp_over_edit=stats(t_bp/edit),
                ratio_bp_over_head=stats(t_bp/head),
                ratio_full_over_edit_when_edit_first=stats(ratio[np.array(order)==1]),
                ratio_full_over_edit_when_full_first=stats(ratio[np.array(order)==0]),
                edit_faster_than_full=int(np.sum(edit<full)),edit_faster_than_bp=int(np.sum(edit<t_bp)),
                head_faster_than_bp=int(np.sum(head<t_bp)))
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    parser.add_argument('--device-result',type=Path)
    args=parser.parse_args()
    data=read(HERE/'CPU.json')
    report=cpu_summary(data,HERE/'HELD.npz')
    if args.device_result:
        report['provider_sha']=digest(args.device_result)
        report['provider']=gpu_summary(data,read(args.device_result))
    with args.destination.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

