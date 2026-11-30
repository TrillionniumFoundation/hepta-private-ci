"""External corpus transfer for the observed-index first-passage law. Use fit then score."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, gammaincc, log_ndtr


EPFL_SHA = "fe228e9794bb9825f5e8e914d48eae9a3f4fdbad8023e00fe45f1d6b248dd95d"
METHODS = ("moving","fixed","gamma","logistic","constant")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def windows(i,v,events):
    if not np.all(np.isfinite(i)) or not np.all(np.isfinite(v)):
        raise ValueError("Non-finite current or voltage")
    k=np.arange(len(i))
    last=np.maximum.accumulate(np.where(events>0,k,-10000))
    age=np.full(len(i),100.)
    age[1:]=np.minimum(100,np.maximum(0,k[1:]-1-last[:-1])*5.)
    valid=(k>=10)&((np.abs(i)>1)|(np.abs(np.roll(i,1))>1))
    k=k[valid]
    signed=np.column_stack([(v[k-1]+60)/12,(v[k-1]-v[k-2])/6,i[k-1]/150])
    f=np.column_stack([np.ones(len(k)),np.clip(signed,-4,4),np.log1p(age[k]/5)])
    z=np.clip((i[k]-i[k-1])/150,-4,4)
    return np.column_stack([f,z,age[k]/5,(events[k]>0).astype(float)])


def epfl(path):
    if sha(path)!=EPFL_SHA:
        raise ValueError("EPFL ZIP identity")
    out=[]
    with zipfile.ZipFile(path) as archive:
        names=sorted(n for n in archive.namelist()
                     if re.fullmatch(r"ChallengeA/training/[0-9]{2}-[0-9]+\.voltage",n))
        for n in names:
            a=np.loadtxt(io.BytesIO(archive.read(n)))
            if a.shape[1]!=3 or not np.all(np.diff(a[:,0])==1):
                raise ValueError("EPFL time or column schema")
            cutoff=len(a)//25*25
            i=a[:cutoff,1].reshape(-1,25).mean(1)
            raw=a[:cutoff,2]
            v=np.median(raw.reshape(-1,25),axis=1)
            ups=np.where((raw[:-1]<-20)&(raw[1:]>=-20))[0]+1
            detected=[]
            for t in ups:
                if not detected or t-detected[-1]>=10:
                    detected.append(int(t))
            count=np.bincount(np.asarray(detected,dtype=int)//25,minlength=len(i))
            rows=windows(i,v,count)
            out.append((Path(n).stem.split("-")[0],Path(n).stem,rows))
    return out


def allen(directory,manifest):
    out=[]
    for r in json.loads(manifest.read_text())['records']:
        if r['status']!='ok':
            raise ValueError("Missing prespecified donor")
        donor=str(r['donor'])
        record=directory/(donor+'-'+str(r['specimen'])+'.npz')
        if sha(record)!=r['data_sha256']:
            raise ValueError("Binned record hash mismatch for "+donor)
        with np.load(record,allow_pickle=False) as d:
            for k,item in enumerate(r['sweeps']):
                if item['stimulus'] in ("Noise 1","Noise 2"):
                    data=windows(d['i'+str(k)].astype(float),d['v'+str(k)].astype(float),d['n'+str(k)])
                    out.append((donor,str(item['sweep']),data))
    return out


def probability(name,theta,rows):
    f,z,age=rows[:,:5],rows[:,5],rows[:,6]
    if name=="constant":
        return np.full(len(rows),theta[0])
    if name=="logistic":
        return expit(f@theta[:5]+theta[5]*z)
    if name=="gamma":
        shape=np.exp(theta[0])
        scale=np.exp(np.clip(f[:,:4]@theta[1:5]+theta[5]*z,-2.5,6))
        return -np.expm1(np.log(gammaincc(shape,(age+1)/scale))-
                         np.log(gammaincc(shape,age/scale)))
    x=np.logaddexp(0,f@theta[:5])+.02
    c=np.tanh(theta[6])
    u=theta[5]+c*z
    if name=="moving":
        m=x+u
        sd=np.sqrt(1-c*c)
        k=2*x
        return np.exp(log_ndtr(-m/sd))+np.exp(-k*m+.5*(k*sd)**2+log_ndtr((m-k*sd**2)/sd))
    if name=="fixed":
        return np.exp(log_ndtr(-x-u))+np.exp(-2*u*x+log_ndtr(-x+u))
    raise ValueError(name)


def evaluate(rows,p):
    y=rows[:,-1]
    p=np.clip(p,1e-8,1-1e-8)
    return dict(n=len(y),events=int(y.sum()),predicted_rate=float(p.mean()),observed_rate=float(y.mean()),
                nll=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),
                brier=float(np.mean((p-y)**2)))


def fit(name,rows):
    if name=="constant":
        return dict(theta=[float(rows[:,-1].mean())],success=True,code=0)
    if name in ("moving","fixed"):
        start=np.array([1.,-.4,0.,0.,0.,0.,-.4])
        bounds=[(-5,5)]*5+[(-4,4),(-2.5,2.5)]
    elif name=="gamma":
        start=np.array([.2,1.,0.,0.,0.,0.])
        bounds=[(-1.5,3)]+[(-4,4)]*5
    else:
        start=np.zeros(6)
        start[0]=-2
        bounds=[(-8,8)]*6
    def loss(t):
        p=probability(name,t,rows)
        return evaluate(rows,p)['nll']+.001*np.sum(t*t)
    res=minimize(loss,start,method="L-BFGS-B",bounds=bounds,
                 options={"ftol":1e-11,"gtol":5e-6,"maxiter":200,"maxls":40})
    return dict(theta=res.x.tolist(),success=bool(res.success),code=int(res.status),message=str(res.message),
                objective=float(res.fun),iterations=int(res.nit),evaluations=int(res.nfev))


def scores(records, models):
    result=[]
    for group in sorted(set(g for g,_,_ in records)):
        pieces=[(n,r) for g,n,r in records if g==group]
        matrix=np.concatenate([r for n,r in pieces])
        result.append(dict(group=group,sweeps=[n for n,r in pieces],
                           arms={k:evaluate(matrix,probability(k,np.asarray(models[k]['theta']),matrix))
                                 for k in METHODS}))
    return result


def summary(results):
    return {k:{var:float(np.mean([r['arms'][k][var] for r in results]))
               for var in ('nll','brier','observed_rate','predicted_rate')} for k in METHODS}


def intervals(results):
    rng=np.random.default_rng(8130615)
    inds=rng.integers(len(results),size=(10000,len(results)))
    stats={}
    for k in ('fixed','gamma','logistic'):
        diffs=np.array([r['arms']['moving']['nll']-r['arms'][k]['nll'] for r in results])
        boot=diffs[inds].mean(1)
        stats[k]=dict(moving_minus_comparator=float(diffs.mean()),
                      interval97_5=np.quantile(boot,[.0125,.9875]).tolist(),
                      moving_better_donors=int(np.sum(diffs<0)))
    return stats


def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='stage',required=True)
    a=sub.add_parser('fit')
    a.add_argument('epfl',type=Path);a.add_argument('output',type=Path)
    a=sub.add_parser('score')
    a.add_argument('models',type=Path);a.add_argument('directory',type=Path)
    a.add_argument('manifest',type=Path);a.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.stage=='fit':
        records=epfl(args.epfl)
        groups=sorted(set(g for g,n,r in records))
        if len(groups)<3:
            raise ValueError("Too few source conditions")
        held=groups[-2:]
        train=np.concatenate([r for g,n,r in records if g not in held])
        models={k:fit(k,train) for k in METHODS}
        val=scores([t for t in records if t[0] in held],models)
        result=dict(epfl_sha=sha(args.epfl),train_groups=groups[:-2],held_groups=held,
                    n_fit=len(train),events_fit=int(train[:,-1].sum()),source_scores=val,
                    source_summary=summary(val),models=models)
    else:
        models=json.loads(args.models.read_text())['models']
        rows=allen(args.directory,args.manifest)
        per=scores(rows,models)
        pairs=intervals(per)
        passed=all(pairs[k]['interval97_5'][1]<0 and pairs[k]['moving_minus_comparator']<0
                   for k in ('fixed','gamma'))
        result=dict(model_file_sha=sha(args.models),manifest_sha=sha(args.manifest),groups=len(per),
                    sweeps=len(rows),windows=sum(len(x[2]) for x in rows),events=sum(int(x[2][:,-1].sum()) for x in rows),
                    macro=summary(per),paired=pairs,primary_pass=bool(passed),by_donor=per)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
