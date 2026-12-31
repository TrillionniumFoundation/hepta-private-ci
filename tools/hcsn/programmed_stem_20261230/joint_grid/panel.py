"""Fifth fresh registration. No score from this panel may select the routing table."""
from pathlib import Path
import sys,tempfile,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from grid import *
if not __debug__:raise RuntimeError('assertions required')

def theory():
    # Each role uses an integer first term and step, both uniform on -999..999.
    details=[]
    for j in range(7):
        n=1<<j
        half=999 if n==1 else 999//(n-1)
        if j%2:half=min(half,499)
        unif=1-Fraction(2*half+1,1999**2)
        both=1-Fraction(268//grid(j),268)
        tap=1-Fraction(268//(128*(n if j%2 else 1)),999)
        gain=Fraction(3,40)*unif*(1+both)+Fraction(1,20)*tap
        details.append(gain)
    prob=sum(details)/7
    uplift=(200*prob-4)/1070
    return dict(roles=[str(x) for x in details],gain_probability=str(prob),gain=float(prob),
                uplift=str(uplift),improvement=float(uplift))

def finish(agg,gate):
    # Same [0,1] task scale for both arms with an extra four units of headroom.
    assert agg['n']==N and agg['loss']==0
    assert agg['new_wrong']==agg['old_wrong']
    assert agg['new']-agg['old']==200*agg['gain']
    parent=agg['old']+4*N
    candidate=agg['new']
    k=8
    assert sum(Fraction(k**i,math.factorial(i)) for i in range(40))>1200
    bound=isqrt_up(N*k*200**2//2)
    threshold=bound+(N*1070+99)//100
    net=candidate-parent
    ok=gate.choose(parent,candidate,threshold,agg['loss'],0,0,1)
    return dict(parent=parent,candidate=candidate,denominator=N*1070,net=net,
                penalty=bound,lower_numerator=net-bound,alpha_denominator=1200,
                loss=agg['loss'],threshold=threshold,admit=bool(ok))

def probes(binary,child,base,work,folder):
    same=[]
    far=[]
    for j in range(7):
        mul=(1<<j) if j%2 else 1
        mag=64*mul
        if 2*mag<=268:
            same.extend([(j,'both',-1,0,2*mag),(j,'tap',1,0,0)])
        e=math.ceil(269/(2*mag))*2*mag
        assert e>268 and e%grid(j)==0 and e>mag
        far.append((j,'both',-1,0,e))
    x,a=observe(binary,child,same)
    assert x==[2]*10
    y,b=observe(binary,child,far,True)
    z,c=observe(binary,base,far,True)
    assert y==[0]*7 and z==[2]*7
    # Remove the two guards separately in synthesized matrices. These are not candidates.
    versions=[]
    for table in ([0,1,0,0],[0,0,2,0],[0,1,2,1]):
        ctrl=writer(work,folder,table,[1]*7)
        cases=same+[(j,'single',7,3,65) for j in range(7)]+[(j,'tap',7,0,0) for j in range(7)]
        out,stamp=observe(binary,ctrl,cases,True)
        versions.append(dict(table=table,info=ctrl[0],observed=out,checks=stamp))
    return dict(ambiguous=same,paired=a,wrong_outside=far,new=b,old=c,ablations=versions)

def run(work,folder,binary,build,prior=None):
    assert sha(source5())=='dc0d1fcf04e69aa78f41cd970042522bb3970e91926d9f37fdb2799eb9be6add'
    gate=Gate(work,build)
    table=truth(work,build)
    parent=writer(work,folder,table)
    child=writer(work,folder,table,[1]*7)
    assert child[0]['matrix']=='eb0a090be31a20c70efc9761e3ba6ddb2bad5cfff246bc17ec5cb3400ccc6b6b'
    assert parent[0]['matrix']=='4a83501abc243d1b7449cc429a9001b88a5e490542181130ebc536339b4e7280'
    lock=dict(parent=parent[0],child=child[0],formula=theory(),
              files={k:sha((D5/k).read_bytes()) for k in ('route.hepta','wire.py','grid.py','panel.py')})
    assert not (folder/'versions.db').exists()
    log(folder,None,parent[0]['matrix'],'start')
    record(folder/'freeze.json',lock)
    if prior is not None:assert encoded(prior['freeze'])==encoded(lock)
    assert not (folder/'seed').exists()
    seed=os.urandom(32) if prior is None else bytes.fromhex(prior['seed'])
    new(folder/'seed',seed)
    cases=draw(seed)
    a,left=observe(binary,parent,cases)
    b,right=observe(binary,child,cases)
    agg=paired(SOURCE,SOURCE,cases,a,b)
    for case,y,z in zip(cases,a,b):
        if z!=y:assert y==2 and z==answer(target(case[0],case[2],case[3]))!=2
    decision=finish(agg['total'],gate)
    score=dict(freeze=lock,seed=seed.hex(),sample=sha(encoded(cases)),summary=agg,result=decision,receipts=[left,right])
    record(folder/'score.json',score)
    if decision['admit']:log(folder,parent[0]['matrix'],child[0]['matrix'],'adopt '+sha(encoded(score)))
    active=writer(work,folder,table,[1]*7 if decision['admit'] else None)
    assert active[0]['matrix']==current(folder)
    measured,stamp=observe(binary,active,cases[:32])
    assert measured==(b if decision['admit'] else a)[:32]
    if decision['admit']:log(folder,active[0]['matrix'],parent[0]['matrix'],'rollback')
    restored=writer(work,folder,table)
    assert restored[0]['matrix']==current(folder)==parent[0]['matrix']
    extra=probes(binary,child,parent,work,folder)
    report=dict(**score,reopen=stamp,active=active[0]['matrix'],restored=current(folder),controls=extra)
    if prior is not None:assert encoded(report)==encoded(prior)
    record(folder/'complete.json',report)
    return report

if __name__=='__main__':
    w=Path(sys.argv[1]).resolve()
    p=Path(sys.argv[2]).resolve()
    p.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=B.ROOT) as d:
        root=Path(d)
        init(root,w/'rust31')
        (root/'src/main.rs').write_bytes(source5())
        B.cargo(root,'build','--locked','--quiet')
        res=run(w,p,root/'target/debug/neuron-consumer',root,json.loads((D5/'RESULTS.json').read_bytes()))
        print(json.dumps(res,sort_keys=True,indent=1))
