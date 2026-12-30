"""Audit sealed programs with a path-wise checker using literal mismatch counts.
Optional --source INPUT reproduces every frozen byte and every measured count.
"""
import argparse,json,tempfile
from pathlib import Path
from world import ROOT,check,digest
from teach import generate,load
from compare import score
from policy import posterior,fixed

def literal(words,a,b):
    value=calls=0
    reached=set()
    for x in range(16):
        for lie in range(7):
            mass=b[x] if lie else a[x]
            key=1
            asked=[]
            for k in range(7):
                reached.add(key)
                w=words[key]
                feasible={i:sum((i<=t)!=z for t,z in asked) for i in range(16)}
                feasible={i:v for i,v in feasible.items() if v<=1}
                assert x in feasible
                if len(feasible)==1 or k==6:
                    assert w>>14&1
                    assert (w>>13&1)==(len(feasible)==1)
                    if len(feasible)==1:
                        assert (w>>9&15)==x and (w>>15)==feasible[x]
                        value+=mass
                    calls+=mass*k
                    break
                assert not (w>>13)
                repeated=w>>8&1
                t=(w>>(4*repeated))&15
                assert t<15 and repeated==any(t==j for j,_ in asked)
                z=(x<=t)!=(k+1==lie)
                asked.append((t,z))
                key=2*key+int(z)
    return [value,calls],len(reached)
def verify(source=None):
    check()
    def read(n):return json.loads((ROOT/n).read_bytes())
    manifest=read('MANIFEST.json')
    for n,h in manifest.items():assert digest((ROOT/n).read_bytes())==h,n
    for n,h in read('FREEZE.json').items():assert digest((ROOT/n).read_bytes())==h,n
    from identifiability import run as audit
    from world import pack
    assert pack(audit())==(ROOT/'IDENTIFIABILITY.json').read_bytes()
    banks=read('BANKS.json')
    log=read('LOGS.json')
    priors={'adaptive':fixed()['uniform']}
    controls=fixed()
    examined=0
    for i in range(5):
        p=read('G%d.json'%i)['policies']
        if i==1:controls['pilot']=priors['adaptive']
        assert {k:v['weights'] for k,v in p.items()}=={**controls,**priors}
        m=p['adaptive']
        assert m['words']==load(banks[i])
        for k,policy in p.items():
            cert,_=literal(policy['words'],*policy['weights'])
            if k!='never_repeat':assert cert==policy['certificate']['value']
            examined+=112
        if i<4:priors=posterior(m['words'],m['weights'],log[i])
    print('Literal path checks',examined)
    if source is not None:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            out=Path(tmp)
            generate(source,out)
            score(source,out)
            for v in out.iterdir():assert v.read_bytes()==(ROOT/v.name).read_bytes(),v.name
            print('All generated records exactly matched')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path)
    verify(p.parse_args().source)
