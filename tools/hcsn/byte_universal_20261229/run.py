"""Byte-causal UDHR runs without any loaded reference-language counts."""
import json,sys,time,resource,tempfile
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from ..byte_scene_20261229 import run as previous
from ..byte_retention_20261229.run import write,LAGS
from .model import Model,stream,fingerprint,ARMS,np,need

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_universal_20261229'
PINS={'PLAN.md':'c5254c3a03b0e35e9f8df2c5ed4956920a8f2859fe66c6519b159efba8d90ae2',
      'LOCK.json':'9320169d6d9ab0487ea37a272d694cf5cb7bda4029cc32abd8e8c2a30c382da8'}


def pins():
    for k,v in PINS.items():need(fingerprint((DOC/k).read_bytes())==v,k)
    lock=json.loads((DOC/'LOCK.json').read_bytes())
    old=previous.pins()
    need(all(old[k]==lock[k] for k in ('ref','sha256','path','bytes')),'source')
    for field in ('path','language','sha256'):
        vals={x[field] for x in lock['files']}
        need(len(vals)==len(lock['files'])==40 and not any(v[field] in vals for v in old['files']),
             'overlap')
    for f in lock['files']:
        off=[1024+(f['bytes']-1409)*(2*j+1)//32 for j in range(16)]
        need(off==f['starts'] and all(y-x>=385 for x,y in zip(off,off[1:])),'offset')
    return old,lock


def segments(z,f):
    key=f['path']
    need(z.namelist().count(key)==1,'member')
    b=z.read(key)
    need(len(b)==f['bytes'] and fingerprint(b)==f['sha256'],'member identity')
    spans=[b[j:j+385] for j in f['starts']]
    need(len(spans)==16 and all(len(x)==385 for x in spans),'blocks')
    return spans


def score(m,spans):
    full=np.vstack([stream(m,b[o:o+257]) for b in spans for o in (0,256)])
    need(len(full)==6144,'length')
    lags={str(k):[] for k in LAGS}
    for j,s in enumerate(spans):
        vals=np.stack([stream(m,s[64:],p) for p in (s[:64],spans[j-1][:64],b'')])
        need(vals.shape==(3,320,len(ARMS)) and np.all(vals[:,:,0]==vals[0,0,0]),'prefix')
        for k in LAGS:
            lags[str(k)].append(vals[:,k:k+64].mean(axis=1).tolist())
    return dict(n=len(full),whole=full.mean(0).tolist(),lags=lags)


def run(mode,archive,out):
    old,lock=pins()
    need(mode in ('dev','new'),'mode')
    group=old if mode=='dev' else lock
    start=time.monotonic()
    cpu=time.process_time()
    buf=archive.read_bytes()
    need(len(buf)==group['bytes'] and fingerprint(buf)==group['sha256'],'corpus')
    out.mkdir(exist_ok=False)
    files=[]
    with tempfile.TemporaryDirectory() as w,ZipFile(BytesIO(buf)) as z:
        m=Model(Path(w))
        seen={x for f in old['files'] for x in segments(z,f)} if mode=='new' else set()
        built=time.monotonic()-start
        for i,f in enumerate(group['files']):
            spans=segments(z,f)
            v=score(m,spans)
            overlap=sum(x in seen for x in spans)
            content=dict(source=f,overlap=overlap,arms=ARMS,**v)
            name=f'{i:02d}.json'
            digest=write(out/name,content)
            files.append(dict(source=f,overlap=overlap,cases=name,sha256=digest))
            print(mode,len(files),sum(len(v) for v in spans),flush=True)
    stats=m.stats
    need(stats['spikes']==23552*len(files) and stats['reads']==21504*len(files),'traffic')
    perf=dict(cpu_seconds=time.process_time()-cpu,elapsed=time.monotonic()-start,
              build_seconds=built,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    idx=dict(mode=mode,source=group['sha256'],weights=m.info,compiled=m.receipt,
             pins=PINS,arms=ARMS,files=files,traffic=stats,resources=perf)
    write(out/'INDEX.json',idx)
    return idx


if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
