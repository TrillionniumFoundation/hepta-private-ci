"""Exercise the bit serializer and receiver on every original test sample."""
import json
from models import (arc,np,MODES,SEEDS,DOMAINS,HERE,datasets,restore,digest,threadpool_limits)
import stress as s
from transport import packet,receive


def run():
    sets=datasets()
    rows=[]
    for mode in MODES:
        plans=json.loads((HERE/f"calibration_{mode}.json").read_text())
        for seed,entry in zip(SEEDS,plans):
            p=restore(mode,seed,sets)
            if digest(p)!=entry["weights_sha"]:
                raise ValueError("invalid restore")
            for domain in DOMAINS:
                x,y,_=sets[domain][2]
                b=s.channels(x,p,mode,domain)
                n,t,h=b.shape
                packed=0
                for bps in s.BITS:
                    levels=s.levels(bps)
                    raw=packet(b,levels)
                    recovered=receive(raw,levels,t,h)
                    np.testing.assert_array_equal(recovered,s.codec(b,levels))
                    packed+=len(b)
                summary=dict(mode=mode,seed=seed,domain=domain,n=n,shape=[t,h],uniform_packets=packed,
                             min_B=float(b.min()),max_B=float(b.max()))
                for bits in (1,2):
                    item=entry["plans"][str(bits)]
                    q=np.array(item["levels"])
                    alpha=item["feedback"]
                    buf=packet(b,q,alpha)
                    if buf.nbytes!=bits*n*t*h//8:
                        raise ValueError("payload")
                    recv=receive(buf,q,t,h)
                    np.testing.assert_array_equal(recv,s.codec(b,q,alpha))
                    z=s.upper(recv,p,mode)
                    e=(b-recv)/arc.DB
                    res=np.zeros_like(e[:,0])
                    overloaded=0
                    for j in range(t):
                        target=(b[:,j]-arc.B0)/arc.DB + alpha*res
                        overloaded+=int((abs(target)>1+1e-12).sum())
                        res=e[:,j]+alpha*res
                    summary[str(bits)] = dict(bytes_per_sample=buf.shape[1],correct=int((z.argmax(1)==y).sum()),
                                                max_abs_residue=float(abs(res).max()),outside=overloaded)
                rows.append(summary)
            print(mode,seed,"checked",flush=True)
    (HERE/"transport.json").write_text(json.dumps(rows,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        run()
