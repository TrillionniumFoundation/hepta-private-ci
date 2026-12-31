"""Construct a single bounded-score, two-feature grammar readout.
Uses public grammar constants only. No acquired data, labels or old logits.
"""
import argparse, hashlib, json, os, pathlib, runpy

os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
SCALE = 65536
LOW,HIGH = -32768,32767
ASM = """hia-asm.v1 hepta.hia.program.v9 hcsn_parabola_readout
fn adjust(raw:i64,state:i64,a:i64,b:i64,c:i64) -> (i64) effects(trap) entry(start)
block start(raw:i64,state:i64,a:i64,b:i64,c:i64)
  factor:i64 = const() {"value":65536}
  m:i64 = int.mul.checked(a,state)
  n:i64 = int.add.checked(m,b)
  u:i64 = int.mul.checked(n,state)
  v:i64 = int.add.checked(u,c)
  cost:i64 = int.mul.checked(v,factor)
  out:i64 = int.sub.checked(raw,cost)
  ret(out)
end
"""


def check(x):
    if not x:
        raise ValueError("route verification")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source():
    p = ROOT/"history_trimodal_stream.py"
    check(sha(p.read_bytes())=="3ed86187a73bde47d8e82403c7c889ed8e9e2d51b195723ed9329243a791969c")
    return runpy.run_path(str(p))


def weights(T):
    menus,ids = np.unique(T!=-2,axis=0,return_inverse=True)
    ids = ids.reshape(-1)
    check(menus.shape==(46,90))
    # Each token belongs to at most two different menus.
    pairs = [set(np.flatnonzero(col).tolist()) for col in menus.T if col.sum()==2]
    check(len(pairs)==2 and len(pairs[0]&pairs[1])==1 and max(menus.sum(0))==2)
    center, = pairs[0]&pairs[1]
    left, = pairs[0]-{center}
    right, = pairs[1]-{center}
    order = sorted(set(range(len(menus)))-{center,left,right})
    order[21:21] = [left,center,right]
    u = np.argsort(order)-22
    C = []
    for col in menus.T:
        roots = sorted(u[col].tolist())
        if not roots:
            C.append((0,0,1))
        else:
            a,b = roots[0],roots[-1]
            check(b-a<=1)
            C.append((1,-a-b,a*b))
    return u[ids].astype(np.int8),np.array(C,dtype="<i2")


def penalty(q,C):
    q = np.asarray(q,dtype=np.int64).reshape(-1)
    return np.stack([q*q,q,np.ones_like(q)],axis=1)@C.astype(np.int64).T


def readout(raw,q,C):
    check(raw.dtype==np.int64 and raw.shape[-1]==90 and LOW<=raw.min() and raw.max()<=HIGH)
    check(-22<=q<=23)
    return raw-SCALE*penalty([q],C)[0]


def hia(z,path,q,C,P):
    commit = z["load"]("history_rls_q23_hia.py",z["HIA_DEPS"])["deps"](path)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import _Machine, execute_program
    program = assemble_program(ASM)
    machine = _Machine(program,1_000_000,4096,None,256)
    calls = public = 0
    for i,s in enumerate(q.tolist()):
        for j,abc in enumerate(C.tolist()):
            for bound in (LOW,HIGH):
                args = (bound,s,*abc)
                result = machine.invoke(machine.functions["adjust"],args)[0]
                check(result==bound-SCALE*int(P[i,j]))
                calls += 1
                if i in (0,33,34,96) and j in (0,1,57,79,89):
                    check(execute_program(program,"adjust",list(args))["result"]==result)
                    public += 1
    return dict(commit=commit,calls=calls,steps=machine.steps,public=public,
                program_sha256=sha(ASM.encode()))


def challenge(T,q,C,P):
    allowed = T!=-2
    check(P.shape==allowed.shape and np.array_equal(P==0,allowed))
    check(P.min()==0 and P.max()<=2025 and int(P[~allowed].min())==1)
    check(int(P.max())*SCALE-LOW<=2**31)
    rng = np.random.default_rng(894123)
    sweep = np.full((90,90),LOW,np.int64)
    np.fill_diagonal(sweep,HIGH)
    tests = ties = 0
    margin = 2**31
    for k,s in enumerate(q.tolist()):
        ok = allowed[k]
        worst = np.where(ok,LOW,HIGH)
        random = rng.integers(LOW,HIGH+1,size=(64,90))
        raw = np.vstack([worst,sweep,random,np.zeros(90,np.int64)])
        out = readout(raw,s,C)
        legal = np.flatnonzero(ok)
        check(np.array_equal(out[:,ok],raw[:,ok]))
        delta = out[:,ok].min(1)-out[:,~ok].max(1)
        check((delta>0).all())
        margin = min(margin,int(delta.min()))
        masked = legal[raw[:,ok].argmax(1)]
        check(np.array_equal(out.argmax(1),masked))
        tests += len(raw)
        ties += int(((raw[:,ok]==raw[:,ok].max(1,keepdims=True)).sum(1)>1).sum())
    rejected = 0
    for value in (LOW-1,HIGH+1):
        try:
            readout(np.full(90,value,dtype=np.int64),0,C)
        except ValueError:
            rejected += 1
    check(rejected==2)
    # Tightness: decrease the scale by one or raise the score span by one.
    check(HIGH-(SCALE-1)==LOW and HIGH+1-SCALE==LOW)
    return dict(cells=int(P.size),legal=int(allowed.sum()),max_penalty=int(P.max()),
                trials=tests,ties=ties,min_gap=margin,range_rejections=rejected,
                smaller_scale_may_tie=True,seed=894123)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",required=True,type=pathlib.Path)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    z = source()
    T = z["grammar"]()
    q,C = weights(T)
    P = penalty(q,C)
    stats = challenge(T,q,C,P)
    info = hia(z,args.hia_deps,q,C,P)
    static = {".i16":C.tobytes(),".i8":q.tobytes(),".hepta":ASM.encode()}
    report = dict(hia=info,verification=stats,roots=[int(q.min()),int(q.max())],
                  score_domain=[LOW,HIGH],scale=SCALE,coefficients=int(C.size),
                  max_abs_coefficient=int(np.abs(C).max()),routes=len(q),
                  artifacts={k:dict(bytes=len(b),sha256=sha(b)) for k,b in static.items()})
    text = json.dumps(report,sort_keys=True,separators=(",",":")).encode()+b"\n"
    static[".json"] = text
    for suffix,b in static.items():
        dest = pathlib.Path(__file__).with_suffix(suffix)
        if args.check:
            check(dest.read_bytes()==b)
        else:
            with dest.open("xb") as f:
                f.write(b)
    print(text.decode())


if __name__=="__main__":
    main()
