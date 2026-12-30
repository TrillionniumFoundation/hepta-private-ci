"""A programmed streaming control cell. CPU only. No effects."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
import json
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from organ import LEFT,RIGHT,E,differentiate,infer
from pen_cell import PenHead, read_rows
from stem import advance

def check(ok):
    if not ok:
        raise ValueError("stream consistency check failed")


def compile_transitions():
    parent,child,verifier,diag=differentiate()
    plus=infer(LEFT,RIGHT,child,verifier)[0].reshape(10,10)
    # Distil two child operators using only their parent's decisions.
    transition=[E[plus]]
    z=np.arange(10)
    for k in (2,3):
        previous=transition[-1].argmax(-1)
        nxt=plus[previous,z[None,:]]
        weights=E[nxt].copy()
        check(not any(np.shares_memory(t,weights) for t in transition))
        transition.append(weights)
    bank=np.array(transition,dtype=np.int8)
    for k,w in enumerate(bank,1):
        check(np.array_equal(w.argmax(2),(z[:,None]+k*z[None,:])%10))
    check(parent.key==diag['parent'] and child.key==diag['child'])
    return bank,child.key


def loop(bank,words):
    check(words.ndim==2 and words.dtype.kind in 'iu' and words.min()>=0 and words.max()<10)
    state=E[np.zeros(len(words),int)]
    a=np.zeros_like(state)
    b=np.zeros_like(state)
    for i,x in enumerate(words.T):
        # ReLU conjunction, fixed sparse tensor readout, signed one-hot drive.
        joint=np.maximum(0,state[:,:,None]+E[x][:,None,:]-1)
        raw=joint.reshape(-1,100)@bank[2*(i%2)].reshape(100,10)
        b,a=advance(2*raw-1,b,a,2.0)
        state=np.clip(10*(b-.36),0.,1.)
        check(np.array_equal(state,raw) and np.all(state.sum(1)==1))
    return state.argmax(1)


def verify_kernel(bank):
    bb=np.array([0.,0.,1.,1.])
    aa=np.array([0.,1.,0.,1.])
    records={}
    for dt in (1.,2.):
        lo=advance(-np.ones(4),bb,aa,dt)[0]
        hi=advance(np.ones(4),bb,aa,dt)[0]
        records[str(dt)]=dict(inactive_max=float(lo.max()),active_min=float(hi.min()))
        if dt==2:
            check(lo.max()<.36 and hi.min()>.46)
        else:
            check(lo.max()>hi.min())
    # Independent arithmetic controls over 10,000 length-four words.
    all4=np.array(list(product(range(10),repeat=4)))
    check(np.array_equal(loop(bank,all4),all4@np.array([1,3,1,3])%10))
    records['exhaustive_words']=len(all4)
    records['collision']=[[0,0],[7,1]]
    check(np.all(loop(bank,np.array(records['collision']))==0))
    return records


def kbest(w,logits,goal):
    # Two best distinct paths per terminal state, tie-break using digit order.
    paths={0:[(0.,())]}
    for i,z in enumerate(logits):
        out={r:[] for r in range(10)}
        for r,items in paths.items():
            for digit,value in enumerate(z):
                dest=int(w[2*(i%2),r,digit])
                out[dest].extend((s+float(value),xs+(digit,)) for s,xs in items)
        paths={d:sorted(items,key=lambda t:(-t[0],t[1]))[:2] for d,items in out.items()}
    return paths[int(goal)]


def exact_check(w):
    words=np.array(list(product(range(10),repeat=3)))
    target=words@np.array([1,3,1])%10
    rng=np.random.default_rng(20261230)
    for x in [np.zeros((3,10)),rng.integers(-2,3,(3,10)),rng.normal(size=(3,10))]:
        scores=x[np.arange(3),words].sum(1)
        for y in range(10):
            ordered=sorted(((float(s),tuple(t)) for s,t in zip(scores[target==y],words[target==y])),
                           key=lambda p:(-p[0],p[1]))
            check(ordered[:2]==kbest(w,x,y))
    return dict(cases=30,paths_per_case=100,top_k=2)


def recover(w,x,goal):
    original=x.argmax(1)
    # Every single-site substitution is checked against the observed target.
    best=(-np.inf,None)
    for j in range(len(original)):
        for d in range(10):
            alt=original.copy()
            alt[j]=d
            state=0
            for i,a in enumerate(alt):
                state=w[2*(i%2),state,a]
            if state==goal:
                val=x[np.arange(len(x)),alt].sum()
                if val>best[0]:
                    best=(val,alt)
    check(best[1] is not None)
    (top,c),(second,_)=kbest(w,x,goal)
    check(top>=best[0]-1.e-8)
    return best[1],c,top-second


def test(data,weights):
    protocol=sha256((HERE/'PROTOCOL_ZH.md').read_bytes()).hexdigest()
    check(protocol=="bc2b0e8679133ecc4b0462b00671d04c5522c55abf8f2915b5705870e8129378")
    bank,parent=compile_transitions()
    w=bank.argmax(-1)
    h=PenHead.load(weights)
    check(h.digest()==json.loads((HERE.parent/'PEN_LOCK.json').read_text())['heads']['paired']['deployed_research_copy'])
    x,y=read_rows(data,'test')
    p=h.logits(x[:3492]).reshape(291,12,10)
    digits=p.argmax(2)
    # Label-side metadata available ONLY for the explicitly marked control.
    truth=y[:3492].reshape(-1,12)
    issued=truth@np.tile([1,3],6)%10
    generated=loop(bank,digits)
    one,many,delta=zip(*(recover(w,row,target) for row,target in zip(p,issued)))
    one=np.asarray(one)
    many=np.asarray(many)
    check(np.array_equal(loop(bank,one),issued) and np.array_equal(loop(bank,many),issued))
    auto=np.array([kbest(w,row,t)[0][1] for row,t in zip(p,generated)])
    check(np.array_equal(auto,digits))
    before=(digits==truth).all(1)
    def record(values,accept=None):
        if accept is None:
            accept=np.ones(len(values),bool)
        after=(values==truth).all(1)
        return dict(accepted=int(sum(accept)),exact=int(sum(after&accept)),
                    accepted_wrong=int(sum(~after&accept)),correct_symbols=int(((values==truth)&accept[:,None]).sum()),
                    accepted_symbols=int(12*sum(accept)),accepted_changed=int(((values!=digits).any(1)&accept).sum()),
                    repaired=int(sum(~before&after&accept)),damaged=int(sum(before&~after&accept)),
                    correct_rejected=int(sum(after&~accept)),digest=sha256(values.astype("u1").tobytes()).hexdigest())
    return dict(protocol=protocol,parent=parent,operator=verify_kernel(bank),solver=exact_check(w),
                n=291,width=12,known_pen_inputs=True,baseline=record(digits),self_check=record(auto),
                issued_check_only=record(digits,issued==generated),one_edit=record(one),
                best_path=record(many),margin_2=record(many,np.array(delta)>=2.),
                externally_supplied_digits=291,production_effects=0)


if __name__=='__main__':
    if sys.argv[1:]==["weights"]:
        bank,parent=compile_transitions()
        out=dict(parent=parent,shape=list(bank.shape),dtype="int8",
                 bytes_sha256=sha256(bank.tobytes()).hexdigest(),saturating_ramp=[.36,10,0,1],
                 weights=bank.tolist())
        print(json.dumps(out,sort_keys=True,separators=(',',':')))
    else:
        print(json.dumps(test(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,indent=2))
