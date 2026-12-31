"""Run both mirror trajectories independently on HIA. Compare to frozen NumPy scores."""
from gate_eval import SEED,N,CHUNK,draw,families,need,sha,save
import numpy as np
import time,hashlib,json

def replay(d,fn,rec,file):
    b=file.read_bytes()
    need(sha(b)=='dec71aca175726e1284c4b17e848a7b7c88e7e4af82e60757bc93f87588cb805','reference')
    ref=json.loads(b)
    need((SEED,N,CHUNK)==(ref['seed'],ref['n'],ref['chunk']),'draw')
    rng=np.random.default_rng(SEED)
    data={}
    obs=hashlib.sha256()
    ticks=0
    for law in families:
        start=time.process_time()
        sums=np.zeros(3,'i8')
        raw=hashlib.sha256()
        pred=[hashlib.sha256() for _ in range(2)]
        actions=hashlib.sha256()
        lower=np.full(3,np.inf)
        diffs=np.zeros(3,'i8')
        for j in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            obs.update(x.tobytes());obs.update(y.tobytes())
            out,p=fn(x)
            ticks+=2*len(x)*(law.length+1)
            raw.update(out.tobytes())
            actions.update(p.tobytes())
            # The terminal symbol invokes only the 4 frozen state lanes.
            score=out.view('<f8')
            lower=np.minimum(lower,abs(score).min(axis=(0,1)))
            diffs+=(score[:,0]!=score[:,1]*np.array([-1.,-1.,1.])).sum(axis=0)
            hit=p[:,:,:2]==(np.stack([y,-y],axis=1)[:,:,None]>0)
            sums[:2]+=hit.sum(axis=(0,1))
            sums[2]+=p[:,:,2].sum(dtype='i8')
            for i in range(2):pred[i].update(np.packbits(hit[:,:,i]).tobytes())
            if j%32==31:print(law.name,j+1,flush=True)
        row=ref['results'][law.name]
        votes=['hcsn_prior','hcsn_arbitrated']
        exact=[pred[i].hexdigest()==row['streams'][k] and sums[i]==row['correct'][k] for i,k in enumerate(votes)]
        route=bool(sums[2]==row['routes']['hcsn'][1])
        data[law.name]=dict(hit_and_routes=sums.tolist(),stream=[h.hexdigest()for h in pred],
            raw=raw.hexdigest(),actions=actions.hexdigest(),matched=list(map(bool,exact)),matched_route_count=route,
            symmetry_errors=diffs.tolist(),minima=lower.tolist())
        print(law.name,sums.tolist(),data[law.name]['matched'],route,time.process_time()-start,flush=True)
    need(obs.hexdigest()==ref['sample'],'sample')
    passed=all(all(z['matched'])and z['matched_route_count']for z in data.values())
    save(d,'gate_replay.json',dict(compiler=rec,program=sha((d/'gate.hepta').read_bytes()),
        harness=sha((d/'gate_driver.c').read_bytes()),matched=passed,reference=sha(b),sample=obs.hexdigest(),
        steps_including_query=ticks,pairs_per_law=N,results=data))
