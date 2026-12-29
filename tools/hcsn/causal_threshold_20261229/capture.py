"""Extract sufficient statistics from frozen CPU/HIA experiments. No network."""
from hashlib import sha256
from pathlib import Path
import json
import argparse
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
STEM=HERE.parent/'causal_stem_20261229'
CONTROL=HERE.parent/'causal_control_20261229'/'RESULT.json'
SIZES=('0.1B','0.5B','1B')
PIN='29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2'
CTRL='45027869e43c9cf717c579819fcfea0ee5581b8177784869506ff6ddc1515309'
DATA='commit_trial/commits.json'
Q=1<<24
GAP=(Q+24)//25


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return sha256(raw).hexdigest()


def files():
    release=(STEM/'RELEASE.json').read_bytes()
    check(sha(release)==PIN and sha(CONTROL.read_bytes())==CTRL,'source pins')
    items=json.loads(release)['files']
    for name in ['stem.py','program.py','native.py','shadow.py','protected.py','q24_renewal.hepta',DATA]+[
            'results/'+s+'/'+n for n in ('weights.npz','simulation.npz') for s in SIZES]:
        src=(STEM/name).read_bytes()
        check(items[name]==[len(src),sha(src)],'archive '+name)
    return json.loads(CONTROL.read_bytes())


REFERENCE=files()
sys.path.insert(0,str(STEM))
from stem import Stem,digest
from program import pick


def data():
    # Copy only event features. No label enters the score computation.
    samples=[np.asarray(r['events']) for r in json.loads((STEM/DATA).read_bytes())]
    check(len(samples)==130 and sum(map(len,samples))==1042,'history')
    x=np.zeros((len(samples),2,32),'f')
    for i,z in enumerate(samples):
        t=len(z)//2
        for j,segment in enumerate((z[:t],z[t:])):
            x[i,j,:4]=x[i,j,20:24]=segment.max(0)
            x[i,j,4:8]=segment.max(0)>0
            x[i,j,16:20]=z[:t if j==0 else len(z)].max(0)>0
            x[i,j,28:]=.5
    return x


def weights(size):
    return Stem.load(STEM/'results'/size/'weights.npz')


def history(size):
    base=REFERENCE['results'][size]
    with np.load(STEM/'results'/size/'simulation.npz',allow_pickle=False) as saved:
        archive=saved['events']
        observed=saved['observed']
    return base,archive,observed


def capture(size,dest):
    from native import Native
    from shadow import Readout,quantize
    from threadpoolctl import threadpool_limits
    model=weights(size)
    report,old,scores=history(size)
    events=data()
    check(digest(model.head)==report['model_head_sha256'],'head')
    with TemporaryDirectory(dir=HERE) as tmp:
        native=Native(tmp)
        readout=Readout(tmp)
        carry=None
        legacy=[]
        with threadpool_limits(limits=1,user_api='blas'):
            for t in range(2):
                z,carry=model.run(events[:,t:t+1],state=carry,native=native)
                legacy.append(z[:,0].copy())
        check(digest(carry)==report['terminal_sha256'],'legacy terminal state')
        h=np.vstack(legacy)
        y=model.predict(h)
        with threadpool_limits(limits=4,user_api='blas'):
            keys=model.run(old,native=native)[0]
            f=model.predict(keys)
        delta=float(abs(f-scores).max())
        check(delta<2e-5,'old score mismatch')
        u=np.vstack((h,keys.reshape(-1,model.d+1)))
        raw=readout(u,model.head)
        full=np.concatenate((y,scores.reshape(-1,7,4)))
        x=np.concatenate((events.transpose(1,0,2).reshape(-1,32),old.reshape(-1,32)))
        masks=x[:,16:20].astype(bool)
        gw=quantize(model.head[16:24])
        check((u[:,-1]==1).all(),'fixed bias')
        hidden=quantize(u[:,:-1])
        from guard import residual_ceil
        bins=residual_ceil(model.head[16:24])
        weighted_l1=np.abs(hidden)@bins[:,:-1].T
        bound=int(np.max(abs(hidden)))+16778
        check(bound<=8*Q,'activation domain')
        check(int(np.max(abs(gw[:,-1])))*Q+bound*int(np.max(abs(gw[:,:-1]).sum(1)))<2**63,
              'accumulator bound')
        acc=hidden@gw[:,:-1].T+gw[:,-1]*Q
        words=np.sign(acc)*(abs(acc)//Q)
        check(np.array_equal(raw[:,4:6].reshape(-1,8),words),'physical readout')
        masks2=masks.copy()
        masks2[:260]&=words[:260,:4]>0
        actual=pick(words[:,4:]/Q,masks2)
        check(actual[:260].tolist()==report['prefix_predictions']+report['final_predictions'],
              'previous HIA control decisions')
        original=pick(full[:,5],masks)
        meta=dict(archive_frames=512,historical_frames=260,scope='previous outcomes and simulation',
                  core=native.report,readout=readout.report,weight_sha256=digest(model.head),
                  hidden_sha256=digest(hidden),old_replay_max_abs=delta,
                  old_bitwise_equal=bool(np.array_equal(f,scores)),
                  max_hidden_word=int(abs(hidden).max()),max_accumulator_bound=(
                    int(np.max(abs(gw[:,-1])))*Q+bound*int(np.max(abs(gw[:,:-1]).sum(1)))),
                  historical_terminal=report['terminal_sha256'],profile=size)
    with (dest/(size+'.npz')).open('xb') as out:
        np.savez_compressed(out,acc=acc,weighted_l1=weighted_l1,hidden_l1=np.abs(hidden).sum(1),mask=masks,original=original,f32=full[:,4:6].reshape(-1,8),
                            metadata=json.dumps(meta,sort_keys=True))
    print(size,delta,meta['max_hidden_word'],flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('profiles',nargs='*')
    args=ap.parse_args()
    args.out.mkdir(exist_ok=True)
    for size in args.profiles or SIZES:
        capture(size,args.out)
