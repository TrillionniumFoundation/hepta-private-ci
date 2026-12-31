"""Full cross of an external visual source and independently synthesized PCM.
Pair construction uses references. Only the sensors' predictions enter arbitration.
"""
from hashlib import sha256
import numpy as np
from front import check,NONE
from ears import Ear,combine,voice,synthesize
from source import noise,stamp
from measure import tally,compact,gated
from review import examine

# Non-bijective near-misses from development confusions.
HARD=np.array([8,4,1,5,6,9,4,1,0,5])


def stats(ear,hits,y,tag):
    packet=[synthesize(k) for k in range(10)]
    decoder=ear.batch(packet)
    n=len(y)
    same=[decoder[int(i)] for i in y]
    branches=('signed','plain','joint','panel','direct')
    def one(rows):
        a=np.array([voice(h) for h in rows])
        v={k:gated(hits[k]) for k in branches}
        joined={k:np.where(b==a,b,-1) for k,b in v.items()}
        for m in ('agreement','loose','veto'):
            joined[m]=np.array([combine(e,r,m,p) for e,r,p in zip(hits['signed'],rows,hits['joint'])])
        check(np.array_equal(joined.pop('agreement'),joined['signed']))
        return {'ear':a}|joined
    def aligned(rows):
        return {k:tally(y,p) for k,p in one(rows).items()}

    report=dict(split=tag,visual=n,clean_audio_pool=10,keys=ear.fingerprint,pcm=stamp(packet),
                clean=aligned(same),missing=aligned([NONE]*n))
    for db in (0,-6):
        rows=[]
        digest=sha256()
        for start in range(0,n,64):
            waves=[]
            for i in range(start,min(start+64,n)):
                key=1842663+(-db)*10000+int(tag=='held')*3000+i
                w=noise(packet[int(y[i])],db,key)
                digest.update(w.tobytes())
                waves.append(w)
            rows.extend(ear.batch(waves))
        report['noise_'+str(db)]=dict(summary=aligned(rows),pcm=digest.hexdigest())
    def conflict(targets):
        total=0
        wrong={}
        for target in targets:
            check(np.all(y!=target))
            responses=one([decoder[k] for k in target])
            total+=n
            for k,p in responses.items():
                wrong[k]=wrong.get(k,0)+compact(p>=0)
        return dict(n=total,accepted=wrong)
    report['all_conflicts']=conflict([(y+j)%10 for j in range(1,10)])
    report['hard_conflicts']=conflict([HARD[y]])
    report['vision_missing']=sum(combine(NONE,u)>=0 for u in decoder)
    return report


def run():
    _,_,hits,y=examine('dev')
    return stats(Ear(),hits,y,'dev')
