"""Sixth fresh sample, with an explicit charge for two additional observations."""
from pathlib import Path
import numpy as np
import sys,os,json,tempfile,random,math,struct
from fractions import Fraction
from hashlib import sha256
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from field import Agreement,Gate,writer,write6,sha,project_scores,truth,HEADER,OFFSET,END,new,record
from grid import observe,source5
from execute import B,init,encoded,draw,N,paired
from experiment import log,current
from access import Readers,bundle
if not __debug__:raise RuntimeError('checks required')
V=(1,)+(3,)*7
DENO=1090

def exposures(kind,a,d,h):
    true=(a,d)
    bad=(-a,-d)
    if kind=='upstream':
        return (bad,bad if h>=92 else true,bad if h>=98 else true)
    return (true,bad if 40<=h<66 or 90<=h<97 else true,bad if 66<=h<97 else true)

def adapted(case,raw_pair):
    j,k,a,d,e=case
    return j,'clean' if k=='upstream' else k,*raw_pair,e

def collect(seed,cases,reader):
    out=[]
    tally={}
    inputs=sha256()
    route=sha256()
    r=random.Random(int.from_bytes(seed,'little'))
    for i,case in enumerate(cases,1):
        j,k,a,d,e=case
        raw=exposures(k,a,d,r.randrange(100))
        messages=bundle(i,*raw)
        for item in messages:
            inputs.update(struct.pack('<I',len(item)))
            inputs.update(item)
        result,index,choice=reader.select(i,messages)
        reconstructed=reader.expand(result)
        # Strong elementary control on the very same three inputs.
        direct=next(v for v in raw if raw.count(v)>=2)
        assert reconstructed==direct
        out.append(adapted(case,reconstructed))
        route.update(bytes([index,choice]))
        group=('initial_fault' if k=='upstream' else 'other')+'.'+str(index)
        tally[group]=tally.get(group,0)+1
    return out,dict(tally=tally,payload=inputs.hexdigest(),routes=route.hexdigest(),
                    messages=3*len(out),direct_agreement=len(out))

def test_controls(reader,child,folder,binary):
    raw=((61,-3),(62,-5),(54,0))
    a,b,c=raw
    tests=[(a,b,c),(a,b,b),(b,b,b),(a,a,b),(b,a,a)]
    expected=[None,b,b,a,a]
    for pattern,want in zip(tests,expected):
        pkt=bundle(11,*pattern)
        key,_,_=reader.select(11,pkt)
        assert (reader.expand(key) if key else None)==want
        assert reader.select(12,pkt)[0]==0
    p=bundle(33,a,b,c)
    assert not reader.select(33,(p[0],b'',p[2]))[0]
    first=(p[0],b'',bundle(33,a,b,a)[2])
    assert reader.expand(reader.select(33,first)[0])==a
    original=reader.score
    reader.score=bytes(len(original))
    assert reader.select(33,first)[0]==0
    reader.score=original
    # Include a paired wrong source in every role and keep the failure.
    rows=[]
    for j in range(7):
        fake=((-35,0),)*3
        code,_,_=reader.select(j+1,bundle(j+1,*fake))
        rows.append((j,'clean',*reader.expand(code),0))
    assert observe(binary,child,rows)[0]==[1]*7
    return dict(three_disagree=1,majority_can_be_wrong=2,correct_redundancy=2,
                stale_refused=5,missing_tie=1,missing_but_agreed=1,zero_score_abstains=1,
                common_error_not_fixed=7)

def rule(k,gate):
    assert k['n']==N
    # Each normalized utility is in [0,1]. Paired difference range is conservatively [-1,1].
    assert sum(Fraction(8**i,math.factorial(i)) for i in range(40))>1680
    pen=math.isqrt(2*N*8*DENO**2)
    assert pen**2==2*N*8*DENO**2
    lost=math.isqrt(N*8//2)
    assert lost**2==N*8//2
    cap=15*N//100-lost
    fee=pen+(N*DENO+99)//100
    parent=k['old']+24*N
    child=k['new']
    accept=gate.choose(parent,child,fee,k['loss'],cap,0,1)
    return dict(parent=parent,child=child,net=child-parent,denominator=N*DENO,allowance=fee,
                lower=child-parent-pen,risk_upper_count=k['loss']+lost,cap=cap,
                alpha_denominator=1680,admit=bool(accept))

def run(work,folder,build,pft,binary,replay=None):
    gate=Gate(work,build)
    H=Agreement(work,build)
    table=truth(work,build)
    parent=writer(work,folder,table,[1]*7)
    child,w,page=write6(work,folder,table,project_scores(pft))
    assert child[0]['matrix']=='0d12fc9bf0db701aa6bc5fbe2fe70e5b167c0f33ca75ee76ad2d4ce09da5d61c'
    assert child[0]['f32_norm']<0.10 and child[0]['scalars']<=520000
    assert struct.unpack('<4sHH',np.packbits(page[OFFSET:OFFSET+HEADER.size*8],bitorder='little').tobytes())==(b'AGR1',999,1999)
    reader=Readers(page,H,w)
    lock=dict(before=parent[0]['matrix'],after=child[0],hia=H.pins,
              native=sha(source5()),files={name:sha((D/name).read_bytes()) for name in
                          ('trial.py','decision.hepta','field.py','access.py')})
    assert not (folder/'versions.db').exists()
    log(folder,None,lock['before'],'start')
    record(folder/'freeze.json',lock)
    if replay is not None:assert encoded(lock)==encoded(replay['freeze'])
    assert not (folder/'seed').exists()
    seed=os.urandom(64) if replay is None else bytes.fromhex(replay['seed'])
    new(folder/'seed',seed)
    cases=draw(seed[:32])
    submitted,report=collect(seed[32:],cases,reader)
    left,l=observe(binary,parent,cases)
    right,r=observe(binary,child,submitted)
    metrics=paired(V,V,cases,left,right)
    limits=rule(metrics['total'],gate)
    results=dict(freeze=lock,seed=seed.hex(),cases=sha(encoded(cases)),submission=sha(encoded(submitted)),
                 receipts=[l,r],summary=metrics,statistic=limits,readers=report)
    record(folder/'score.json',results)
    if limits['admit']:
        log(folder,lock['before'],child[0]['matrix'],'switch '+sha(encoded(results)))
        after,w2,v=write6(work,folder,table,project_scores(pft))
        active,_=collect(seed[32:],cases[:32],Readers(v,H,w2))
        expect=right
    else:
        after=writer(work,folder,table,[1]*7)
        active=cases[:32]
        expect=left
    assert current(folder)==after[0]['matrix']
    observed,stamp=observe(binary,after,active)
    assert observed==expect[:32]
    if limits['admit']:log(folder,current(folder),lock['before'],'rollback')
    assert current(folder)==writer(work,folder,table,[1]*7)[0]['matrix']
    controls=test_controls(reader,child,folder,binary)
    report=dict(**results,reopened=stamp,controls=controls,restored=current(folder))
    if replay is not None:assert encoded(report)==encoded(replay)
    record(folder/'complete.json',report)
    return report

if __name__=='__main__':
    work,folder,pft=[Path(x).resolve() for x in sys.argv[1:]]
    folder.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=B.ROOT) as d:
        root=Path(d)
        init(root,work/'rust31')
        (root/'src/main.rs').write_bytes(source5())
        B.cargo(root,'build','--locked','--quiet')
        report=run(work,folder,root,pft,root/'target/debug/neuron-consumer',json.loads((D/'RESULTS.json').read_bytes()))
        print(json.dumps(report,sort_keys=True,indent=1))
