from pathlib import Path
import sys,hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import six_order_test as original, six_local as local, six_front as front
FRESH=9110824023017


def evaluate(m,clips):
    from six_wave import analysis
    fs=[analysis(x)for x in clips]
    q=local.score_batch(m,np.concatenate(fs),np.cumsum([0]+list(map(len,fs))))
    raw=np.array([all(front.wave_report(x,f=f).values())for x,f in zip(clips,fs)])
    q['raw_local']=q['local_pass']&raw
    q['raw_primary']=q['pass']&raw
    return dict(n=len(clips),**{k:int(v.sum())for k,v in q.items()if v.dtype.kind=='b'})


def mutate(x,k):
    rng=np.random.Generator(np.random.PCG64(FRESH+109177*k+177))
    edge=(np.arange(1,6)+rng.uniform(-.18,.18,size=5))/6
    s=np.split(x,(edge*len(x)).astype(int))
    i=rng.integers(0,5)
    ab=s.copy()
    ab[i],ab[i+1]=ab[i+1],ab[i]
    cd=s.copy()
    cd[i+1]=cd[i]
    ss=s.copy()
    ss[-1]=np.zeros_like(ss[-1])
    return np.concatenate(ab),np.concatenate(cd),np.concatenate(ss),x[::-1]


def main(src,p):
    frozen=json.loads((ROOT/'six_local_pin.json').read_bytes())
    for name,h in frozen.items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h:raise ValueError('pinned input')
    m=local.load(src)
    cmd=original.audio(p)
    original.FRESH=FRESH
    # Locally constructed labels are not supplied to gate functions.
    trials={'cmd':cmd}
    for k in ('adjacent','duplicate','tail','quiet'):
        trials[k]=[original.change(x,k)for x in cmd]
    for k,group in zip(('adj_change','dup_change','tail_change','back'),zip(*(mutate(x,i)for i,x in enumerate(cmd)))):
        trials[k]=group
    out=dict(seed=FRESH)
    for k,q in trials.items():
        out[k]=evaluate(m,q)
        print(k,*(out[k][key] for key in ('pass','ordered','unique','local_pass','tight','raw_local')),flush=True)
    new={k:evaluate(m,original.challenge(k))for k in original.TYPES}
    out['fresh']=new
    out['fresh_total']={key:sum(v[key]for v in new.values())for key in new['zero']}
    print('fresh',out['fresh_total'],flush=True)
    return out


if __name__=='__main__':
    v=main(Path(sys.argv[1]),Path(sys.argv[2]))
    b=(json.dumps(v,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    p=ROOT/'six_local_result.json'
    if '--check'in sys.argv:
        if p.read_bytes()!=b:raise ValueError('replay')
    else:
        with p.open('xb')as f:f.write(b)
    print(len(b),hashlib.sha256(b).hexdigest())
