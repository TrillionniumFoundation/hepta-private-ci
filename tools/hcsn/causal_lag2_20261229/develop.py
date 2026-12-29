"""Development sweep only. Read the 128 already evaluated windows per document."""
import sys,tempfile,json,argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'causal_lag_20261229'))
from field import *
CURVES=((16,8,4,2,1),(64,32,16,8,4),(256,64,8,4,2),(512,64,4,2,1),
        (1024,256,64,8,1),(2048,512,8,4,2),(16384,16384,8,4,2),(16384,16384,16384,4,2))
EDITABLE=((1.,1.,1.,1.,1.),(.0625,.125,.25,.5,1.))


def probability(q,obs,b,prefix,which):
    p=q.copy()
    for j,alpha in enumerate(b):
        local=obs[:,:,j,0,:]
        if which:
            local=local+obs[:,:,j,which,:]*(prefix[j]/float(FACTOR[j]))
        p=(alpha*p+local[:,:,1])/(alpha+local[:,:,0])
    return p


def dev(folder):
    with tempfile.TemporaryDirectory() as tmp:
        f,table,_,identity=parent('0.1B',Native(tmp))
    result=[]
    for entry in BOOKS:
        data=(folder/entry['file']).read_bytes()
        check(sha(data)==entry['sha256'],'book')
        rows=[data[k:k+WIDTH] for k in intervals(entry)['positions']]
        ps=[Prefix(r[:64]) for r in rows]
        x=[r[64:] for r in rows]
        obs=np.stack([evidence((ps[i],ps[i-1]),a) for i,a in enumerate(x)]).astype('d')
        keys=np.stack([f.encode(a[:-1]) for a in x])
        y=np.array([list(a[1:]) for a in x],dtype='u1')
        prior=table[keys,y]
        l={}
        def add(name,p):
            loss=-np.log(p)
            tail=loss[:,256:]
            l[name]=[float(tail.mean()),float(loss.mean()),float(loss[:,:64].mean())]
        add('parent',prior)
        for j,b in enumerate(CURVES):
            baseline=probability(prior,obs,b,None,0)
            add(str(j)+'-none',baseline)
            for m,field in enumerate(EDITABLE):
                correct=probability(prior,obs,b,field,1)
                wrong=probability(prior,obs,b,field,2)
                add(f'{j}-{m}-correct',correct)
                add(f'{j}-{m}-wrong',wrong)
        result.append(l)
        print(len(result),flush=True,file=sys.stderr)
    out={k:np.mean([x[k] for x in result],axis=0).tolist() for k in result[0]}
    return dict(identity=identity,arms=out,books=result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    print(json.dumps(dev(p.parse_args().folder),indent=2))
