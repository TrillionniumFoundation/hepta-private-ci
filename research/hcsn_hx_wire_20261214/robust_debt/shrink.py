"""Exploratory decomposition of the fixed .65 shrinkage effect, no retuning."""
from models import (MODES,DOMAINS,SEEDS,restore,datasets,digest,np,json,HERE,threadpool_limits)
import stress as s
from report import estimate
from scipy.special import logsumexp

SCALE=.65


def projector(sensor,kind):
    c=sensor.c
    t,d=sensor.t,sensor.d
    def fit(a):
        return np.linalg.solve(a+SCALE**2*np.eye(len(a)),a)
    if kind=="none":
        return np.eye(len(c))
    if kind=="causal":
        w=np.zeros_like(c)
        for j in range(1,t+1):
            end=j*d
            w[:end,end-d:end] = fit(c[:end,:end])[:,-d:]
        return w
    if kind=="full":
        return fit(c)
    if kind=="amplitude":
        w=fit(c)
        # Match average centered squared norm under the fitted training prior.
        gain = np.sqrt(np.trace(w.T @ c @ w)/np.trace(c))
        return gain*np.eye(len(c))
    i=np.arange(len(c))
    labels = {"diagonal":i,"frame":i//d,"channel":i%d}[kind]
    block = labels[:,None]==labels[None,:]
    return fit(c*block)


def apply(x,sensor,kind):
    if kind=="none":
        return x
    w=projector(sensor,kind)
    return ((x.reshape(len(x),-1)-sensor.mu) @ w+sensor.mu).reshape(x.shape)


def run(mode,domain,sets,panels):
    sensor=s.Sensor(sets[domain][0][0])
    runs={}
    for index,stage in ((1,"development"),(2,"test")):
        x,y,group=sets[domain][index]
        ids = np.arange(len(y)) if group is None else group
        _,inverse=np.unique(ids,return_inverse=True)
        counts=np.bincount(inverse)
        result={}
        for key in ("none","amplitude","diagonal","frame","channel","causal","full"):
            a=apply(x,sensor,key)
            if key=="full":
                expected=sensor.restore(x,np.zeros(len(x),int),(0,0.,SCALE))
                np.testing.assert_allclose(a,expected,atol=1e-11,rtol=0)
            raw_q = {"exact":[],"two":[]}
            losses = {"exact":[],"two":[]}
            for model,q,alpha in panels:
                b=s.channels(a,model,mode,domain)
                for coding,wire in (("exact",b),("two",s.codec(b,q,alpha))):
                    logits=s.upper(wire,model,mode)
                    hit=(logits.argmax(1)==y)
                    raw_q[coding].append(np.bincount(inverse,weights=hit)/counts)
                    losses[coding].append((logsumexp(logits,axis=1)-logits[np.arange(len(y)),y]).mean())
            result[key]={k:(np.mean(raw_q[k],axis=0)*100,np.mean(losses[k]))
                         for k in ("exact","two")}
        measures={}
        for code in ("exact","two"):
            table={k:[round(float(a[code][0].mean()),6),round(float(a[code][1]),6)]
                   for k,a in result.items()}
            diff={"full-"+k:result["full"][code][0]-a[code][0]
                  for k,a in result.items() if k!="full"}
            diff["causal-none"]=result["causal"][code][0]-result["none"][code][0]
            deltas=estimate(diff)
            measures[code]=dict(table=table,paired=deltas)
        runs[stage]=measures
        print(mode,domain,stage,[p[0] for p in measures["two"]["table"].values()],flush=True)
    return runs


def main():
    sets=datasets()
    out={}
    for mode in MODES:
        plans=json.loads((HERE/f"calibration_{mode}.json").read_text())
        models=[]
        for seed,entry in zip(SEEDS,plans):
            p=restore(mode,seed,sets)
            if entry["weights_sha"]!=digest(p):
                raise ValueError("wrong checkpoint")
            q=entry["plans"]["2"]
            models.append((p,np.array(q["levels"]),q["feedback"]))
        out[mode]={d:run(mode,d,sets,models) for d in DOMAINS}
    (HERE/"shrink.json").write_text(json.dumps(out,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
