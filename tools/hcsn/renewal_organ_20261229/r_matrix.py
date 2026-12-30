"""Answer one shuffled English question against four fixed matrices. No per-item context."""
from pathlib import Path
import sys,json,time
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_event_features import proposals
import mq_runner as r
from mq_runner import file,hia,check,mem,english
import mq_synapse as sn
import mq_synapse_load as loader
import numpy as np
BANK=(100,1000,3000,6334)
def read(p,sha):
    check(file(p)==sha,'input receipt')
    return json.loads(p.read_bytes())
def scores(masks,wire):
    a=np.array(sorted(masks),dtype=np.int32)
    z=sn.seq(a)
    width=1024
    D=loader.decode(wire,width)
    x=z*np.float32(4)
    x=x/np.sqrt((x*x).sum(-1,keepdims=True)/width+np.float32(1e-6))
    pre=x@D['drive.weight'][:,:32].T+D['drive.bias']
    check((x@D['gate.weight'][:,:32].T+D['gate.bias']>100).all(),'active')
    b=t=np.full((len(z),41),.5,dtype='f4')
    for j in range(5):b,t=sn.step(b,t,pre[:,j])
    out=(6*(b-.375)@D['output'])*np.float32(24**-.5)
    target=sn.ideal(a)
    check(np.array_equal(np.rint(out),target),'integer')
    return dict(zip(map(tuple,a),map(int,np.rint(out)),strict=True)),float(abs(out-target).max())

class Cache:
    def __init__(self,db):
        self.db=db
        self.values={}
    def get(self,k):
        check(self.db is not None,'disabled')
        if k not in self.values:self.values[k]=self.db.get(k)
        return self.values[k]
    def drop(self):
        self.db=None;self.values.clear()
def install(table,parent,bank,labels,names):
    d={('Q'+str(x),'P'+str(k)):'Q'+str(y) for x,k,y in bank}
    check(len(d)==len(bank),'unique')
    cell=mem.Cell(parent)
    for k,v in d.items():cell.assign(k,v)
    checks=dict(direct=len(d),neighbors=cell.verify(),pages=len(cell.pages),child=cell.fingerprint(),
        new_keys=len(d.keys()-table.keys()))
    r.verify_order(parent,d,cell)
    # Read the full prior graph before exposing the child to a question.
    current=Cache(cell)
    for k,v in table.items():check(current.get(k)==d.get(k,mem.single(v)),'old keys')
    checks['unchanged_keys']=len(table.keys()-d.keys())
    alias=names.copy()
    for k,v in labels.items():
        if 'Q'+k not in alias and len(v)==1:alias['Q'+k]=v[0]
    checks['new_names']=len(alias)-len(names)
    return current,alias,checks
def agree(values):
    return mem.single(set(values))
def solve(pool,score,p,c,names,old):
    # The question has no source tag, source index, split, hop count, or candidate edit bank.
    top=max((score[b] for k,b in pool),default=0)
    chosen=[task for task,b in pool if score[b]==top]
    ret={}
    for name,mode in (('parent','parent'),('terminal','terminal'),('primary','full')):
        ret[name]=agree(r.walk(task,p,c,mode)[0] for task in chosen)
    ret['strict']=ret['primary'] if len(chosen)==1 else None
    ret['no_lex']=agree(r.walk(task,p,c,'full')[0] for task,b in pool)
    return {k:[x,(old if k=='parent' else names).get(x)] for k,x in ret.items()}
def blocks(bundle,wire,output,pin):
    start=time.monotonic()
    check(file(wire)=='e9cbc81fd3b4a6f0643d4648ee56c716a738dad7efe70474b72e13fb85c8028d','role')
    check(file(english.__file__)=='16deb7d43a6957e3b1cd1060d98ac07d1e3ae7b560d8a7e9ae2027ab5bfc0f36','parser')
    output.mkdir(mode=0o700)
    sealed=read(bundle/'owner.json',pin)
    receipt=sealed['blobs']
    triples,labels=read(bundle/'base.json',receipt['base'])
    names={'Q'+k:v for k,v in labels.items()}
    table={('Q'+str(x),'P'+str(k)):{'Q'+str(y)} for x,k,y in triples}
    check(len(table)==len(triples)==9114,'facts')
    engine=hia.CarryNative()
    parent=mem.Parent(table,engine)
    cached=Cache(parent)
    check(all(cached.get(k)==mem.single(v) for k,v in table.items()),'parent')
    parser=english.Parser({u:{x} for u,x in names.items()},table,cached)
    asked=read(bundle/'queries.json',receipt['queries'])
    requests=[[(key,tuple(seq)) for key,seq in proposals(q,parser)] for q in asked]
    check(len(requests)==27513,'questions')
    masks={b for req in requests for key,b in req}
    ranks,peak=scores(masks,wire)
    stats=dict(version=pin,base=parent.start,mask_count=len(ranks),peak=peak,n=len(requests),
        empty=sum(not p for p in requests),seconds_to_roles=time.monotonic()-start,
        engine=hia.ELF,wire=file(wire),universe={},program=file(__file__),
        scripts={p.name:file(p) for p in Path(__file__).resolve().parent.glob('*.py')})
    for k in BANK:
        t=time.monotonic()
        bank,profile=read(bundle/(str(k)+'.json'),receipt[str(k)])
        current,alias,checks=install(table,parent,bank,profile,names)
        del bank,profile
        path=output/(str(k)+'.jsonl')
        with path.open('x') as f:
            for pool in requests:
                result=solve(pool,ranks,cached,current,alias,names)
                f.write(json.dumps(result,separators=(',',':'),sort_keys=True)+'\n')
        plain=current.db
        current.drop();plain.close()
        for obj in (current,plain):
            try:obj.get(next(iter(table)))
            except ValueError:pass
            else:raise ValueError('read after close')
        check(parent.fingerprint()==parent.start,'parent')
        checks.update(predictions=file(path),revoked=True,seconds=time.monotonic()-t)
        stats['universe'][str(k)]=checks
    stats.update(hia_calls=engine.calls,seconds=time.monotonic()-start,gpu=False)
    out=output/'seal.json'
    with out.open('x') as f:json.dump(stats,f,sort_keys=True)
    return dict(pin=file(out),capture=stats)
if __name__=='__main__':
    print(json.dumps(blocks(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=1))
