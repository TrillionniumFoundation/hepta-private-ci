"""Synthetic functional audit of the inference and confirmation entry points."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from itertools import accumulate
from bisect import bisect_right
from fractions import Fraction
import random
import math
import json
import argparse
import numpy as np
from session import model,exact,load_table,Head,SIZES,check,sha,Q
import confirm_exact as verification
import confirm as formulas
from field import Prefix,evidence


def rejected(f,*args):
    try:
        f(*args)
    except ValueError:
        return
    raise AssertionError('expected rejection')


def probes(size,folder,op):
    f,t=model.base(folder,size)
    _,u=load_table(folder,size)
    prefix=b'synthetic A03 datum X\n'*3
    prompt=b'datum A03 '
    query=(b'synthetic A03 datum X\n'*5)+bytes(range(64))
    h=Head()
    h.support(prefix)
    losses=[]
    wins=0
    native=op.calls
    for j in range(1,len(query)):
        ctx=query[max(0,j-5):j]
        i=int(f.encode(query[:j])[-1])
        d=model.Dist(t[i],model.context(h,ctx))
        full=d.all()
        y=query[j]
        nums,den=exact.forecast(h,u[i],ctx).all(exact.reference)
        # Empty levels multiply both integers by g in exact.forecast.
        # predict.context omits them. Cross-multiply the rational measures.
        check(all(a*den==b*full[1] for a,b in zip(full[0],nums,strict=True)),'full')
        a,b=d.target(y,op)
        q=Fraction(t[i][y],Q)
        for k,g in enumerate(exact.GAIN[:len(ctx)],1):
            raw=[prefix,query[:j]]
            values=[v[z] for v in raw for z in range(k,len(v)) if v[z-k:z]==ctx[-k:]]
            q=(q*g+values.count(y))/(g+len(values))
        check(Fraction(a,b)==q and full[0][y]==a and full[1]==b,'single target')
        losses.append(exact.nll(a,b))
        wins+=int(y==full[0].index(max(full[0])))
        h.learned(ctx,y)
        check(full==d.all(),'distribution changed')
    qh=Head()
    qh.support(prefix)
    scored=model.evaluate(f,t,qh,query,op)
    check(scored['top1']==wins and scored['edited_nll']==math.fsum(losses)/len(losses) and
          qh.pack()==h.pack(),'score and terminal')
    seed=551031
    rng=random.Random(seed)
    state=Head()
    state.support(prefix)
    state.support(prompt)
    seq=prompt
    for _ in range(12):
        key=int(f.encode(seq)[-1])
        shot=exact.forecast(state,u[key],seq[-5:])
        canonical=exact.Forecast(shot.masses,tuple(row for row in shot.levels if row[2]))
        nums,den=canonical.all(exact.reference)
        sample=rng.randrange(den)
        y=next(i for i,bound in enumerate(accumulate(nums)) if sample<bound)
        state.learned(seq[-5:],y)
        seq+=bytes([y])
    warm=Head()
    warm.support(prefix)
    generated=model.generate(f,t,warm,prompt,12,seed,op)
    check(generated['sample_hex']==seq[len(prompt):].hex() and warm.pack()==state.pack(),'generation')
    b=warm.pack()
    rejected(model.evaluate,f,t,warm,b'',op)
    rejected(model.generate,f,t,warm,b'x',0,seed,op)
    rejected(model.generate,f,t,warm,b'x',257,seed,op)
    rejected(model.generate,f,t,warm,b'y'*2049,1,seed,op)
    check(b==warm.pack(),'invalid CLI bounds')
    return (f,t),dict(steps=len(losses),score=scored['edited_nll'],calls=op.calls-native,
                      generated=12,invalid=4)


def fixture(models,folder):
    # Synthetic mechanics only. 21 distinct byte windows copied into 48 positions
    # each to exercise the registered shape. No work, real author or source file.
    samples=[(f'Module {j} R{j+3} units\n'.encode()*40)[:385] for j in range(21)]
    fragments=[s[64:] for s in samples]
    prefixes=[Prefix(s[:64]) for s in samples]
    data=np.stack([evidence((prefixes[i],prefixes[i-1]),seq)
                   for i,seq in enumerate(fragments)]).astype(float)
    records=[]
    for f,t in models:
        base=np.array([[t[key][y]/Q for key,y in zip(f.encode(q[:-1]),q[1:],strict=True)]
                       for q in fragments])
        records.append(formulas.score(base,base,base,data))
    prior=np.stack(records,axis=1)
    panel=np.repeat(prior[:,:,None,:,:],48,axis=2)
    check(panel.shape==(21,3,48,5,10),'fixture')
    path=folder/'causal_lag2_20261229'/'slots'
    path.mkdir(parents=True)
    for j in range(7):
        np.savez_compressed(path/f'loss-{j:02}.npz',loss=panel[3*j:3*j+3])
    starts=[385*i for i in range(48)]
    roster=[]
    for i,window in enumerate(samples):
        raw=window*48
        filename=f'probe-{i}.bin'
        (folder/filename).write_bytes(raw)
        roster.append(dict(id=i,file=filename,sha256=sha(raw)))
    stamp=dict(third=False,sizes=list(SIZES),methods=list(formulas.METHODS),
               shape=list(panel.shape),parts=7,loss=verification.digest(panel),
               records=[dict(id=i,positions=starts) for i in range(21)])
    archive=path/'report.json'
    with patch.multiple(verification,HERE=folder/'synthetic',BOOKS=roster,offsets=lambda *args:starts):
        tests=[dict(third=True),dict(shape=[1]),dict(parts=8),dict(sizes=list(reversed(SIZES))),
               dict(methods=['wrong']),dict(records=list(reversed(stamp['records']))),dict(loss='0'*64)]
        for update in tests:
            archive.write_text(json.dumps(stamp|update))
            rejected(verification.run,models,folder,'slots')
        archive.write_text(json.dumps(stamp))
        report=verification.run(models,folder,'slots')
        check(report['native_checks']==967680 and report['restores']==2016 and
              report['max_absolute_nll_error']<1e-12 and report['failures']==0,'confirmation')
    return dict(distinct=21,copies=48,invalid=len(tests),native=report['native_checks'],
                max_abs_nll_error=report['max_absolute_nll_error'],restores=report['restores'])


def audit(tables):
    op=exact.Kernel()
    loaded=[]
    tests={}
    for size in SIZES:
        model_params,details=probes(size,tables,op)
        loaded.append(model_params)
        tests[size]=details
    with TemporaryDirectory() as temp:
        result=fixture(loaded,Path(temp))
    return dict(synthetic_only=True,profiles=tests,fixture=result)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('tables',type=Path)
    arg.add_argument('--out',type=Path)
    opts=arg.parse_args()
    report=audit(opts.tables)
    if opts.out:
        with opts.out.open('x') as f:
            json.dump(report,f,indent=2)
    else:
        check(report==json.loads(Path(__file__).with_name('review.json').read_bytes()),'replay')
    print(report)
