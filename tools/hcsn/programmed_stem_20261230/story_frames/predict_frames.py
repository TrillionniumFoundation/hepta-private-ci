"""Inference-only boundary. Input is an array of unlabelled strings."""
from pathlib import Path
from decimal import Decimal
from collections import Counter
import sys,json,zlib,base64
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'field_decimal')]
import controller as c,semantic,refined,composition as f,old
from controller import h,pack,OPS
from decimal_cell import DecimalCell
ARMS=('parent','early','revised','main','single','no_secondary','no_mask','direct')
def load(s):
    images=json.loads((D/'IMAGES.json').read_bytes())
    result={'parent':old.load_parent(s)}
    for k,v in images.items():
        b=zlib.decompress(base64.b64decode(v['data'],validate=True))
        assert h(b)==v['weight']
        w=np.frombuffer(b,dtype='<f4').reshape(5,11,128)
        result[k],t=c.run(w)
        assert t['weight']==v['weight']
    result['direct']=c.labels(f.finalrule)
    assert np.array_equal(result['final'],result['direct'])
    return result
def execute(cell,cache,p,ids,arm):
    if not p.events or len(p.events)>1 and arm=='single':return [None,p.name,[]]
    log=[]
    v=list(p.values)
    for r,j,a,b in p.events:
        assert 0<=a<len(v) and 0<=b<len(v) and 0<=r<11 and 0<=j<128
        key=j&~32 if arm=='no_mask' else j
        op=OPS[ids[r,key]]
        log.append([r,key,op])
        if op=='stop':return [None,p.name,log]
        x,y=v[a],v[b]
        if op=='div' and Decimal(x)<Decimal(y):x,y=y,x
        item=op,x,y
        if item not in cache:cache[item]=cell.run(op,x,y)
        z=cache[item]
        if z is None or arm=='parent' and '.' in z:return [None,p.name,log]
        if arm not in ('parent','early') and not f.screen(r,key,z):return [None,p.name,log]
        v.append(z)
    return [v[-1],p.name,log]
def infer(texts,cell,s):
    assert all(type(t) is str and len(t)<=20000 for t in texts)
    ids=load(s);rg=old.Roles()
    stats={};out={}
    for name in ARMS:
        cache={};events=[]
        for t in texts:
            if name=='parent':p=old.old(t,rg);key='parent'
            elif name=='early':p=semantic.extract(t);key='first'
            elif name=='revised':p=refined.refine(t);key='revised'
            else:
                p=f.shared(t,rg,name!='no_secondary')
                key='direct' if name=='direct' else 'final'
            events.append(execute(cell,cache,p,ids[key],name))
        stats[name]=dict(count=sum(x[0]!=None for x in events),stream=h(pack(events)),
            distinct_numeric=len(cache),readouts=sum(len(x[2]) for x in events),
            multi=sum(len(x[2])>1 and x[0]!=None for x in events))
        out[name]=events
    assert out['direct']==out['main']
    assert cell.stats()['by_reason']['fault']==0
    return dict(report=dict(arms=stats,size=len(texts),input=h(pack(texts)),native_clock=rg.calls,
             cell=cell.identity,numeric=cell.stats()),events=out)
def emit(data,path):
    b=pack(data)
    with path.open('xb') as t:t.write(b)
    return dict(data['report'],sealed=h(b))
def main(path,deps,checkpoint,s,out):
    with DecimalCell(deps,checkpoint) as cell:
        data=infer(json.loads(path.read_bytes()),cell,s)
        print(json.dumps(emit(data,out),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
