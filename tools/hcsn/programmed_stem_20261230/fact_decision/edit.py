"""Compile fixed path checks into the physical 16-by-128 two-event HCSN policy head."""
import sys,json,hashlib,tempfile,base64,zlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'policy_head_v9'))
from runtime import Native,Store,Bank,WORDS16
from proof import reference,physical_score,physical,factors,events,request
from replay import payload,raw
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def sha(b):return hashlib.sha256(b).hexdigest()
def save(f,b):
    if f.exists():assert f.read_bytes()==b
    else:
        with f.open('xb') as w:w.write(b)
def policy(i,j):
    cover,link,chain,sole=[bool(i&(1<<q)) for q in range(4)]
    demand,loose,span,near,outer,strong,one=[bool(j&(1<<q)) for q in range(7)]
    # Decisions are written without labels. The direct policies serve as the non-neural controls.
    base=cover and demand and near and (outer or span or chain)
    return dict(agree=True,cover=cover,link=link,chain=chain,sole=sole,demand=demand,span=span,
                outer=outer,anchor=one,typed=cover and demand,readable=cover and span,
                either=cover and (span or outer),main=base,strict=base and (strong or outer) and one,
                relax=cover and loose and near and (outer or strong or chain),
                composed=cover and demand and span and outer,
                joined=link and demand and near,linked=link and loose,through=chain and demand,
                language=demand and near and (outer or span),front=cover and outer and one)
def targets():
    return {k:tuple(sum(int(policy(i,j)[k])<<i for i in range(16)) for j in range(128))
            for k in policy(0,0)}
def infer(head):
    w=np.frombuffer(head.raw,'<f4').reshape(16,128)
    values=physical_score(factors(2048,30,16),w)
    assert values.dtype==np.float32 and np.isfinite(values).all() and np.min(abs(values))>.94
    return values>0
def manufacture(deps):
    with tempfile.TemporaryDirectory() as tmp:
        native=Native(deps,Path(tmp))
        parent=reference(WORDS16)
        store=Store(native,parent,parent)
        base=store.snapshot(0)
        other=store.snapshot(1)
        assert native.read(base)==WORDS16
        heads={}
        for name,want in targets().items():
            pre=store.snapshot(0)
            assert pre.raw==parent
            if name=='agree':edited=pre
            else:
                delta=tuple(old^new for old,new in zip(WORDS16,want))
                tx=store.edit(0,pre,delta,sum(x.bit_count() for x in delta))
                edited=tx.current
            assert edited.raw==reference(want) and native.read(edited)==want
            physical(edited,want,True)
            heads[name]=payload(edited.raw)|dict(price=sum(16-x.bit_count() for x in want),
                    changed_bytes=sum(a!=b for a,b in zip(parent,edited.raw)),serial=edited.serial)
            if name!='agree':
                undo=store.undo(0,edited,tx)
                assert undo.current.raw==parent and undo.current.serial==edited.serial+1
            assert store.snapshot(1)==other
        return dict(build=native.receipt,heads=heads,restored=sha(store.snapshot(0).raw),
                    final_serial=store.snapshot(0).serial)
def evaluate(weights,x):
    # No path table, target facts, semantic rules, or class labels are consumed by the physical reader.
    heads={k:Bank(0,v['serial'],raw(v)) for k,v in weights['heads'].items()}
    tables={k:infer(v) for k,v in heads.items()}
    observed={tuple(t) for t in x if t is not None}
    assert all(len(t)==2 and all(type(v)==int for v in t) and 0<=t[0]<16 and 0<=t[1]<128 for t in observed)
    u,q=events(16)
    # Independent physical inference on every occupied address, including both events.
    w=np.frombuffer(heads['main'].raw,'<f4').reshape(16,128)
    primary={(i,j):bool(request(2048,30,16,w,u[i],q[j])>0) for i,j in sorted(observed)}
    assert all(primary[t]==tables['main'][t] for t in observed)
    answers={k:[0 if t is None else int((primary if k=='main' else tb)[tuple(t)]) for t in x] for k,tb in tables.items()}
    # Retrospective rule equivalence, after all neural outputs exist.
    for i in range(16):
        for j in range(128):
            for k,v in policy(i,j).items():assert bool(tables[k][i,j])==v
    return answers
def run(deps,src,out):
    out.mkdir(exist_ok=True)
    w=manufacture(deps)
    save(out/'WEIGHTS.json',pack(w))
    report={}
    for f in sorted(src.glob('*_input.json')):
        tag=f.name[:-11]
        b=f.read_bytes()
        x=json.loads(b)
        y=pack(evaluate(w,x))
        report[tag]=dict(inputs=sha(b),outputs=sha(y),size=len(x),eligible=sum(t is not None for t in x),
                        used=len({tuple(t) for t in x if t is not None}))
        save(out/(tag+'_decisions.json'),y)
    assert report
    print(pack(dict(weights=sha(pack(w)),reports=report)).decode(),end='')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*[Path(z).resolve() for z in sys.argv[1:]])
