"""Offline diagnostic. Select a per-lexical-key strength from finite authored curves."""
from develop import *
import scipy.special


def rules(f):
    length=np.ones(len(f.y),dtype='i')
    kind=np.zeros(len(f.y),dtype='i')
    for (tag,w),i in f.index.items():
        length[i]=len(w)+(tag=='p')
        kind[i]=1 if tag=='p' else 2
    prob=softmax(f.y.astype('d'),axis=1)
    entropy=scipy.special.entr(prob).sum(1)
    base=np.ones((len(length),5))*CURVES[2]
    k=np.arange(1,6)[None,:]
    short=k<length[:,None]
    conf=np.exp(np.clip(2.5-entropy,-1.5,1.5))[:,None]
    result={'unit':base}
    for a in [1,4,16,64]:
        for b in [.25,.5,1.,2.]:
            result[f'len-{a}-{b}']=base*np.where(short,a,b)
    for a in [-1.,.5,1.,2.]:
        result[f'entropy-{a}']=base*conf**a
        result[f'length-entropy-{a}']=base*conf**a*np.where(short,16.,.5)
    result['fallback']=np.where(kind[:,None]>0,base*np.where(short,32.,.5),base/4)
    return result


def values(q,keys,ev,weights,i):
    # Common histories share counts. Field weights for prefix use unit mass.
    p=q.copy()
    for k in range(5):
        z=ev[:,:,k,0,:].astype('d')
        if i:z+=ev[:,:,k,i,:].astype('d')/float(FACTOR[k])
        a=weights[keys,k]
        p=(a*p+z[:,:,1])/(a+z[:,:,0])
    return p


def run(folder):
    with tempfile.TemporaryDirectory() as tmp:
        f,table,_,identity=parent('0.1B',Native(tmp))
    profiles=rules(f)
    result=[]
    for j,entry in enumerate(BOOKS):
        data=(folder/entry['file']).read_bytes()
        check(sha(data)==entry['sha256'],'book')
        rows=[data[k:k+WIDTH] for k in intervals(entry)['positions']]
        ps=[Prefix(r[:64]) for r in rows]
        x=[r[64:] for r in rows]
        obs=np.stack([evidence((ps[i],ps[i-1]),a) for i,a in enumerate(x)])
        keys=np.stack([f.encode(a[:-1]) for a in x])
        y=np.array([list(a[1:]) for a in x],dtype='u1')
        prior=table[keys,y]
        per_doc={}
        for name,w in profiles.items():
            loss=-np.log(values(prior,keys,obs,w,1))
            per_doc[name]=[float(loss[:,256:].mean()),float(loss.mean())]
        result.append(per_doc)
        print(j+1,flush=True,file=sys.stderr)
    arms={k:np.mean([x[k] for x in result],axis=0).tolist() for k in result[0]}
    return dict(identity=identity,arms=arms,selected=min(arms,key=lambda k:arms[k][1]),books=result)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
