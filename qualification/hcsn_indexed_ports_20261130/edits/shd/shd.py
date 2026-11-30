"""Matched readouts on a recurrent wall/price process, hard LIF and raw cochlear events."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import h5py
import numpy as np
from scipy.linalg import solve
from scipy.special import expit
from sklearn.covariance import oas
from sklearn.metrics import accuracy_score,balanced_accuracy_score

ARMS=('prices','moments','static','hard_lif','residual_lif','raw')
HEADS=('ridge','oas')


def filehash(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for buf in iter(lambda:f.read(1<<20),b''):
            h.update(buf)
    return h.hexdigest()


def prepare(root):
    start=perf_counter();panels={};meta={}
    for part,expected in [('train','d47c9825dee33347913e8ce0f2be08b0'),('test','3062a80ec0c5719404d5b02e166543b1')]:
        gz=root/f'shd_{part}.h5.gz'
        assert hashlib.md5(gz.read_bytes()).hexdigest()==expected
        with h5py.File(root/f'shd_{part}.h5','r') as f:
            labels=f['labels'][:];speakers=f['extra/speaker'][:]
            ids=np.arange(len(labels)) if part=='test' else np.sort(np.concatenate([
                np.flatnonzero((speakers==s)&(labels==c))[::4] for s in np.unique(speakers) for c in np.unique(labels)]))
            populations=[];overflow=0;total=0;maxt=0.;previous_bin_changes=0
            for i in ids:
                time=f['spikes/times'][i];units=f['spikes/units'][i].astype(int)
                assert time.min()>=0 and units.min()>=0 and units.max()<700
                t=np.minimum((time.astype(np.float64)*40).astype(int),47)
                previous_bin_changes+=int(np.sum(t!=np.minimum((time/.025).astype(int),47)))
                counts=np.bincount(20*t+units//35,minlength=960).reshape(48,20)
                assert counts.max()<65536
                populations.append(counts.astype(np.uint16))
                overflow+=int(np.sum(time>=1.2));total+=len(time);maxt=max(maxt,float(time.max()))
            for key,array in [('counts',populations),('label',labels[ids]),('speaker',speakers[ids]),('ids',ids)]:
                panels[part+'_'+key]=np.asarray(array)
            meta[part]={'n':len(ids),'spikes':total,'spikes_at_or_above_1_2_sec':overflow,'previous_fp16_bin_changes':previous_bin_changes,'max_event_time':maxt,
                        'archive_sha256':filehash(gz),'authors_md5':expected,
                        'speakers':{str(s):int(np.sum(speakers[ids]==s)) for s in np.unique(speakers[ids])}}
    np.savez_compressed(root/'panels.npz',**panels)
    meta.update(seconds=perf_counter()-start,panels_sha256=filehash(root/'panels.npz'))
    (root/'preparation.json').write_text(json.dumps(meta,indent=2)+'\n')


def shuffled(data,ids,part):
    out=np.empty_like(data)
    for i,idx in enumerate(ids):
        seed=np.random.SeedSequence([81306,0 if part=='train' else 1,int(idx)])
        out[i]=data[i,np.random.default_rng(seed).permutation(48)]
    return out


def reduce_time(a):
    return a.reshape(len(a),6,8,20,3).mean(2).reshape(len(a),360)


def encoders(counts,mu,sd,bank):
    tim={};start=perf_counter()
    x=np.log1p(counts.astype(float));drive=2*np.tanh((x-mu)/sd)
    tim['shared_wall_drive']=perf_counter()-start
    start=perf_counter();c=counts.astype(float)
    feats={'raw':reduce_time(np.stack([x,np.sqrt(c),c>0],-1))}
    tim['raw']=perf_counter()-start
    start=perf_counter();theta=np.array([.75,1.,1.25]);v=np.zeros((len(c),20,3))
    hard=np.empty((*c.shape,3));mem=np.empty_like(hard)
    for t,current in enumerate(expit(drive).transpose(1,0,2)):
        v=.8*v+current[...,None]
        spike=v>=theta
        v=v-spike*theta
        hard[:,t]=spike
        mem[:,t]=spike+.25*np.tanh(v/theta)
    feats['hard_lif']=reduce_time(hard);feats['residual_lif']=reduce_time(mem)
    tim['joint_lif_and_membrane']=perf_counter()-start
    lif_rates=hard.mean((0,1,2));del hard,mem
    start=perf_counter()
    table=np.asarray(bank['table']);features=np.asarray(bank['features'])
    delta=np.diff(table,axis=0);temp={k:[] for k in ('prices','moments','static')}
    err=0.;firing=0.;num=0;minimum=1.
    for lo in range(0,len(c),64):
        z=drive[lo:lo+64]
        state=np.zeros((len(z),20,6));state[...,2]=1
        sums={k:np.zeros((len(z),6,20,3)) for k in temp}
        for t in range(48):
            pos=(z[:,t]+2)*16;idx=np.minimum(pos.astype(int),63)
            ker=table[idx]+(pos-idx)[...,None,None]*delta[idx]
            state=np.einsum('nbi,nbij->nbj',state,ker)
            err=max(err,float(np.max(abs(state.sum(-1)-1))))
            minimum=min(minimum,float(state.min()))
            firing+=state[...,5].sum();num+=state[...,5].size
            sums['prices'][:,t//8]+=state@features[0]
            sums['moments'][:,t//8]+=state@features[1]
            sums['static'][:,t//8]+=ker[...,2,:]@features[0]
        for k in sums:
            temp[k].append((sums[k]/8).reshape(len(z),360))
    for k in temp:feats[k]=np.concatenate(temp[k])
    tim['joint_financial_moments_static']=perf_counter()-start
    assert err<1e-12 and minimum>=-1e-13
    return feats,dict(seconds=tim,lif_firing_rate=lif_rates.tolist(),mean_absorbed_mass=firing/num,mass_conservation_error=err,min_entry=minimum)


def heads(x,y):
    t=perf_counter();mu=x.mean(0);sd=np.maximum(x.std(0),1e-5);xx=(x-mu)/sd
    one=np.eye(20)[y]
    w=solve(xx.T@xx+np.eye(xx.shape[1]),xx.T@(one-one.mean(0)),assume_a='pos')
    ridge=(w,one.mean(0));tr=perf_counter()-t
    t=perf_counter();means=np.stack([xx[y==c].mean(0) for c in range(20)])
    cov,k=oas(xx-means[y],assume_centered=True)
    W=solve(cov,means.T,assume_a='pos');lda=(W,-.5*(W*means.T).sum(0));tl=perf_counter()-t
    return mu,sd,{'ridge':ridge,'oas':lda},{'ridge':tr,'oas':tl,'oas_shrinkage':float(k)}


def run(root,tablepath,fid):
    dat=np.load(root/'panels.npz');bank=json.loads(tablepath.read_text())
    x=dat['train_counts'];s=dat['train_speaker'];y=dat['train_label'];ids=dat['train_ids']
    kind='official' if fid=='official' else 'internal'
    if kind=='official':
        mask=np.ones(len(y),bool);other=dat['test_counts'];sy=dat['test_speaker'];yy=dat['test_label'];oi=dat['test_ids']
    else:
        hold=int(fid)
        mask=s!=hold;other=x[~mask];sy=s[~mask];yy=y[~mask];oi=ids[~mask]
    train=x[mask];ty=y[mask];ti=ids[mask];train_s=s[mask]
    logs=np.log1p(train.astype(float));mu=logs.mean((0,1));sd=np.maximum(logs.std((0,1)),.05)
    pred={'held_labels':yy,'held_speakers':sy,'held_source_index':oi}
    reports={};weights={}
    for order in (('time','shuffle') if kind=='official' else ('time',)):
        a=train if order=='time' else shuffled(train,ti,'train')
        b=other if order=='time' else shuffled(other,oi,'test' if kind=='official' else 'train')
        tr,ta=encoders(a,mu,sd,bank);te,tb=encoders(b,mu,sd,bank)
        rows={}
        for arm in ARMS:
            av,sp,ws,tim=heads(tr[arm],ty)
            for n,(w,intercept) in ws.items():
                t=perf_counter();output=((te[arm]-av)/sp@w+intercept).argmax(1);elapsed=perf_counter()-t
                key=order+'_'+arm+'_'+n;pred[key]=output
                if kind=='official':
                    weights[key+'_w']=w;weights[key+'_b']=intercept;weights[key+'_mu']=av;weights[key+'_sd']=sp
                per={str(p):float(np.mean(output[sy==p]==yy[sy==p])) for p in np.unique(sy)}
                def subset(v):
                    return dict(n=int(v.sum()),accuracy=float(np.mean(output[v]==yy[v])),
                                balanced_accuracy=float(balanced_accuracy_score(yy[v],output[v])))
                item=dict(per_speaker=per,head_fit=tim[n],inference_seconds=elapsed,shrinkage=tim.get('oas_shrinkage') if n=='oas' else None)
                if kind=='official':
                    exclusive=~np.isin(sy,np.unique(train_s))
                    item['unseen']=subset(exclusive);item['familiar']=subset(~exclusive);item['full_official']=subset(np.ones(len(sy),bool))
                else:
                    item['leftout']=subset(np.ones(len(sy),bool))
                rows[arm+'_'+n]=item
        reports[order]=dict(rows=rows,train_encoding=ta,held_encoding=tb)
    np.savez_compressed(root/f'pred_{fid}.npz',**pred)
    if kind=='official':np.savez_compressed(root/'official_weights.npz',**weights)
    out={'id':fid,'n_train':len(ty),'n_test':len(yy),'table_sha256':filehash(tablepath),
         'held_prediction_sha256':filehash(root/f'pred_{fid}.npz'),'result':reports}
    (root/f'res_{fid}.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','run']);p.add_argument('root',type=Path)
    p.add_argument('--table',type=Path);p.add_argument('--fold');a=p.parse_args()
    if a.action=='prepare':prepare(a.root)
    else:run(a.root,a.table,a.fold)


if __name__=='__main__':
    main()
