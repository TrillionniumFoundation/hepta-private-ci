from pathlib import Path
import io,json,zipfile,hashlib,math,os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
def require(cond,key):
    if not cond:raise ValueError(key)
def git(x):return hashlib.sha1(b'blob %d\0'%len(x)+x).hexdigest()
def readnp(path,h):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=512000,'size')
    data=path.read_bytes()
    require(git(data)==h,'bound')
    table={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files=z.infolist()
        require(len(files)<=32 and sum(m.file_size for m in files)<1000000,'container')
        for m in files:
            n=m.filename
            require(n.endswith('.npy') and n[:-4] not in table and '/' not in n and m.compress_type in (0,8),'members')
            raw=z.read(m)
            with io.BytesIO(raw) as f:
                require(np.lib.format.read_magic(f)==(1,0),'npy')
                shape,fortran,dtype=np.lib.format.read_array_header_1_0(f,max_header_size=800)
                offset=f.tell()
            require(len(shape)<=4 and all(0<=p<=100000 for p in shape) and dtype.kind in 'buiUfS' and not dtype.hasobject,'numeric')
            count=math.prod(shape)
            require(dtype.itemsize*count+offset==len(raw),'layout')
            a=np.frombuffer(raw,dtype=dtype,offset=offset).reshape(shape,order='F' if fortran else 'C')
            if dtype.kind in 'f':require(np.isfinite(a).all(),'finite')
            table[n[:-4]]=a
    return table

from fractions import Fraction as F
from statistics import mean
def purchases(a):
    ids=a['subjects']
    subjects=np.unique(ids)
    def summary(actions):
        arr=[]
        for subject in subjects:
            rows=ids==subject
            f=np.sum((1-actions[rows])*a['free_correct'][rows])
            p=np.sum(actions[rows]*a['paid_correct'][rows])
            n=int(rows.sum())
            arr.append((F(int(f+p),n),F(int(actions[rows].sum()),n)))
        return arr
    policies={k:np.asarray(a[k],int) for k in ('KEEP','inverse','same_BP','wide_BP','ridge')}
    policies['free']=np.zeros_like(ids)
    policies['paid']=np.ones_like(ids)
    def utility(values,price):return [acc-price*r for acc,r in values]
    keep=summary(policies['KEEP'])
    table={}
    for name,action in policies.items():
        pairs=summary(action)
        def gain(price):return [x-y for x,y in zip(utility(pairs,price),utility(keep,price))]
        dd=gain(F(1,10))
        da=mean(gain(0))
        rate=mean(b-d for (a0,b),(c,d) in zip(pairs,keep))
        table[name]=dict(bought=int(action.sum()),accuracy=float(mean(y for y,r in pairs)),mean_buy=float(mean(r for y,r in pairs)),
                         delta_acc=float(da),delta_buy=float(rate),new_utility=float(mean(utility(pairs,F(1,10)))),
                         new_gain=float(mean(dd)),worst_old_gain=float(min(gain(F(45,100)))),
                         gained_subjects=sum(x>0 for x in dd),lost_subjects=sum(x<0 for x in dd),
                         price_tie=None if rate==0 else float(da/rate),
                         mismatches_vs_inverse=int(np.sum(action!=policies['inverse'])))
    return dict(n=len(ids),groups=len(subjects),table=table)
def intent(a):
    pred=a['scores'].argmax(axis=1)
    pred[a['silent']]=0
    require(np.array_equal(pred,a['pred']),'predictions')
    n=int((pred==a['truth']).sum())
    silence=a['silent']
    return dict(total=len(pred),correct=n,silent=int(silence.sum()),correct_silent=int((pred[silence]==a['truth'][silence]).sum()))
def panel(a):
    q=a['truth']
    scores={k:float(np.mean((np.clip(v[:,7:].astype(float),0,1)-q)**2)) for k,v in a.items() if k!='truth'}
    return dict(n=q.size,failures=int((q==0).sum()),pooled_brier=scores)
def control(cache):
    blobs={"1897":"0aff378a142b98f93b69cc1d157618f9c38a7427","1898":"c2a1932aab768170f69a40f5b754ebb96fbf50d9","2127":"b9fcec213f8f47877033371a7f9a5a594944b054","2128":"16e62f721240abd6927d6dc4bdddba5db866bbcd","2509":"133e9cbb729754ce9d084af82e49387f4e97f626","2511":"c4f39597727f6836e231896f20bf69b0792cd02c","2764":"692a14115d3fcc6d7452b069b6a06c895f5bbb67","2917":"5d771aa907fea06afc95922ed90f43d3e85619de","2918":"0f1dccae3005936bf494790df12653563885cc6e"}
    arrays={int(i):readnp(cache/b,b) for i,b in blobs.items()}
    require(np.array_equal(arrays[2509]['ids'],arrays[2511]['ids']) and np.array_equal(arrays[2509]['labels'],arrays[2511]['labels']),'same cohort')
    clips={}
    for i in (2509,2511):
        a=arrays[i]
        x=a['scores'].astype(float)
        v=x.max(axis=1)
        ll=np.log(np.exp(x-v[:,None]).sum(axis=1))+v-x[np.arange(len(v)),a['labels']]
        clips[i]=dict(n=len(v),correct=int(np.sum(x.argmax(axis=1)==a['labels'])),nll=float(ll.mean()))
    clk={}
    for k in arrays[2127]:
        if not k.endswith('__target'):continue
        cond=k.split('__')[0]
        y=arrays[2127][k].astype(float)
        require(np.array_equal(y,arrays[2128][k]),'current targets')
        clk[cond]=[float(np.mean((arrays[j][cond+'__prediction'].astype(float)-y)**2)) for j in (2127,2128)]
    return dict(parsed_files=len(arrays),parsed_arrays=sum(len(t) for t in arrays.values()),total_elements=sum(x.size for d in arrays.values() for x in d.values()),
                stored_bytes=sum((cache/b).stat().st_size for b in blobs.values()),UCI=purchases(arrays[1897]),WISDM=purchases(arrays[1898]),intent=intent(arrays[2917]),panel=panel(arrays[2918]),crema=clips,clock=clk,trace_shapes={k:a.shape for k,a in arrays[2764].items()})
if __name__=='__main__':
    import sys
    data=control(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as f:json.dump(data,f,sort_keys=True,indent=2)
    print(json.dumps({k:v if k not in ('UCI','WISDM') else v['table']['inverse'] for k,v in data.items()}))
