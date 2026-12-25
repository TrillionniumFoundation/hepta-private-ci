"""Independent audit of historical and revised temporal correspondence scores.

No archive code is executed. Input-derived frames, model weights and score arrays
are used locally and not written to the output.
"""
import os
for k in ["OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"]:
    os.environ[k]="1"
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from zipfile import ZipFile
import itertools
import numpy as np
from scipy.linalg import svd
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parent.parent
MODES = ('audio','video')
ARMS = ['Linear','Sigmoid','LastHX','Gate','Flow','Exact','Cut']
OFFSETS = (-6,-3,0,3,6)
TOL = 1.e-7
SIGNS = 2.*((np.arange(4096)[:,None] >> np.arange(12)) & 1)-1.
GRID = np.linspace(0.,4.,16385)
dbytes = lambda b:sha256(b).hexdigest()
digest = lambda p:dbytes(p.read_bytes())
peak = lambda d:float(np.max(np.abs(d)))


def read_archive(archive,pins):
    old = {}
    sources = []
    checks = {}
    frames = []
    clips = set()
    with ZipFile(archive) as z:
        def fetch(name):
            name = 'av_sync_'+name
            b = z.read(name)
            checks[name] = dbytes(b)
            return b
        for i,prefix in enumerate(['','statement2_']):
            key = prefix+'features.npz'
            meta = json.loads(fetch(prefix+'sources.json'))
            data = np.load(BytesIO(fetch(key)),allow_pickle=False)
            assert meta['features_sha256']==checks['av_sync_'+key]==pins['av_sync_'+key]
            assert np.array_equal(data['actors'],1+np.arange(48)//2)
            assert len(meta['clips'])==(48 if i==0 else 24)
            assert meta['doi']=='10.5281/zenodo.1188976' and meta['license']['id']=='cc-by-nc-sa-4.0'
            n = data['lengths']
            arr = [data[k].astype(float) for k in (*MODES, 'raw')]
            current = []
            for j,m in enumerate(n):
                for x in arr:
                    assert np.all(x[j,m:]==0.) and np.isfinite(x[j,:m]).all()
                current.append(tuple(x[j,:m] for x in arr))
                if i and j<24:
                    assert all(np.array_equal(a,b) for a,b in zip(frames[0][j],current[-1]))
                    continue
                row = meta['clips'][j-24*i]
                assert row['frames']==m and row['actor']==j//2+1
                assert row['member'].endswith(f'/01-01-{2+j%2:02}-01-{1+i:02}-01-{j//2+1:02}.mp4')
                assert row['mp4_sha256'] not in clips and len(row['mp4_sha256'])==64
                clips.add(row['mp4_sha256'])
                assert row['max_PTS_midpoint_error'] <= .021
                for stream in row['streams']:
                    assert abs(float(stream['start_time']))<=1.e-6
            assert np.array_equal(n,np.array([len(t[0]) for t in current]))
            frames.append(current)
            sources.append(dict(recordings=len(meta['clips']),max_midpoint_seconds=max(row['max_PTS_midpoint_error'] for row in meta['clips'])))
        old['weights']=dict(np.load(BytesIO(fetch('cca_weights.npz')),allow_pickle=False))
        old['evidence']=[np.load(BytesIO(fetch(f)),allow_pickle=False)[k]
                         for f,k in [('control_scores.npz','cca'),('statement2_scores.npz','cca_0')]]
        old['summary']=[json.loads(fetch(f))[k]['cca']
                        for f,k in [('control_results.json','methods'),('statement2_results.json','actor_summaries')]]
        for doc in ['common.py','protocol.md','statement2_protocol.md','prepare.py','statement2_prepare.py','statement2_score.py']:
            fetch(doc)
    return frames,old,dict(files=checks,recording_hash_count=len(clips),sources=sources,training_equal=True)


def normalize(frames,bank):
    train = [np.vstack([c[k] for c in frames[0][:24]]) for k in range(2)]
    mean = np.stack([t.sum(0)/len(t) for t in train])
    scale = np.stack([np.maximum(np.sqrt(np.mean((a-m)**2,axis=0)),1e-4) for a,m in zip(train,mean)])
    err = max(peak(mean-bank['mean']),peak(scale-bank['std']))
    assert err<1e-12
    normalized = [[tuple((c[k]-mean[k])/scale[k] for k in range(2)) for c in st] for st in frames]
    return normalized,err


def presentation(train):
    records = []
    pos = []
    weights = []
    lag_weight = []
    for a,b in train:
        n = len(a)
        # One central window covers bins [start, start+7]. Its earliest and
        # latest shifted candidate must both stay within this recording.
        starts = range(6, n-7-6)
        records.append(len(starts))
        weights.append(np.convolve(np.ones(len(starts),dtype=int),np.ones(8,dtype=int)))
        lag_weight.append(np.convolve(np.ones(len(starts),dtype=int),np.ones(7,dtype=int)))
        pos.append(np.arange(6,n-6))
    w = np.concatenate(weights)
    arr = [np.vstack([pair[k] for pair in train]) for k in range(2)]
    total = len(arr[0])
    center = [np.vstack([pair[k][i] for pair,i in zip(train,pos)]) for k in range(2)]
    assert len(w)==len(center[0])
    assert w.sum()==8*sum(records)
    summary=dict(valid_frames=total,unique_central_frames=len(w),excluded_edges=total-len(w),
                 windows=sum(records),frame_appearances=int(w.sum()),weight_histogram=dict(Counter(w.tolist())))
    return arr,center,w,np.concatenate(lag_weight),pos,summary


def fit(train,desc,support,denom,rms,signed=False):
    allframes,central,repeated,lag,pos,_ = desc
    if support=='all':
        data = allframes
        weight = np.ones(len(data[0]))
    else:
        data = central
        weight = repeated if support=='repeat' else np.ones(len(central[0]))
    n = weight.sum()-denom
    a,b = data
    cross = a.T@(weight[:,None]*b)
    if signed:
        assert support=='repeat'
        for shift in [-6,-3,3,6]:
            u,v=[np.vstack([pair[k][i+shift] for pair,i in zip(train,pos)]) for k in range(2)]
            cross -= (u.T@(weight[:,None]*b)+a.T@(weight[:,None]*v))/8
    # Triangular whitening instead of the historical symmetric square root.
    L = [np.linalg.cholesky(v.T@(v*weight[:,None])/n+.1*np.eye(32)) for v in data]
    whitened = np.linalg.solve(L[1],np.linalg.solve(L[0],cross/n).T).T
    u,d,vt = svd(whitened,lapack_driver='gesvd')
    assert np.min(-np.diff(d[:13]))>1.e-10
    R = [np.linalg.solve(l.T,side[:,:12]) for l,side in zip(L,(u,vt.T))]
    if rms:
        R = [r/np.maximum(np.sqrt(weight@(v@r)**2/weight.sum()),1.e-8) for v,r in zip(data,R)]
    beta=[]
    for k,r in enumerate(R):
        previous = np.vstack([pair[k][i[:-1]] for pair,i in zip(train,pos)])@r
        current = np.vstack([pair[k][i[1:]] for pair,i in zip(train,pos)])@r
        beta.append((lag@(current*previous))/np.maximum(lag@(previous**2),1.e-8))
    return R,beta,d[:12]


def axis_diff(proj,target):
    sign = np.sign(np.sum(proj[0]*target[0],axis=0))
    assert np.all(abs(sign)==1.)
    return max(peak(r*sign-s) for r,s in zip(proj,target))


def window(v):
    return np.lib.stride_tricks.sliding_window_view(v,8,axis=0).swapaxes(-1,-2)


def features(X,table):
    # X is [window, time, component]. Each window resets both event states.
    def side(a):
        d = (2.-a)/6.
        y,f,u,g = [np.interp(d,GRID,col) for col in table.T]
        shape = (len(a),a.shape[-1])
        p,q,flow,gate,r,off = (np.zeros(shape) for _ in range(6))
        stream = []
        for j in range(a.shape[1]):
            q = (1-q)*g[:,j]
            p = (1-p)*f[:,j]
            gate = (1-q)*gate+q*u[:,j]
            flow = (1-p)*flow+p*y[:,j]
            r,off = (1.-f[:,j])*r+off,p*y[:,j]
            stream.append(np.stack([u[:,j],y[:,j],gate,flow,r+off]))
        return np.stack(stream,axis=2)
    z = 2.*np.tanh(.5*X)
    return np.concatenate([X[None,...],side(z)-side(-z),np.zeros_like(X)[None,...]])


def encode(held, R, beta, table=None, use_innovation=False):
    output = {}
    for clip,seq in enumerate(held,24):
        for k,m in enumerate(seq):
            projected = m@R[k]
            w = window(projected)
            z = w[:,1:]-w[:,:-1]*beta[k] if use_innovation else w
            raw = z[None,...] if table is None else features(z,table)
            flat = raw.reshape(len(raw),len(w),-1)
            scale = np.maximum(np.sqrt((flat*flat).sum(-1,keepdims=True)),1.e-12)
            output[k,clip]=flat/scale
    return output


def slots(held):
    rows=[]
    frequencies=[]
    possible=0
    for k in range(12):
        ls = [len(held[2*k+i][0]) for i in range(2)]
        starts = range(6,min(ls)-13)
        frequencies.append(len(starts))
        possible += sum(n-19 for n in ls)
        for clip in [24+2*k,25+2*k]:
            rows.extend((13+k,clip,t+7) for t in starts)
    slots=np.array(rows)
    return slots,dict(per_take_by_actor=frequencies,per_direction=len(rows),
                      same_take_without_intersection=possible,excluded_unpairable=possible-len(rows))


def scores(encoded,meta):
    records=[]
    for query in [0,1]:
        by_condition=[]
        for different in [0,1]:
            blocks=[]
            for clip in range(24,48):
                start=meta[meta[:,1]==clip,2]-7
                donor=clip+different*(1-2*(clip%2))
                assert donor//2==clip//2
                ref=encoded[query,clip][:,start]
                candidates=encoded[1-query,donor]
                assert min(start)-6>=0 and max(start)+6<candidates.shape[1]
                blocks.append(np.stack([(ref*candidates[:,start+j]).sum(-1) for j in OFFSETS],axis=-1))
            by_condition.append(np.concatenate(blocks,axis=1))
        records.append(np.stack(by_condition))
    return np.stack(records)


def ranking(score):
    gap=score-score[...,2:3]
    higher=np.count_nonzero(gap>TOL,axis=-1)
    equal=np.count_nonzero(abs(gap)<=TOL,axis=-1)
    top1=(higher==0)/equal
    mrr=sum(np.where(j<equal,1./(higher+1+j),0.) for j in range(5))/equal
    beat=(gap< -TOL).astype(float)+.5*(abs(gap)<=TOL)
    return np.stack([top1,mrr,np.mean(beat[...,[0,1,3,4]],axis=-1),
                     (beat[...,1]+beat[...,3])/2,(beat[...,0]+beat[...,4])/2],axis=-1)


def aggregate(stats,meta):
    return np.stack([stats[:,:,:,meta[:,0]==i,:].mean(3) for i in range(13,25)])


def paired(x):
    v=float(x.mean())
    half=student.ppf(.975,11)*math.sqrt(float(((x-v)**2).sum())/(11*12))
    null=(SIGNS*x).sum(-1)
    return dict(mean=v,lower=v-half,upper=v+half,p_flip=float((abs(null)>=abs(x.sum())-1.e-12).mean()))


def summary(actor):
    same=actor[:,:,0,:,0].mean(1)
    alternate=actor[:,:,1,:,0].mean(1)
    return dict(top1=same.mean(0),alternate=alternate.mean(0),pair=actor[:,:,0,:,2].mean((0,1)),
                top1_each_direction=actor[:,:,0,:,0].mean(0),
                pairing=[paired(a-b) for a,b in zip(same.T,alternate.T)],
                contrasts={ARMS[i]+'_vs_'+ARMS[j]:paired(same[:,i]-same[:,j])
                           for i,j in [(2,0),(4,0),(5,0),(5,4),(5,3)]})


def compare(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b)
        return max(compare(a[k],b[k]) for k in a)
    if isinstance(a,list):
        assert len(a)==len(b)
        return max(compare(x,y) for x,y in zip(a,b))
    return peak(np.asarray(a)-b)


def historical(raw,old,estimates,anchors):
    threshold=np.median(np.concatenate([x[2][:,0] for x in raw[0][:24]]))
    result=[]
    for i,(stats,rows,saved) in enumerate(zip(estimates,old['evidence'],old['summary'])):
        meta=anchors[i]
        pos={(c,t):j for j,(_,c,t) in enumerate(meta)}
        seen=set()
        discrepancy=0.
        for row in rows:
            actor,c,t,alt,d,loud=row[:6].astype(int)
            k=pos[c,t]
            assert actor==meta[k,0]
            assert loud==int(raw[i][c][2][t-7:t+1,0].mean()>threshold)
            discrepancy=max(discrepancy,peak(stats[d,alt,0,k]-row[6:]))
            seen.add((d,alt,c,t))
        assert len(seen)==len(rows)==4*len(meta)
        assert discrepancy<1.e-12
        a=aggregate(stats,meta)
        current={}
        for j,kind in enumerate(['same_take_both','other_take_both']):
            by_actor=a[:,:,j,0].mean(1)
            err=peak(np.asarray(saved[kind]['by_actor'])-by_actor)
            assert err<1e-12
            current[kind]=dict(top1=float(by_actor[:,0].mean()),pair=float(by_actor[:,2].mean()),
                               actor_absmax=err)
        result.append(dict(n_rows=len(rows),metric_absmax=discrepancy,**current))
    return result


def decomposition(d):
    factors=('repeat','divide_N','RMS')
    out={}
    for idx in [0,1]:
        vals={}
        for order in itertools.permutations(range(3)):
            bits=[0,0,0]
            for k in order:
                before=d[''.join(map(str,bits))][idx]['top1']
                bits[k]=1
                after=d[''.join(map(str,bits))][idx]['top1']
                vals.setdefault(factors[k],[]).append(after-before)
        out[str(1+idx)]={k:float(np.mean(v)) for k,v in vals.items()}
        assert abs(sum(out[str(1+idx)].values())-d['111'][idx]['top1']+d['000'][idx]['top1'])<1.e-14
    return out


def audit(zpath,folder,bank_file):
    record=json.loads((folder/'RESULT.json').read_text())
    meta_npz=folder/'AV.npz'
    assert digest(meta_npz)==record['evidence']
    assert digest(ROOT/'av_boundary/sync.py')==record['source']
    assert digest(folder/'RESULT.json')==digest(ROOT/'av_boundary/RESULT.json')
    assert record['ordered_arms']==ARMS
    samples=np.load(meta_npz,allow_pickle=False)
    table=np.load(bank_file,allow_pickle=False)['table']
    assert dbytes(table.tobytes())==record['table']
    assert digest(bank_file)==json.loads((ROOT/'scan_review/NODES.json').read_text())['bank_sha256']
    raw,old,integrity=read_archive(zpath,record['pins'])
    arr,err=normalize(raw,samples)
    train=arr[0][:24]
    held=[x[24:] for x in arr]
    desc=presentation(train)
    anchors,support=zip(*(slots(t) for t in held))
    out=dict(source_integrity=integrity,archive_sha256=digest(zpath),scores_sha256=digest(meta_npz),
             results_sha256=digest(folder/'RESULT.json'),bank_sha256=digest(bank_file),
             normalization_absmax=err,train=desc[-1],held=support,grid={},revised={})
    for support_code,sup in enumerate(['all','repeat','unique']):
        for divide,rms in itertools.product((0,1),repeat=2):
            key=f'{support_code}{divide}{rms}'
            R,beta,d=fit(train,desc,sup,1-divide,rms)
            stats=[ranking(scores(encode(st,R,beta),m)) for st,m in zip(held,anchors)]
            aggs=[aggregate(one,m) for one,m in zip(stats,anchors)]
            out['grid'][key]=[dict(top1=float(a[:,:,0,0,0].mean()),alternate=float(a[:,:,1,0,0].mean()),
                                   pair=float(a[:,:,0,0,2].mean())) for a in aggs]
            if key=='000':
                target=old['weights']
                diff=axis_diff(R,[target[k] for k in MODES])
                corr=peak(d-target['canonical_correlations'])
                assert max(diff,corr)<1.e-10
                out['historical']=dict(axis_absmax=diff,singular_absmax=corr,statement=historical(raw,old,stats,anchors))
    out['contribution_all_orders']=decomposition(out['grid'])
    total=0
    for name in ['CCA','Signed']:
        R,beta,_=fit(train,desc,'repeat',0,True,name=='Signed')
        axis_err=axis_diff(R,[samples[f'{name}_{k}_axis'] for k in range(2)])
        lag_err=max(peak(beta[k]-samples[f'{name}_{k}_lag']) for k in range(2))
        assert max(axis_err,lag_err)<1.e-10
        for innov,kind in enumerate(['Level','Innovation']):
            for i,(st,m) in enumerate(zip(held,anchors)):
                key=f'{name}_{kind}_statement{i+1}'
                assert np.array_equal(samples[key+'_anchor'],m)
                enc=encode(st,R,beta,table,bool(innov))
                logits=scores(enc,m)
                saved=samples[key+'_scores'].reshape(logits.shape)
                delta=peak(logits-saved)
                assert delta<1.e-10,(key,delta)
                total+=logits.size
                stats=ranking(logits)
                assert peak(stats-ranking(saved))<1.e-12
                actors=aggregate(stats,m)
                actor_error=peak(actors[...,[0,2]]-samples[key+'_byactor'])
                summ=summary(actors)
                rep=record['study'][key]
                assert rep['n_per_direction']==len(m)
                summary_error=compare(summ,{k:rep[k] for k in summ})
                assert max(summary_error,actor_error)<1.e-9
                assert peak(actors[:,:,:,-1,0]-.2)<1.e-12
                if key.startswith("CCA_Level"):
                    assert abs(summ['top1'][0]-out['grid']['111'][i]['top1'])<1.e-12
                out['revised'][key]=dict(axis_absmax=axis_err,lag_absmax=lag_err,
                     score_absmax=delta,actor_absmax=actor_error,summary_absmax=summary_error,
                     same_minus_other_top1=[r['mean'] for r in summ['pairing']],
                     same_minus_other_p=[r['p_flip'] for r in summ['pairing']],
                     same_minus_other_positive_people=np.sum(
                         actors[:,:,0,:,0].mean(1)>actors[:,:,1,:,0].mean(1)+1.e-12,0).tolist(),
                     same_minus_other_equal_people=np.sum(
                         abs(actors[:,:,0,:,0].mean(1)-actors[:,:,1,:,0].mean(1))<1.e-12,0).tolist())
    out['revised_scores_checked']=int(total)
    out['revised_rank_rows']=int(total//5)
    out['revised_rank_rows_changed']=0
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for field in ['archive','folder','bank','output']:
        p.add_argument(field,type=Path)
    args=p.parse_args()
    report=audit(args.archive,args.folder,args.bank)
    with args.output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

