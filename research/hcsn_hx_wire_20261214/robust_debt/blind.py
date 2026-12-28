"""Exploratory repeat with new corruption draws, no supplied jitter or noise level.

The original recordings and images are reused. Erasure positions are still known.
"""
from models import np, json, SEEDS, DOMAINS, MODES, restore, datasets, HERE, digest, threadpool_limits
import stress as s
from report import estimate
from scipy.special import softmax
import sys


class Blind:
    """Moment-matched Gaussian channel likelihoods. No label or speaker input."""
    def __init__(self,train):
        self.sensor=s.Sensor(train)
        self.templates={}

    def candidates(self,lost):
        candidates=[]
        for jitter in (0.,.45):
            for sigma in (0.,.2,.4,.6,.8):
                mean,cross,cov=self.sensor.law(jitter,sigma)
                proposals={}
                for start in (range(self.sensor.t-lost+1) if lost else [0]):
                    frame = np.arange(len(mean))//self.sensor.d
                    keep = np.flatnonzero((frame<start)|(frame>=start+lost))
                    chol=np.linalg.cholesky(cov[np.ix_(keep,keep)])
                    inverse=np.linalg.solve(chol,np.eye(len(keep)))
                    slope=inverse.T @ inverse @ cross[:,keep].T
                    proposals[start]=(keep,mean[keep],slope,inverse,np.log(chol.diagonal()).sum())
                candidates.append(proposals)
        return candidates

    def predict(self,observed,starts,lost):
        if lost not in self.templates:
            self.templates[lost]=self.candidates(lost)
        raw=observed.reshape(len(observed),-1)
        result=np.empty_like(raw)
        for start in np.unique(starts):
            mask=starts==start
            weights=[]
            means=[]
            for tables in self.templates[lost]:
                keep,mu,slope,inv,logdet=tables[start]
                d=raw[mask][:,keep]-mu
                weights.append(-.5*((d@inv.T)**2).sum(1)-logdet)
                means.append(self.sensor.mu+d@slope)
            pi=softmax(np.stack(weights),axis=0)
            result[mask]=np.einsum("ij,ijk->jk",pi,np.stack(means))
        return result.reshape(observed.shape)


def run(domain,sets,models):
    x,y,g = sets[domain][2]
    sensor = Blind(sets[domain][0][0])
    if g is None: g=np.arange(len(y))
    _,inv = np.unique(g,return_inverse=True)
    counts = np.bincount(inv)
    n = len(counts)
    out={}
    for case in ("clean","noise25","noise65","joint"):
        clean=case=="clean"
        profile=(0,0.,0.) if clean else s.CASES[case]
        repeats = 1 if clean else 3
        totals={mode:{key:np.zeros(n) for key in ("none","nominal","constant","blind")} for mode in MODES}
        squared=[]
        for j in range(repeats):
            raw,i = (x,np.zeros(len(x),dtype=int)) if clean else s.corruption(x,case,domain,j,panel=302)
            data = dict(none=raw,
                        nominal=raw if clean else sensor.sensor.restore(raw,i,profile),
                        constant=sensor.sensor.restore(raw,i,(profile[0],0.,.65)),
                        blind=sensor.predict(raw,i,profile[0]))
            squared.append([float(np.mean((a-x)**2)) for a in data.values()])
            for mode,items in models.items():
                for p,q,alpha in items:
                    for key,v in data.items():
                        b=s.channels(v,p,mode,domain)
                        z=s.upper(s.codec(b,q,alpha),p,mode)
                        totals[mode][key] += np.bincount(inv,weights=(z.argmax(1)==y),minlength=n)/counts
        values={}
        for mode,methods in totals.items():
            rates={k:v*100/(repeats*len(SEEDS)) for k,v in methods.items()}
            diff = {k+"-none":v-rates["none"] for k,v in rates.items() if k!="none"}
            diff["blind-constant"] = rates["blind"]-rates["constant"]
            diff["blind-nominal"] = rates["blind"]-rates["nominal"]
            values[mode] = dict(acc={k:round(float(v.mean()),6) for k,v in rates.items()},
                                paired=estimate(diff))
        out[case]=dict(repeats=repeats,mse=np.round(np.mean(squared,0),8).tolist(),values=values)
        print(domain,case,values["arc"]["acc"],flush=True)
    return out


def main():
    sets=datasets()
    models={}
    for mode in MODES:
        plans=json.loads((HERE/f"calibration_{mode}.json").read_text())
        models[mode]=[]
        for seed,plan in zip(SEEDS,plans):
            p=restore(mode,seed,sets)
            if plan["weights_sha"]!=digest(p):
                raise ValueError("model mismatch")
            q=plan["plans"]["2"]
            models[mode].append((p,np.array(q["levels"]),q["feedback"]))
    result={d:run(d,sets,models) for d in DOMAINS}
    (HERE/"blind.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
