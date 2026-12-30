"""Build isolated mature-label prefixes, run prequential shared-head edits, freeze before scoring."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
LOCAL=Path(__file__).resolve().parent
sys.path.insert(0,str(LOCAL.parent/'neuron_work'))
os.environ['OUTPUT']=os.environ.get('OUTPUT',str(LOCAL/'results'))
import experiment as e
from joint import lp
import numpy as np
from io import BytesIO
from types import SimpleNamespace as Box
import json,hashlib,csv,itertools
OUT=e.OUT;G=e.G;DAY=e.DAY;INP=e.ROOT/'R13/control/sample.npz';NET=e.ROOT/'R14/interaction/weights.npz'
BASEMODELS=['parent','T_static','full_joint','fixed_gate','one_per_day','prefer_parent_sign','recent_four']
ALL=BASEMODELS+['prefix_choice','positive_only','wait']
TEST='NDYWXZ'
DATA_FIELDS=('code','cost','post','age','z','ix','time')
MARGIN=1./128
def pinned():
    for fn,j in [(INP,'R13/control/sample.npz'),(NET,'R14/interaction/weights.npz')]:
        assert e.sha(fn)==e.FILES[j]
def source():
    with np.load(NET)as db:return {n[5:]:db[n]for n in db if n.startswith('edit_')}
def obs(k,arr):
    x=Box(key=k,**{n:arr[n]for n in DATA_FIELDS})
    x.nt=len(x.ix);x.mark=x.time[x.ix];x.j=x.ix%4;x.day=x.mark//DAY;x.h=x.time[::4]//DAY;x.hr=len(x.h)
    assert np.array_equal(x.h.repeat(4),x.time//DAY)
    return x
def slice_panel(x,use):
    keep=use.repeat(4);sel=keep[x.ix]
    return {**{n:getattr(x,n)[sel]for n in DATA_FIELDS[:-2]},'time':x.time[keep],
            'ix':np.cumsum(keep)[x.ix[sel]]-1}
def encode(d):
    b=BytesIO();np.savez(b,**d);return b.getvalue()
def unpack(b):
    with np.load(BytesIO(b))as f:return {k:f[k]for k in f}
def sha(b):return hashlib.sha256(b).hexdigest()
def inputs_for(day,marked,receipts):
    # This is the only function given access to the history stream before evaluation.
    train={};query={};keys=[]
    for k,x in marked.items():
        hist=np.ones(x.hr,bool)if k=='T' else x.h<=day-2
        now=x.h==day
        if hist.any():
            train.update({k+'_'+n:v for n,v in slice_panel(x,hist).items()})
            train[k+'_pay']=receipts[k][hist.repeat(4)];keys.append(k)
            if k!='T':
                assert np.all(x.time[hist.repeat(4)]+311000<(day-1)*DAY)
        if now.any():
            assert k!='T'
            query.update({k+'_'+n:v for n,v in slice_panel(x,now).items()})
    last=max(train[k+'_time'].max()for k in keys)
    first=min(v.min()for n,v in query.items()if n.endswith('_time'))
    assert last+311000<first-695000
    return encode(train),encode(query)
def decode_arrays(raw,allowed):
    a=unpack(raw);out={}
    for k in 'T'+TEST:
        if k+'_ix'not in a:continue
        arr={n[2:]:v for n,v in a.items()if n.startswith(k+'_')}
        assert set(arr)==set(allowed)
        out[k]=arr
    return out
def roster(t):
    prepared={}
    for k,arr in t.items():
        x=obs(k,arr);e.decode(x,BASE)
        g,c=arr['pay'][x.ix].transpose(2,0,1)
        price=(g[:,:,None]*[1.,-1.]-c[:,:,None]-.5).min(1)
        price[~np.isfinite(price)]=-1.e30
        x.best=price.max(1);x.side=1-2*price.argmax(1)
        prepared[k]=x
    return prepared
def stack(t,recent=False):
    mature=sorted(set(int(d)for k,x in t.items()if k!='T' for d in x.day))
    keep={k:(np.isin(x.day,mature[-4:])if recent and k!='T' else np.ones(x.nt,bool))for k,x in t.items()}
    arrays={n:np.concatenate([getattr(x,n)[keep[k]]for k,x in t.items()])for n in ('e','o','best','side','j','cost','day','mark')}
    out=Box(**arrays);out.nt=len(out.day)
    out.key='train';out.ix=np.arange(out.nt)
    out.panel=np.concatenate([np.full(keep[k].sum(),k)for k in t])
    out.bucket=(out.day*8)+np.searchsorted(sorted(t),out.panel)
    return out
def gate(x,bucket):
    # Each eligible date imposes a union of two half-rays per edit ray.
    # The smallest feasible positive displacement begins at one of the positive entries.
    W=np.r_[BASE['gate_1'][:,0],BASE['gate_0']]
    E=np.c_[x.e,np.ones(x.nt)]
    q=E@W
    groups=[np.flatnonzero((bucket==b)&(x.best>0))for b in np.unique(bucket)]
    assert all(len(g)>0 for g in groups)
    solutions=[]
    for sign in (-1,1):
        low=[];high=[]
        for g in groups:
            slope=sign*E[g];res=.9+1.e-8-q[g,None]
            lo=np.min(np.divide(res,slope,out=np.full_like(slope,np.inf),where=slope>0),axis=0)
            hi=np.max(np.divide(res,slope,out=np.full_like(slope,-np.inf),where=slope<0),axis=0)
            hi[np.any((slope==0)&(res<=0),axis=0)]=np.inf
            low.append(lo);high.append(hi)
        L=np.stack(low);H=np.stack(high)
        grid=np.vstack((np.zeros(130),np.maximum(0.,L)))
        good=np.isfinite(grid)&np.all((grid[:,None,:]>=L[None])|(grid[:,None,:]<=H[None]),axis=1)
        valid=np.where(good,grid,np.inf)
        row,idx=np.unravel_index(int(np.argmin(valid)),valid.shape)
        solutions.append((float(valid[row,idx]),int(idx),sign))
    size,idx,sign=min(solutions);assert np.isfinite(size)
    W[idx]+=size*sign
    assert all((E[g]@W).max()>=.9 for g in groups)
    return W,idx,size*sign
def approx(x,w):
    def head(k):return x.e@w[k+'_1']+w[k+'_0']
    p=head('gate').clip(.001,.999);z=x.o@w['odd_1']
    raw=head('even')-x.cost[:,None]-.1
    b=np.zeros((x.nt,2));odd=b.copy()
    for j in range(4):
        m=x.j==j;tag=str(j)+'_'
        b[m]=(p*(raw+head(tag+'mean'))+(1-p)*head(tag+'hole').clip(-8,0))[m]
        odd[m]=(p*(z+x.o@w[tag+'diff_1']))[m]
    return b,odd,p[:,0]
def train(t,mode):
    x=stack(t,mode=='recent_four')
    w={k:v.copy()for k,v in BASE.items()}
    group=x.day if mode=='one_per_day'else x.bucket
    if mode=='fixed_gate':idx=-1;delta=0.
    else:
        vec,idx,delta=gate(x,group)
        w['gate_0']=vec[-1:];w['gate_1']=vec[:-1,None]
    B,Z,p=approx(x,w)
    active=p>=.9;desired=np.zeros_like(B,dtype=int)
    for d in np.unique(group):
        rows=np.flatnonzero((group==d)&active&(x.best>0))
        if not len(rows):continue
        if mode=='prefer_parent_sign':
            preferred=rows[(Z[rows,1]>=0)==(x.side[rows]>0)]
            if len(preferred):rows=preferred
        i=rows[np.argmax(x.best[rows].clip(0,4)*G**x.j[rows])]
        desired[i,1]=x.side[i]
    slack=-np.inf
    for j in range(4):
        ii=np.flatnonzero(active&(x.j==j))
        e0=np.c_[x.e[ii],np.ones(len(ii))]*p[ii,None];f=x.o[ii]*p[ii,None]
        for r in (0,1):
            b=B[ii,r];z=Z[ii,r];s=desired[ii,r]
            # At non-targets suppress both advantages. At targets realize the action and the gap.
            A=np.zeros((2*len(ii),190));rhs=np.zeros(2*len(ii))
            A[::2]=np.c_[e0,f];A[1::2]=np.c_[e0,-f]
            rhs[::2]=-MARGIN-b-z;rhs[1::2]=-MARGIN-b+z
            a=s!=0
            A[::2][a]=np.c_[-e0[a],-s[a,None]*f[a]]
            A[1::2][a]=np.c_[np.zeros_like(e0[a]),-s[a,None]*f[a]]
            rhs[::2][a]=b[a]+s[a]*z[a]-MARGIN
            rhs[1::2][a]=s[a]*z[a]-MARGIN
            u,_,_,_=lp(A,rhs)
            slack=max(slack,(A@u-rhs).max())
            for n,value in [('mean_1',u[:129]),('mean_0',u[129]),('diff_1',u[130:])]:
                w[str(j)+'_'+n][...,r]+=value
    b,z,p=approx(x,w)
    assert np.array_equal(np.where((p[:,None]>=.9)&(b+abs(z)>0),np.where(z>=0,1,-1),0),desired)
    return w,dict(arm=mode,rows=x.nt,targets=np.count_nonzero(desired),axis=idx,gate_change=delta,
         active=active.sum(),max_violation=slack,words=sum(np.count_nonzero(w[k]!=BASE[k])for k in w))
def worker(train_blob,query_blob,day,static):
    t=decode_arrays(train_blob,DATA_FIELDS+('pay',))
    q=decode_arrays(query_blob,DATA_FIELDS)
    assert all(np.all(a['time']//DAY==day)for a in q.values())
    assert all(np.all(a['time']//DAY<=day-2)for k,a in t.items()if k!='T')
    assert max(a['time'].max()for a in t.values())+1006000<min(a['time'].min()for a in q.values())
    hist=roster(t);models={'parent':BASE,'T_static':static};meta=[]
    for model in BASEMODELS[2:]:
        w,v=train(hist,model);models[model]=w;meta.append(dict(day=day,**v))
    bank={};actions={}
    for model,w in models.items():
        for key,v in w.items():
            if np.any(v!=BASE[key]):bank[str(day)+'_'+model+'__'+key]=v
        for k,data in q.items():
            x=obs(k,data);assert not hasattr(x,'pay')
            e.decode(x,w);tab=e.action(x,x.baseline)
            actions[k,model]=e.tape(x,tab)
    return actions,bank,meta
def history_outcomes(t,past):
    # A row is exposed only if BOTH the original forecast and a now-matured settlement exist.
    rows=decode_arrays(t,DATA_FIELDS+('pay',))
    outcome={}
    for k,arr in rows.items():
        if k=='T':continue
        for day in sorted(set(arr['time']//DAY)):
            idx=arr['time']//DAY==day
            y=arr['pay'][idx]
            for name in BASEMODELS:
                a=past[int(day),k,name]
                assert len(a)==len(y)
                ok=np.isfinite(y[a!=0]).all()
                v=[]
                for lag in range(3):
                    g,c=y[:,lag].T
                    r=np.where(a!=0,g*a-c-.5,0.)
                    u=0.
                    for j in [3,2,1,0]:u=np.clip(np.nan_to_num(r[j::4],nan=-4.)+G*u,-4,4)
                    v.extend([np.nansum(r)*4/len(r),u.mean()])
                outcome[day,k,name]=(ok,v)
    return outcome
def selector(blob,past):
    history=history_outcomes(blob,past);days=sorted(set(k[0]for k in history));rows=[]
    if len(days)<3:return 'T_static','wait',len(days),None,[]
    keep=np.stack([~np.isin(days,pair)for pair in itertools.combinations(days,2)])
    eligible=[]
    for name in BASEMODELS:
        ok=all(y[0]for k,y in history.items()if k[2]==name)
        if not ok:
            rows.append(dict(arm=name,qualified=0,lower=''));continue
        pts=np.stack([np.mean([v[1]for k,v in history.items()if k[2]==name and k[0]==d],axis=0)for d in days])
        value=(keep@pts/keep.sum(1)[:,None]).min()
        eligible.append((value,-BASEMODELS.index(name),name))
        rows.append(dict(arm=name,qualified=1,lower=value))
    if not eligible:return 'T_static','wait',len(days),None,rows
    best,_,name=max(eligible)
    return name,(name if best>0 else 'wait'),len(days),best,rows
def freeze():
    global BASE
    pinned();BASE=source()
    features={k:e.read(k)for k in 'T'+TEST}
    raw={k:e.pay(v)for k,v in features.items()}
    ds=sorted(set(int(d)for k,v in features.items()if k!='T' for d in v.day))
    assert len(ds)==16
    static,_=train(roster({'T':dict(**slice_panel(features['T'],np.ones(features['T'].hr,bool)),pay=raw['T'])}),'full_joint')
    cache={};patches={};proof=[];train_stats=[];rank=[];selection=[]
    for day in ds:
        tr,qr=inputs_for(day,features,raw)
        # Rebuild after removing every excluded payoff. Neither the query nor the training packet can change.
        poisoned={}
        for k,x in features.items():
            z=raw[k].copy()
            if k!='T':z[x.time//DAY>day-2]=np.nan
            poisoned[k]=z
        assert inputs_for(day,features,poisoned)==(tr,qr)
        prefix,strict,n,lower,ranked=selector(tr,cache)
        act,bank,meta=worker(tr,qr,day,static)
        q=decode_arrays(qr,DATA_FIELDS)
        for (k,name),a in act.items():cache[day,k,name]=a.copy()
        for k,arr in q.items():
            cache[day,k,'wait']=np.zeros(len(arr['time']),np.int8)
            cache[day,k,'prefix_choice']=cache[day,k,prefix].copy()
            cache[day,k,'positive_only']=cache[day,k,strict].copy()
        patches.update(bank);train_stats.extend(meta)
        selection.append(dict(day=day,past_dates=n,chosen=prefix,strict=strict,lower=lower))
        rank.extend(dict(day=day,**r)for r in ranked)
        cutoff=max(v.max()for n,v in unpack(tr).items()if n.endswith('_time'))
        first=min(v['time'].min()for v in q.values())
        proof.append(dict(day=day,rows=sum(len(a['ix'])for a in q.values()),panels=''.join(q),max_history_ms=cutoff,
            first_query_ms=first,slack_ms=first-cutoff-1006000,training_sha=sha(tr),query_sha=sha(qr),
            poison_equal=True,changed_parameters_sha=sha(encode(bank))))
        print(day,n,meta[0]['rows'],meta[0]['words'],prefix,strict,flush=True)
    for name,rows in [('folds',proof),('fits',train_stats),('selection',selection),('ranks',rank)]:e.save(name,rows)
    np.savez_compressed(OUT/'words.npz',**patches)
    np.savez_compressed(OUT/'decisions.npz',**{'_'.join(map(str,key)):a for key,a in cache.items()})
    e.report('manifest',dict(source=e.sha(INP),weights=e.sha(NET),prefixes=len(ds),program=e.sha(__file__),
             solver=e.sha(LOCAL.parent/'neuron_work/joint.py'),decoder=e.sha(LOCAL.parent/'neuron_work/experiment.py'),
             protocol=e.sha(LOCAL/'protocol.json'),words=e.sha(OUT/'words.npz'),actions=e.sha(OUT/'decisions.npz')))
def assess():
    locked=json.loads((OUT/'manifest.json').read_text());assert locked['actions']==e.sha(OUT/'decisions.npz')
    a=np.load(OUT/'decisions.npz');result=[];stress=[];days=[]
    for k in TEST:
        x=e.read(k);y=e.pay(x)
        policies={n:np.concatenate([a[str(d)+'_'+k+'_'+n] for d in sorted(set(x.day))])for n in ALL}
        rows,cells=e.stresses(x,y,policies)
        result.extend(rows);stress.extend(cells)
        for d in sorted(set(x.day)):
            sel=np.repeat(x.h==d,4)
            for n,z in policies.items():
                g,c=y[sel,1].T;v=z[sel];r=np.where(v!=0,g*v-c-.1,0.)
                lo=hi=0.
                for j in (3,2,1,0):
                    lo=np.nan_to_num((r[j::4]+G*lo).clip(-4,4),nan=-4.)
                    hi=np.nan_to_num((r[j::4]+G*hi).clip(-4,4),nan=4.)
                days.append(dict(panel=k,day=d,arm=n,n=sel.sum()//4,trades=int(abs(v).sum()),
                  holes=int((~np.isfinite(y[sel][v!=0]).all((1,2))).sum()),cash=np.nansum(r),lo=lo.mean(),hi=hi.mean()))
    e.save('execution',result);e.save('stress',stress);e.save('daily',days)
if __name__=='__main__':freeze();assess()
