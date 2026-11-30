"""Write exact additive or affine output corrections using only earlier paired ECG and pulse windows."""
import argparse
import json
from pathlib import Path
import time
import numpy as np
try:
    from model import ARMS,Dictionary,average,basis,sensors
except ImportError:
    from function_model import ARMS,Dictionary,average,basis,sensors


def run(args):
    panel=np.load(args.panel);ids=np.flatnonzero(panel['partition']==2)
    ecg=panel['ecg'][ids].astype('f8');ppg=panel['ppg'][ids].astype('f8')
    rec=panel['record'][ids];sub=panel['subject'][ids];starts=panel['start'][ids]
    tf=basis(256,48);tc=basis(64,48);proj=np.linalg.pinv(tc.T)
    true64=average(ppg,64);costs={};vectors={};sizes={}
    grid=sensors(ecg,64);tab=json.loads(args.table.read_bytes())
    for seed in [38071,38113,38287]:
        saved=np.load(args.out/f'{seed}.npz');branch=Dictionary(tab,seed);raw=(grid-saved['sensor_mean'])/saved['sensor_std']
        for arm in ARMS:
            W=saved[arm+'_w'];coef=branch.features(raw,arm)[:,:len(W)]@W+saved[arm+'_b']
            unedited=coef@tf.T;pred64=coef@tc.T
            for k in [1,4,16]:
                evs=[]
                for record in np.unique(rec):
                    t_ids=np.flatnonzero(rec==record);t_ids=t_ids[np.argsort(starts[t_ids])]
                    support=t_ids[:k];score=t_ids[16:]
                    assert starts[support[-1]]+256<=starts[score[0]]
                    p=pred64[support];y=true64[support];diff=y-p
                    t=time.perf_counter();dc=float(diff.mean())
                    x0=p-p.mean();den=float(np.sum(x0*x0))
                    gain=float(np.sum(x0*(y-y.mean()))/den) if den>1e-12 else 1.
                    bias=float(y.mean()-gain*p.mean())
                    shift=diff.mean(0)@proj
                    # A pure DC edit leaves all within-window differences intact.
                    made={'frozen':unedited[score],'DC':unedited[score]+dc,'affine':gain*unedited[score]+bias,
                          'residual48':(coef[score]+shift)@tf.T,
                          'support_mean':np.broadcast_to((y.mean(0)@proj)@tf.T,(len(score),256))}
                    costs.setdefault((arm,k),[]).append(time.perf_counter()-t)
                    for name,q in made.items():
                        key=f'{arm}_{k}_{name}';loss=np.mean((q-ppg[score])**2,axis=1)
                        u=q-q.mean(1,keepdims=True);v=ppg[score]-ppg[score].mean(1,keepdims=True)
                        shape=np.mean((u-v)**2,axis=1);offset=(q.mean(1)-ppg[score].mean(1))**2
                        assert abs(loss-shape-offset).max()<1e-12
                        rows=vectors.setdefault((seed,key),[]);rows.append(np.column_stack([loss,shape,offset]))
                    evs.extend(score)
                sizes[k]=len(evs)
    ref_ids=np.array(evs);subjects,gr=np.unique(sub[ref_ids],return_inverse=True)
    n=np.bincount(gr);picks=np.random.default_rng(81306).integers(0,len(n),size=(10000,len(n)));res={};archive={'subject':sub[ref_ids],'record':rec[ref_ids],'start':starts[ref_ids]}
    for k in [1,4,16]:
        for arm in ARMS:
            allv={}
            for name in ['frozen','DC','affine','residual48','support_mean']:
                key=f'{arm}_{k}_{name}'
                v=np.mean([np.vstack(vectors[s,key]) for s in [38071,38113,38287]],axis=0)
                allv[name]=v;archive[key]=v
            for name,v in allv.items():
                diff=v[:,0]-allv['frozen'][:,0];sums=np.bincount(gr,weights=diff)
                ci=np.quantile(sums[picks].sum(1)/n[picks].sum(1),[.025,.975])
                res[f'{arm}_{k}_{name}']=dict(MSE=float(v[:,0].mean()),shape_MSE=float(v[:,1].mean()),offset_MSE=float(v[:,2].mean()),
                    minus_frozen=float(diff.mean()),subject_CI=ci.tolist())
    np.savez_compressed(args.out/'calibration_windows.npz',**archive)
    result=dict(test_subjects=len(subjects),records=len(np.unique(rec)),test_windows=len(ref_ids),scores=res,
        supports=[1,4,16],calibration_seconds_per_record={str(k):float(np.mean(v)) for k,v in costs.items()})
    (args.out/'calibration.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['panel','table','out']:p.add_argument(name,type=Path)
    run(p.parse_args())
