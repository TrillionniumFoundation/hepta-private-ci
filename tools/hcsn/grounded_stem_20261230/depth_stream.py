"""Three direct-write designs. Full 24-layer F32, new input at each time."""
from pathlib import Path
import json,sys
import numpy as np
import depth_walk as d
def run(root,records):
    result={}
    rng=np.random.default_rng(170401)
    perm=[1+rng.permutation(d.N) for _ in range(24)]
    ids=np.vstack([rng.permutation(d.N)+1 for i in range(4)]).reshape(36,113)
    # A quarter of traces repeat typed states. The other streams change across events.
    ix=np.array([x['id'] for x in records])
    ids[:9]=np.resize(ix,ids[:9].shape)
    ids[9:]=np.roll(ids[9:],17,1)
    for label,(bias,amp,gain) in dict(base=(36,.55,None),shift=(39,.55,None),
                                      balance=(39,.50756,.7446)).items():
        orig,w,p,codes,unit=d.make(root,bias,amp,gain)
        del orig
        group={}
        for key,links in [('fact',d.facts(records)),('permuted',perm)]:
            d.install(w,codes,unit,links)
            digest=d.m.act.digest(w,p)
            x=codes[ids-1].astype('<f4')
            blocks=np.concatenate([d.dense_history(w,p.config,chunk)[:,:,:800].copy()
                            for chunk in np.split(x,9)]).reshape(36,113,25,32)
            d.need(np.array_equal(x,blocks[:,:,0]),'identity')
            y=d.decode(blocks[:,:,1:].reshape(-1,24,32),codes).reshape(36,113,24)
            target=ids
            per=[]
            for i,a in enumerate(links):
                target=np.r_[0,a][target]
                truth=np.vstack((np.zeros((1,32)),codes))[target]
                err=np.linalg.norm(blocks[:,:,i+1]-truth,axis=2)
                pred=y[:,:,i]
                per.append(dict(wrong=int(np.sum(pred!=target)),refused=int((pred<0).sum()),
                     max=float(err.max()),cold=float(err[:,0].max()),last=float(err[:,-1].max()),
                     active=int((target!=0).sum())))
            group[key]=dict(pin=digest,layers=per,distinct=int(len(np.unique(ids))),
                addresses=int(ids.size),sequences=36,frames=113,
                wrong=sum(z['wrong'] for z in per),max=max(z['max'] for z in per))
            if key=='permuted' and label=='balance':
                d.need(group[key]['wrong']==0 and group[key]['max']<.01,'stream perm')
        result[label]=group
        del w
    return result

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True))
