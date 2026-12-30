"""Window normalization, compressed prefix and lossless KV packing."""
from pathlib import Path
import sys,subprocess,json,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import run as S

NAMES=['normalized','tail','packed','packed160']


def one(binary,folder,tokens,idx,g):
    n=len(tokens)
    target=folder/'extra.bin'
    p=subprocess.run([binary,str(idx),str(n),str(S.R),repr(float(g)),target],
                     input=tokens.tobytes(),capture_output=True,check=True)
    rows=p.stdout.decode().splitlines()
    _,count,size,table,context,setup=rows[0].split()
    data=[list(map(int,row.split()[1:])) for row in rows[1:-2]]
    peak=int(rows[-1].split()[1])
    meta=dict(steps=int(count),persistent_bytes=int(size)+(int(context) if idx<2 else 0),
              cache_arena=int(size),additional_constant_bytes=int(table),
              process_peak_KiB=peak,setup_ns=int(setup),raw=data,
              base_ns=int(rows[-2].split()[1])/8192)
    payload=target.read_bytes()
    y=np.frombuffer(payload,'<f8',count=n)
    hit=np.frombuffer(payload,'<i4',offset=8*n)
    S.need(len(data)==S.R and len(hit)==n and np.isfinite(y).all(),'extra')
    return y,hit,meta


def run(folder,primary):
    raw=primary.read_bytes()
    ref=json.loads(raw)
    S.need(ref['source']==S.sha((HERE/'stream.c').read_bytes()),'primary source')
    g=ref['gain']
    src=HERE/'more.c'
    binpath=folder/'extra'
    subprocess.run(['cc',*S.OPTIONS,str(src),'-lm','-o',str(binpath)],check=True)
    results=dict(source=S.sha(src.read_bytes()),primary=S.sha(raw),sizes={})
    rng=np.random.default_rng(S.SEED+17)
    for n in S.SIZES:
        t,q=S.data(n)
        S.need(S.sha(t.tobytes())==ref['lengths'][str(n)]['source'],'same task')
        _,full,window,_=S.reference(t,g)
        z=(1.-g)**np.arange(1,n+1)
        denominator=1.-(1.-g)**np.minimum(np.arange(1,n+1),S.W)+z
        normalized=window/denominator
        logs={k:[] for k in NAMES}
        outputs={}
        for _ in range(S.PASSES):
            for idx in rng.permutation(len(NAMES)):
                name=NAMES[idx]
                y,hit,meta=one(binpath,folder,t,idx,g)
                if name in outputs:
                    S.need(np.array_equal(y,outputs[name][0]),'repeat')
                outputs[name]=y,hit
                logs[name].append(meta)
        checks={}
        for key,(y,hit) in outputs.items():
            if key in NAMES[:2]:
                expected=normalized if key=='normalized' else full
                err=float(abs(y-expected).max())
                S.need(err<1.e-11,'window reference')
                checks[key]=dict(max_error=float(abs(y-full).max()),rule_error=err)
            else:
                support=q>=n-160 if key=='packed160' else np.ones(n,bool)
                good=y*t[q,2]>0
                S.need(np.array_equal(hit,support) and good[support].all(),'support')
                checks[key]=dict(correct=int(good.sum()),supported_correct=int(support.sum()),
                    max_hit_value_error=float(np.max(abs(y[support]-t[q[support],2]))))
        results['sizes'][n]=dict(accuracy=checks,times=S.timings(logs),raw=logs,
                empty_call_ns=S.interval([r['base_ns'] for v in logs.values() for r in v]))
        print(n,checks,flush=True)
    return results


if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        result=run(Path(tmp),Path(sys.argv[1]).parent/'RESULTS.json')
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
