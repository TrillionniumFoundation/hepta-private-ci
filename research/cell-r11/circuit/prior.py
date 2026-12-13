"""Compare with the actual old expert bank, including its best historical policy."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"cell-r10/recursion/route"))
from router import *
import json,gzip

def historic_rows(name):
    data=json.loads(gzip.decompress(Path(name+'.json.gz').read_bytes()))
    x=[]; y=[]; count=[]
    for group,who,windows in data:
        for n,h,_,_ in windows:
            z=np.frombuffer(bytes.fromhex(h),dtype=np.uint8)
            ok=((z[:,None]>>np.arange(6))&1)==(z[:,None]>>7)
            x.append(ok[:n].mean(0))
            y.append(ok[n:].mean(0))
            count.append(n)
    x,y,n=map(np.array,(x,y,count))
    old=historic()
    arms,chain=base_actions(x,n)
    out=[]
    for i,(_,sid,_) in enumerate(data):
        sl=slice(6*i,6*(i+1))
        vals,_=evaluate(x[sl],n[sl],arms[sl],chain[sl],y[sl],old)
        for j,v in enumerate(vals):
            out.append([sid,j+1,*[p@y[6*i+j]for p in v.values()]])
    if name=='route':
        raw=read(ROUTE/'policy.csv.gz')
        assert np.max(np.abs(np.array([float(r['accuracy']) for r in raw]).reshape(len(v),-1).T-np.array([a[2:] for a in out])))<1e-12
    save(Path(name+'.prior.csv'),['series','window',*v],out)
if __name__=='__main__':
    for name in sys.argv[1:]:
        historic_rows(name)
        print('ok',name,flush=True)
