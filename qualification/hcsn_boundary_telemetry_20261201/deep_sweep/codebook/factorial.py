"""Cross scalar-bin geometry and symbol-value lookup in an otherwise identical encoder."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import math
import random
import sys
import time
import zipfile
import numpy as np
from sklearn.model_selection import train_test_split
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import model

SEEDS=(9341,9643,9901)
HASH='1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'


def primitive(values):
    # Signed cofactors for the left kernel of a four-row, three-column matrix.
    a=[[1,int(v),int(w)] for v,w in values]
    def determinant(m):
        x,y,z=m
        return x[0]*(y[1]*z[2]-y[2]*z[1])-x[1]*(y[0]*z[2]-y[2]*z[0])+x[2]*(y[0]*z[1]-y[1]*z[0])
    r=[(-1)**i*determinant(a[:i]+a[i+1:]) for i in range(4)]
    g=math.gcd(*r)
    assert g>0
    r=[e//g for e in r]
    if next(e for e in r if e)!=abs(next(e for e in r if e)):
        r=[-e for e in r]
    assert all(sum(r[i]*a[i][j] for i in range(4))==0 for j in range(3))
    return r


def train(archive):
    with zipfile.ZipFile(archive) as f:
        data=np.loadtxt(io.BytesIO(f.read('pendigits.tra')),delimiter=',')
    fit,held=train_test_split(np.arange(len(data)),test_size=.2,stratify=data[:,-1],random_state=20997)
    mean,scale=data[fit,:-1].mean(0),data[fit,:-1].std(0)
    x=model.normalized(data[fit,:-1],mean,scale)
    xv=model.normalized(data[held,:-1],mean,scale)
    target=np.eye(10)[data[fit,-1].astype(int)]
    val=data[held,-1].astype(int)
    books={k:model.lookup(k) for k in ('plain','native')}
    arms=[(s,a,b) for s in SEEDS for a in books for b in books]
    random.Random(46309).shuffle(arms)
    rows=[]
    for seed,a,b in arms:
        t=model.Lookup(books[a].cuts,books[a].centers,books[b].values)
        w1,w2=model.initialize(seed);opt=model.Adam((w1,w2))
        stamps=[]
        start=time.perf_counter()
        for epoch in range(81):
            if epoch:
                opt.update((w1,w2),model.ste_gradients(x,target,w2,t,cache,head))
            cache=model.forward(x,w1,w2,t)
            head=model.ridge(cache[-1],target)
            if epoch in (0,80):
                pred=(model.forward(xv,w1,w2,t)[-1]@head[0]+head[1]).argmax(1)
                stamps.append(dict(epoch=epoch,correct=int((pred==val).sum()),elapsed_seconds=time.perf_counter()-start,
                                   pred_sha256=hashlib.sha256(pred.astype('i1').tobytes()).hexdigest()))
        rows.append(dict(seed=seed,bin_geometry=a,lookup=b,checkpoints=stamps))
    def score(seed, a, b):
        return next(row['checkpoints'][-1]['correct'] for row in rows if
                    (row['seed'],row['bin_geometry'],row['lookup'])==(seed,a,b))*100/len(val)
    contrasts=[]
    for s in SEEDS:
        nn=score(s,'native','native'); np_=score(s,'native','plain')
        pn=score(s,'plain','native'); pp=score(s,'plain','plain')
        contrasts.append(dict(seed=s,native_bin_effect_native_lookup=nn-pn,native_bin_effect_plain_lookup=np_-pp,
                              native_lookup_effect_native_bins=nn-np_,native_lookup_effect_plain_bins=pn-pp,
                              difference_of_differences=nn-pn-np_+pp))
    means={f'{a}_bin_{b}_lookup':np.mean([score(s,a,b) for s in SEEDS]) for a in books for b in books}
    return dict(archive_sha256=HASH,training=len(fit),held=len(held),
                protocol_sha256=hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
                primitive_code_relations={k:primitive(t.values) for k,t in books.items()},
                runs=rows,contrasts_pp=contrasts,mean_held_accuracy_percent=means)


def compile_prior(archive,state_dir):
    with zipfile.ZipFile(archive) as f:
        x=np.loadtxt(io.BytesIO(f.read('pendigits.tes')),delimiter=',')[:,:-1]
    log=[]
    for p in sorted(state_dir.glob('*.npz')):
        with np.load(p,allow_pickle=False) as s:
            t=model.Lookup(s['lookup_cuts'],s['lookup_centers'],s['lookup_values'])
            xn=model.normalized(x,s['mean'],s['scale'])
            z1,h,z2,h2=model.forward(xn,s['w1'],s['w2'],t)
            codes=t.codes(z1)
            def compiled(symbol, codetable, W, intercept):
                out=np.broadcast_to(intercept,(len(symbol),len(intercept))).copy()
                for unit in range(symbol.shape[1]):
                    pair=W[2*unit:2*unit+2]
                    base=codetable[0]@pair
                    delta=(codetable-codetable[0])@pair
                    out+=base
                    for k in range(1,4):
                        out+=(symbol[:,unit,None]==k)*delta[k]
                return out
            new_z2=compiled(codes,t.values,s['w2'][:-1],model.FEATURE_SCALE*s['w2'][-1])
            assert np.array_equal(new_z2,z2)
            new_scores=compiled(t.codes(new_z2),t.values/model.FEATURE_SCALE,s['coef'],s['intercept'])
            old_scores=h2@s['coef']+s['intercept']
            delta=np.max(np.abs(new_scores-old_scores))
            assert np.array_equal(old_scores.argmax(1),new_scores.argmax(1))
            log.append(dict(model=p.stem,hidden_integer_equality=True,classes_equal=len(x),
                            score_max_float64_absolute=float(delta)))
    assert len(log)==12
    return dict(models=len(log),unchanged_predictions=sum(row['classes_equal'] for row in log),rows=log)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('archive',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--compile-states',type=Path)
    args=a.parse_args()
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==HASH
    result=compile_prior(args.archive,args.compile_states) if args.compile_states else train(args.archive)
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
