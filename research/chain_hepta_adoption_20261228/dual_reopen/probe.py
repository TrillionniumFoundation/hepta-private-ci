"""Independent direct DFT readout for the approved 19-window DSADS panel. Standard library."""
from base64 import b64encode
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
from time import monotonic_ns

PACKED='ec29ebe0b4f0bb0bf7c5f7689ee561a01bac8209c7cf00c457ed247e49a04b5d'
EXPANDED='5ddc5c4b90f03ca25e173fe5d10bb4fccaf03b49944d72cef8858efe4622ad84'
ROOTS=[(math.cos(math.tau*j/125), -math.sin(math.tau*j/125)) for j in range(125)]
COS=[tuple(ROOTS[t*k%125][0] for t in range(125)) for k in range(1,63)]
SIN=[tuple(ROOTS[t*k%125][1] for t in range(125)) for k in range(1,63)]


def check(test, name):
    if not test:
        raise ValueError(name)


def sha(data):
    return sha256(data).hexdigest()


def dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b,strict=True))


def describe(x):
    """Compute 54 marginal values, 54 band amplitudes and 36 distinct covariances."""
    check(len(x)==1125, 'window shape')
    columns=[x[i::9] for i in range(9)]
    means=[math.fsum(c)/125 for c in columns]
    centered=[[v-u for v in c] for c,u in zip(columns,means)]
    out=means+[math.sqrt(dot(c,c)/125) for c in centered]
    out.extend(map(min,columns))
    out.extend(map(max,columns))
    out.extend(math.sqrt(math.fsum((a-b)**2 for a,b in zip(c[1:],c))/124) for c in columns)
    out.extend(dot(c[1:],c[:-1])/124 for c in centered)
    energy=[]
    for c in centered:
        values=[0.0]
        for co,si in zip(COS,SIN):
            re,im=dot(c,co),dot(c,si)
            values.append(re*re+im*im)
        energy.append(values)
    edges=[1,2,4,8,16,32,63]
    for a,b in zip(edges,edges[1:]):
        out.extend(math.sqrt(2*math.fsum(v[a:b]))/125 for v in energy)
    out.extend(dot(c,d)/125 for i,c in enumerate(centered) for d in centered[i+1:])
    check(len(out)==144 and all(map(math.isfinite,out)), 'features')
    return out


def decode(data):
    check(len(data)==11164, 'model shape')
    fields=struct.unpack('<18d2755f',data)
    check(all(map(math.isfinite,fields)) and min(fields[9:18])>0, 'transform')
    return fields


def predict(model, raw):
    x=struct.unpack('<1125f',raw)
    check(all(map(math.isfinite,x)), 'finite signal')
    normalized=[min(5.,max(-5.,(a-model[j%9])/model[j%9+9]))/5 for j,a in enumerate(x)]
    norm=struct.pack('<1125f',*normalized)
    features=describe(struct.unpack('<1125f',norm))
    scores=[dot(features,model[18+c:2754:19])+model[2754+c] for c in range(19)]
    check(all(map(math.isfinite,scores)), 'scores')
    return norm,struct.pack('<144d',*features),struct.pack('<19d',*scores)


def worker(model_path, panel_path, expected, order):
    t0=monotonic_ns()
    data=model_path.read_bytes()
    check(sha(data)==PACKED, 'fixed P319 release')
    model=decode(data)
    expanded=sha(struct.pack('<2773d',*model))
    check(expanded==EXPANDED,'expanded snapshot')
    seq=list(range(19))
    if order=='reverse':
        seq.reverse()
    else:
        check(order=='forward','pass')
    parts=[None]*19
    with panel_path.open('rb') as f:
        check(f.seek(0,2)==19*4500, 'panel size')
        for idx in seq:
            f.seek(idx*4500)
            parts[idx]=f.read(4500)
    joined=b''.join(parts)
    check(len(joined)==85500 and sha(joined)==expected,'panel digest')
    t1=monotonic_ns()
    rows=[None]*19
    for idx in seq:
        rows[idx]=predict(model,parts[idx])
    norms,features,scores=[b''.join(c) for c in zip(*rows)]
    pred=[max(range(19),key=s.__getitem__) for s in struct.iter_unpack('<19d',scores)]
    return dict(packed=sha(data),expanded=expanded,panel=sha(joined),norm=sha(norms),
                features=sha(features),scores=sha(scores),pred=pred,
                f64=b64encode(scores).decode('ascii'),order=seq,
                input_order=sha(b''.join(parts[i] for i in seq)),
                score_order=sha(b''.join(rows[i][2] for i in seq)),
                start=t0,ready=t1,end=monotonic_ns())


def run(model,panel,pin):
    trials=[]
    for direction in ('forward','reverse'):
        t=monotonic_ns()
        line=subprocess.check_output([sys.executable,'-ISBO',Path(__file__).resolve(),
              'worker',model,panel,pin,direction],timeout=90)
        trials.append(dict(start=t,stop=monotonic_ns(),result=json.loads(line)))
    a,b=[q['result'] for q in trials]
    check(all(a[k]==b[k] for k in ['packed','expanded','panel','norm','features','scores','pred','f64']),
          'reopened and reordered')
    return dict(probe=sha(Path(__file__).read_bytes()),trials=trials,python=list(sys.version_info[:3]))


if __name__=='__main__':
    if len(sys.argv)==4:
        report=run(*sys.argv[1:])
    elif len(sys.argv)==6 and sys.argv[1]=='worker':
        report=worker(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],sys.argv[5])
    else:
        raise SystemExit('probe.py MODEL PANEL SHA256')
    print(json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False))
