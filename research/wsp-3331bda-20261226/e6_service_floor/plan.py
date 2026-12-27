"""Seal causal trees for every threshold used by the registered service levels."""
from theta import *
from decide import Registry,base_targets,trace,replay
LOCK='179f61cd17f56f3f924beeca2dbb2c12eae50cfea256370eeaf574d2cda854b0'
assert digest(DIR/'floors.json')==LOCK
plan=json.loads((DIR/'floors.json').read_bytes())
assert digest(DIR/'theta.py')==plan['code'] and digest(DIR/'PROTOCOL.zh.md')==plan['protocol']
RATES=plan['rates']
GRID=sorted({v['eta'] for v in RATES.values()})
ARMS=('base','greedy','stop','submit')
def pair(e):return ('free'+str(e),'must'+str(e))
def parts(p,bank,counters):
    base=base_targets(p,bank,counters)
    out={k:base[k] for k in ARMS}
    g,rec=graph(p,True)
    counters['states']+=len(g)
    for e in GRID:
        for j,name in enumerate(pair(e)):
            v,t=best(g,e,j==0,True)
            tr=trace(g,rec,[z[0] for z in t])
            if j:assert all(a in (4,5) for path,a,c in tr)
            out[name]=tr
    for tree in set(out.values()):replay(p,tree)
    return out

def prepare(dev,create):
    assert not (dev and create)
    book=load('bank.json')
    bank=Registry(book)
    panels=sample(1081341213 if dev else SEED,2 if dev else 1024)
    report=dict(design=LOCK,code=digest(DIR/'plan.py'),grid=GRID,source={},panels={})
    for f in ('decide.py','exact.py','value.py'):report['source'][f]=digest(HERE/f)
    data={}
    for name,batch in panels.items():
        counters=Counter()
        choices=[parts(p,bank,counters) for p in batch]
        data[name]=batch,choices
        b=raw(choices)
        if create:
            with (DIR/('policies_'+name+'.json')).open('xb') as fp:fp.write(b)
        report['panels'][name]=dict(public=tag(batch),count=len(batch),plans=sha(b),bytes=len(b),stats=counters)
        print(name,report['panels'][name],flush=True)
    bank.verify(book)
    if create:write('seal.json',report)
    if not dev and not create:assert raw(report)==(DIR/'seal.json').read_bytes()
    return data

if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['seal'],['check'])
    prepare(sys.argv[1]=='dev',sys.argv[1]=='seal')
