"""Pinned public design law. No planner or held-out panel import."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
from math import gcd

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
if not __debug__:
    raise RuntimeError('run without -O')
ROOT=Path(__file__).resolve().parent
REF='research/wsp-3331bda-20261226/e6_terminal_dp'
SRC='research/wsp_continuation_20261226_e044/safe_action_margin_v6'
MODEL='research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz'
PARENT='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
PUBLIC={
    'worlds.py':'12f219fd3ede5261756eb2fac4ab3b9601362e5000c7bd0ae2aa1425dfc9203d',
    'context.py':'eff8fc8d4cb983fc91b7d9c4831b5a98f0f6d23e4c1b39538625ed973d2e8d2f',
    'checkpoint_edit.py':'c619d468b039f6e2717a570d661828729a8a18e0c2f2a9b4464693c9ef699a66',
    'source/joint_deploy.py':'c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26',
    'source/joint_task.py':'51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5',
    'source/legacy_task.py':'d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06',
    'source/planning.py':'2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687',
}
DESIGN={
    'PROTOCOL.zh.md':'e6075952965aa148f3cbc08ced69273150ff33a1be4351c8fd022b96903ec2af',
    'exact.py':'231cdd9aeba8a6769ad8457c281adbcd1d25767b737270a16eee27424f1f3d8b',
    'design.json':'098ab43462b4ab9329d86a1c52fe7ca17e7b348003760801a466d551cc88c87f',
    'decide.py':'04a3263fc84b08b5fe5332ad8f052b236279bdab9afc9db4774d1772f031059a',
    'sealed.json':'3a6d1d22fabb1c8147f04db29a51f92ab4595da1bc75d55ebf1afbc7b541f77d'
}
S=1<<24
B=1<<96


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return (json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()


def checked(p,pin):
    b=p.read_bytes()
    assert sha(b)==pin,p.name
    return b


def scenarios(repo):
    public=repo/SRC
    design=repo/REF
    for name,pin in PUBLIC.items():
        checked(public/name,pin)
    raw={n:checked(design/n,p) for n,p in DESIGN.items()}
    cfg=json.loads(raw['design.json'])
    witness=json.loads(raw['sealed.json'])
    assert cfg['source']==DESIGN['exact.py'] and cfg['protocol']==DESIGN['PROTOCOL.zh.md']
    assert witness['code']==DESIGN['decide.py'] and witness['design']==DESIGN['design.json']
    assert cfg['n']==128 and cfg['unit']==S and cfg['seed']==407173543 and not cfg['dev']
    sys.path.insert(0,str(public))
    import context,checkpoint_edit
    import numpy as np
    assert Path(context.__file__).resolve()==public/'context.py'
    assert Path(checkpoint_edit.__file__).resolve()==public/'checkpoint_edit.py'
    model=checkpoint_edit.decode(checked(repo/MODEL,PARENT))
    del model['nominal_raw']
    ctx,_,own,_=context.load_model_context(model)
    # Extract only the public population definition and sampler.
    nodes=[]
    for item in ast.parse((public/'worlds.py').read_bytes()).body:
        if isinstance(item,ast.Assign) and isinstance(item.targets[0],ast.Name) and item.targets[0].id=='DOMAIN':
            nodes.append(item)
        if isinstance(item,ast.FunctionDef) and item.name=='sample':
            nodes.append(item)
    assert len(nodes)==2
    env={'np':np}
    exec(compile(ast.Module(nodes,[]),'design_sample','exec'),env)
    plain=env['sample'](407173543,64,'static')
    stress=[dict(w,read_price=[price*1.5 for price in w['read_price']],read_delay=[2]*6,
                 latency_price=.03,repair_price=.1,failure_probability=.4) for w in plain]
    assert sha(canonical(plain+stress))==cfg['panels']
    return cfg,ctx,own,model['confusion'],plain+stress


def lift(v):
    n,d=float(v).as_integer_ratio()
    assert B%d==0
    return n*(B//d)


def rounded(x):
    a,b=divmod(x*S,B)
    return a+int(2*b>B or (2*b==B and a&1))


def lattice(weights,d):
    qr=[divmod(w*S,d) for w in weights]
    short=S-sum(a for a,b in qr)
    assert 0<=short<len(weights)
    chosen=set(sorted(range(len(qr)),key=lambda j:(-qr[j][1],j))[:short])
    out=tuple(v[0]+int(i in chosen) for i,v in enumerate(qr))
    assert sum(out)==S and all(abs(a*S-b*d)<d for a,b in zip(weights,out))
    return out


def forest(ctx,own,confusion,worlds):
    grids=[]
    originals=[]
    roots=[]
    zeros=triple=0
    for w in worlds:
        law=ctx.Oracle(w,own,confusion)
        offset=len(grids)
        roots.append(offset)
        queue=[ctx.initial(w)]
        for current in queue:
            tick=current['tick']
            fee=lift(current['charges'])
            p=lift(law.posterior(current))
            assert 0<=p<=B and 0<=fee<=2*B
            actions=ctx.legal(w,current)
            assert actions[0] and actions[4] and actions[5]
            exact=[]
            proxy=[]
            for a in (3,2,1):
                if not actions[a]:
                    continue
                due=ctx.due_request(w,current,a)
                if due is None:
                    outcomes=[None]
                    v=(1,)
                else:
                    assert due==tick+1
                    pred=law.belief(current) @ law.transitions[tick] @ law.emissions[due-1]
                    failure=w['failure_probability']
                    v=(lift(failure),lift((1-failure)*pred[0]),lift((1-failure)*pred[1]))
                    assert abs(sum(v)-B)*10**11<B and min(v)>=0
                    common=gcd(*v)
                    v=tuple(u//common for u in v)
                    outcomes=[dict(observation_tick=due,failure=True),
                              dict(observation_tick=due,observation=0),
                              dict(observation_tick=due,observation=1)]
                    zeros+=v.count(0)
                    triple+=1
                d=sum(v)
                q=lattice(v,d)
                kids=[]
                for delivery in outcomes:
                    child=ctx.successor(w,current,a,delivery)
                    assert child['tick']==tick+1
                    kids.append(offset+len(queue))
                    queue.append(child)
                exact.append((a,d,tuple(zip(v,kids,strict=True))))
                proxy.append((a,S,tuple(zip(q,kids,strict=True))))
            originals.append((tick,fee,p,tuple(exact)))
            grids.append((tick,rounded(fee),rounded(p),tuple(proxy)))
    assert len(grids)==len(originals) and len(roots)==len(worlds)
    assert all(rows[j][0]==h+1 and j>i for rows in (grids,originals)
               for i,(h,_,_,edges) in enumerate(rows) for _,_,kids in edges for _,j in kids)
    return grids,originals,roots,dict(zero_mass_edges=zeros,delivery_transitions=triple)


def build(repo):
    cfg,*args=scenarios(Path(repo).resolve())
    q,r,roots,counts=forest(*args)
    assert len(q)==cfg['states']
    return cfg,q,r,roots,counts
