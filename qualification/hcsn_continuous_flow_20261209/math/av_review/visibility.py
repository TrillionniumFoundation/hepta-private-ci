"""Supplementary mutation checks of the released local extraction code.

Only the source files bound to the AV result hashes are imported.
Archived programs are not run. All changes to tensors are in memory.
"""
import independent as r
import sys
import argparse
from pathlib import Path
import json
import numpy as np


def signature(tensors):
    return [r.dbytes(np.ascontiguousarray(t).tobytes()) for t in tensors]


def delta_check(raw,anchors):
    stats=[]
    for idx,part in enumerate(raw):
        audio=video=0.
        for a,v,controls in part:
            da=abs(a[1:,:16]-a[:-1,:16])
            audio=max(audio,r.peak(da-a[1:,16:]))
            assert not a[0,16:].any() and not v[0,16:].any()
            video=max(video,r.peak(1.-v[:,:16].mean(1)-controls[:,2]),r.peak(v[:,16:].mean(1)-controls[:,3]))
        assert audio<4.e-6 and video<1.e-6
        rows=anchors[idx]
        stats.append(dict(audio_abs_first_difference_roundoff=audio,
                       video_motion_darkness_roundoff=video,
                       audio_nonzero_at_first=int(sum(part[c][0][t-7,16:].any() for _,c,t in rows)),
                       video_nonzero_at_first=int(sum(part[c][1][t-7,16:].any() for _,c,t in rows))))
    return stats


def change_future(part,idx,ref):
    """Preserve everything through t. Repeat the frame at t in place of the future."""
    changed=np.zeros((2,2,5),int)
    moved=np.zeros((2,2),int)
    for direction in [0,1]:
        axis=[ref[f'CCA_{k}_axis'] for k in [direction,1-direction]]
        def normalized(x,W):
            p=(x@W).reshape(len(x),-1)
            return p/np.maximum(np.linalg.norm(p,axis=1,keepdims=True),1.e-12)
        for i in range(24,48):
            pick=idx[:,1]==i
            end=idx[pick,2]
            raw_q=part[direction][i,end[:,None]+np.arange(-7,1)]
            query=normalized(raw_q,axis[0])
            for alternate in [0,1]:
                donor=i if not alternate else (i+1 if i%2==0 else i-1)
                both=[]
                for base in [True,False]:
                    scores=[]
                    for shift in r.OFFSETS:
                        time=end[:,None]+np.arange(-7,1)+shift
                        if not base:
                            time=np.minimum(time,end[:,None])
                        key=normalized(part[1-direction][donor,time],axis[1])
                        scores.append((query*key).sum(-1))
                    both.append(np.stack(scores,axis=-1))
                stored=ref['target'][direction*2+alternate,0,pick]
                assert r.peak(stored-both[0])<1.e-10
                changed[direction,alternate]+=np.sum(abs(both[0]-both[1])>1.e-10,axis=0)
                moved[direction,alternate]+=np.sum(both[0].argmax(1)!=both[1].argmax(1))
    assert np.all(changed[:,:,:3]==0)
    assert np.all(changed[:,:,3:]>0)
    return dict(scores_changed_by_shift=changed.sum((0,1)).tolist(),
                winners_changed=int(moved.sum()),n=int(4*len(idx)))


def run(archive,folder,pair_folder,bank_file):
    src=r.ROOT/'av_boundary'
    scores=json.loads((folder/'RESULT.json').read_text())
    params=json.loads((pair_folder/'RESULT.json').read_text())
    assert scores['source']==r.digest(src/'sync.py')
    assert params['source']==r.digest(src/'pair.py')
    assert r.digest(folder/'AV.npz')==scores['evidence']
    sys.path.insert(0,str(src))
    import sync,pair
    assert Path(sync.__file__).resolve()==(src/'sync.py').resolve()
    assert Path(pair.__file__).resolve()==(src/'pair.py').resolve()
    tbl=np.load(bank_file,allow_pickle=False)['table']
    assert r.dbytes(tbl.tobytes())==scores['table']
    original,_,_=r.read_archive(archive,scores['pins'])
    ref=dict(np.load(folder/'AV.npz',allow_pickle=False))
    data,_,_=sync.prepare(archive)
    first,lengths=data[0]
    obs,meta=sync.sample(data[0],True)
    inputs=signature(obs)
    frozen=signature(pair.windows(data[0],tbl,True))
    fits={k:sync.fit(data[0],k) for k in ('CCA','Signed')}
    # Every single held participant's entire support is made unavailable.
    for i in range(12):
        n=lengths.copy()
        views=[z.copy() for z in first]
        missing=slice(24+2*i,26+2*i)
        n[missing]=0
        for z in views:
            z[missing]=np.nan
        slices,indices=sync.sample((views,n),True)
        assert signature(slices)==inputs and np.array_equal(meta,indices)
    # Also remove all held arrays, IDs and lengths physically.
    minimal=([z[:24].copy() for z in first],lengths[:24].copy())
    assert signature(pair.windows(minimal,tbl,True))==frozen
    for key,value in fits.items():
        m=sync.fit(minimal,key)
        assert all(np.array_equal(q,w) for p,v in zip(m,value) for q,w in zip(p,v))
    anchors=[]
    future=[]
    for i,(part,n) in enumerate(data):
        x,idx=sync.sample((part,n),False)
        anchors.append(idx)
        test=[v.copy() for v in part]
        for v in test:
            v[:24]=np.nan
            for j,size in enumerate(n[24:],24):
                v[j,size:]=np.nan
        windows,ident=sync.sample((test,n),False)
        assert np.array_equal(idx,ident) and signature(x)==signature(windows)
        ref['target']=ref[f'CCA_Level_statement{i+1}_scores']
        future.append(change_future(part,idx,ref))
    return dict(train_input_hashes=inputs,train_transformed_hashes=frozen,
                held_removed_single_actors=12,all_held_removed=True,
                all_parameters_inputs_unchanged=True,
                test_inputs_unchanged_with_train_and_padding_nan=True,
                delta_checks=delta_check(original,anchors),repeat_future_audit=future)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['archive','folder','pair_folder','bank','output']:
        p.add_argument(name,type=Path)
    a=p.parse_args()
    result=run(a.archive,a.folder,a.pair_folder,a.bank)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)

