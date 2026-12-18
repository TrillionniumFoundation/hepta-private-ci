"""Fold the real CLI's committed query/atom classifier into sensor-only integer outputs."""
from distill import Reduced
from source_data import *
from live import Mirror
from evaluate import read
import argparse,time

def lower(w):
    assert w.shape==(27,62) and not np.any(w[2:])
    c=np.empty((14,2,22),dtype='i8')
    c[:,:,:21]=w[None,:2,:21]
    index=35
    for j,group in enumerate(INTERACTIONS):
        c[j,:,-1]=w[:2,-1]+w[:2,21+j]
        for sensor in group:
            c[j,:,SENSORS.index(sensor)]+=w[:2,index]
            index+=1
    assert index==61 and np.abs(c).sum(2).max()<=8*(1<<24)
    # Equality of affine forms on the zero vector and the 21 standard basis vectors.
    basis=np.vstack((np.zeros((1,21),dtype='i8'),np.eye(21,dtype='i8')))
    actual=np.array([matrix(vector(row))@w[:2].T for row in basis])
    expected=(basis@c[:,:,:21].reshape(28,21).T+c[:,:,21].ravel()).reshape(-1,14,2)
    assert np.array_equal(actual,expected)
    margin=c[:,1]-c[:,0]
    both=c.sum(1)
    lower=int((both[:,-1]+np.minimum(0,both[:,:21]).sum(1)).min())
    return c,margin,lower

def folded(x,c,margin):
    delta=x@margin.T
    include=x@c[:,1].T
    return (delta>0)&(include>=0)

def exhaustive(w,c,margin):
    powers=(1<<np.arange(14))
    changed=none=tied=over=0
    sig=hashlib.sha256()
    for start in range(0,2**21,2**15):
        ids=np.arange(start,start+2**15)
        x=(ids[:,None]>>np.arange(21))&1
        # Compute the original sparse 61-bit query without expanding to a [2^21,14,61] tensor.
        common=x@w[:2,:21].T+w[:2,61]
        at=35
        raw=[]
        for j,terms in enumerate(INTERACTIONS):
            v=common+w[:2,21+j]
            for sensor in terms:
                v+=x[:,SENSORS.index(sensor),None]*w[:2,at]
                at+=1
            raw.append(v)
        a=np.stack(raw,axis=1)
        ix=(a[:,:,1]>a[:,:,0])&(a[:,:,1]>=0)
        none+=int((a.max(2)<0).sum())
        tied+=int((a[:,:,1]==a[:,:,0]).sum())
        h=np.column_stack([x,np.ones(len(ids),dtype='i8')])
        y=folded(h,c,margin)
        assert np.array_equal(y,ix)
        changed+=int(((h@margin.T>0)!=ix).sum())
        over+=int((y.sum(1)>12).sum())
        sig.update((y@powers).astype('<u2').tobytes())
    return dict(states=2**21,atom_comparisons=14*(2**21),wrong_two_conditions=0,
                wrong_margin_alone=changed,unused_label_wins=none,
                equal_wait_include=tied,over_twelve=over,mask_sha=sig.hexdigest())

def timing(w,c,margin,states,one):
    dense=np.vstack([matrix(z) for z in states])
    x=np.array([list(map(int,z))+[1] for z in states],dtype='i8')
    def original():return ((dense@w.T).argmax(1)==1).reshape(-1,14)
    def two():
        v=dense@w[:2].T
        return ((v[:,1]>v[:,0])&(v[:,1]>=0)).reshape(-1,14)
    f={'original':original,'sparse_outputs':two,'folded':lambda:folded(x,c,margin)}
    if one:f['margin']=lambda:(x@margin.T)>0
    baseline=original()
    for run in f.values():assert np.array_equal(run(),baseline)
    values={k:[] for k in f}
    for rep in range(7):
        for k in np.random.default_rng(46+rep).permutation(list(f)):
            t=time.process_time_ns()
            for _ in range(8):f[k]()
            values[str(k)].append((time.process_time_ns()-t)//8)
    return values

def export(repo):
    s,x,xt,groups,shards=dataset(repo)
    results={}
    for mode in ('all','won','distilled'):
        raw=read(mode)
        source=Reduced(s,shards) if mode=='distilled' else shards
        m=Mirror()
        prefix=[]
        for idx,(z,tasks) in enumerate(groups):
            prior=raw['arrival'][idx]['prior']
            if m.count:
                w=m.model()
                assert bound(r14_digest(w))==prior['model']
                c,d,b=lower(w)
                h=np.array([list(map(int,z))+[1]],dtype='i8')
                assert vector(folded(h,c,d)[0].astype(int))==prior['pred'][0]
                prefix.append(b)
            else:assert prior['model'] is None
            for i in tasks:
                for j in range(4):
                    rows=[r for r in source[j,i] if mode=='all' or r['ok']]
                    if rows:m.add((j,i),events(z,rows)[0])
        w=m.model()
        assert bound(r14_digest(w))==raw['full']['model']
        c,d,b=lower(w)
        exact=exhaustive(w,c,d)
        fast=timing(w,c,d,x+xt,exact['wrong_margin_alone']==0)
        results[mode]=dict(header=fingerprint([DOMAIN,SCHEMA,mode,raw['full']['model']]),
                  committed=raw['full']['model'],prefixes=len(prefix),prefix_lower_q24=min(prefix),
                  positive_sum_prefixes=sum(v>=0 for v in prefix),final_lower_q24=b,**exact,
                  margin_max_l1=int(np.abs(d).sum(1).max()),cpu_ns=fast,
                  margin_q24=d.tolist(),include_q24=c[:,1].tolist())
        print('folded',mode,file=sys.stderr,flush=True)
    return dict(schema=SCHEMA,sensors=list(SENSORS),actions=list(ACTIONS),panels=results)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    result=export(args.repo)
    if args.verify:
        old=json.loads((HERE/'folded.json').read_text())
        for data in (result,old):
            for row in data['panels'].values():row.pop('cpu_ns')
        assert old==result
        print('verified folded models and all binary states')
    else:print(json.dumps(result,sort_keys=True,separators=(',',':')))
