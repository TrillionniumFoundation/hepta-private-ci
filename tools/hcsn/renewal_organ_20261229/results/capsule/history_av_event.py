"""Hand-written two-unit HIA event matching. No media, tracks, labels or individual outputs saved."""
import argparse, hashlib, json, math, os, pathlib, runpy
os.umask(0o077)
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="", GIT_TERMINAL_PROMPT="0")
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent
ASM = """hia-asm.v1 hepta.hia.program.v9 hepta_event
fn pair(x:i64,y:i64,a:i64,b:i64) -> (i64) effects(trap) entry(start)
block start(x:i64,y:i64,a:i64,b:i64)
  v:i64 = int.sub.checked(x,y)
  w:i64 = int.sub.checked(a,b)
  p:i64 = int.add.checked(v,w)
  n:i64 = int.sub.checked(v,w)
  r:i64 = int.mul.checked(p,p)
  s:i64 = int.mul.checked(n,n)
  t:i64 = int.sub.checked(r,s)
  ret(t)
end
"""
# Two affine rows on (visual1, visual2, acoustic1, acoustic2), square, then a signed sum.
WEIGHT = np.array([[1,-1,1,-1],[1,-1,-1,1]],np.int8)
OUT = np.array([1,-1],np.int8)
TESTS = {"match_chance":("match",None),"match_reverse":("match","reverse"),
         "event_chance":("event",None),"event_swap":("event","swap")}


def check(x,msg="event contract"):
    if not x:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(name,seal):
    p = ROOT/name
    check(not p.is_symlink() and sha(p.read_bytes())==seal)
    return runpy.run_path(str(p))


class Hia:
    def __init__(self,path):
        lib = load("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
        self.commit = lib["deps"](path)
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine, execute_program
        self.f = assemble_program(ASM)
        self.engine = _Machine
        self.calls = self.steps = self.public = 0
        self.machine = None
        for row in ((1,0,1,0),(0,1,1,0),(-23,23,23,-23),(23,-23,23,-23),(1,1,0,1)):
            check(self.one(row)==execute_program(self.f,"pair",list(row))["result"])
            self.public += 1

    def one(self,row):
        if self.machine is None or self.machine.steps>=990000:
            if self.machine is not None:
                self.steps += self.machine.steps
            self.machine = self.engine(self.f,1_000_000,4096,None,256)
        self.calls += 1
        return self.machine.invoke(self.machine.functions["pair"],row)[0]

    def contrast(self,v,w,a,b):
        x = np.column_stack([v,w,a,b])
        check(x.dtype==np.int64 and np.abs(x).max()<=23)
        y = ((x@WEIGHT.T)**2)@OUT
        z = np.array([self.one(tuple(row)) for row in x.tolist()])
        check(np.array_equal(y,z))
        check(np.array_equal(y,4*(v-w)*(a-b)))
        return z

    def measure(self,v,w,a,b):
        return float(0.5+0.5*np.sign(self.contrast(v,w,a,b).sum()))

    def receipt(self):
        return dict(compiler=self.commit,program=sha(ASM.encode()),
                    weights=sha(WEIGHT.tobytes()+OUT.tobytes()),calls=self.calls,
                    public=self.public,steps=self.steps+self.machine.steps)


def rank(x):
    # Twice the centered midrank. Constant streams map to zero.
    x = np.asarray(x)
    check(x.ndim==1 and 4<=len(x)<=24 and np.isfinite(x).all())
    u = x[:,None]
    r = ((u>x).sum(1)-(u<x).sum(1)).astype(np.int64)
    check(r.sum()==0 and np.abs(r).max()<len(x))
    return r


def event(h,v,a):
    i,j = np.triu_indices(len(v),1)
    keep = a[i]!=a[j]
    if not keep.any():
        return .5
    delta = h.contrast(v[i],v[j],a[i],a[j])
    return float(.5+.5*np.sign(delta[keep]).mean())


def pair(h,v,w,a,b):
    return dict(match=h.measure(v,w,a,b),reverse=h.measure(v[::-1],w[::-1],a,b),
                event=(event(h,v,a)+event(h,w,b))/2,swap=(event(h,v,b)+event(h,w,a))/2)


def mean(rows):
    return {k:float(np.mean([d[k] for d in rows])) for k in rows[0]}


def aggregate(rows):
    # Preserve only person-level sufficient statistics, pooled across a block.
    check(len(rows)>=4)
    result = dict(n=len(rows),sums={k:math.fsum(r[k] for r in rows) for k in rows[0]},tests={})
    for test,(a,b) in TESTS.items():
        d = np.array([r[a]-(r[b] if b else .5) for r in rows])
        pos,neg = int((d>1e-12).sum()),int((d< -1e-12).sum())
        result["tests"][test] = [pos,neg,len(rows)-pos-neg]
    return result


def public(src,actor,h):
    items = src.collect(actor)
    def prepare(T,central):
        result = []
        for v,a in items:
            result.append((rank(pub["bins"](v,T,central)),rank(pub["bins"](a,T,central))))
        return result
    (v,a),(w,b) = prepare(24,True)
    main = pair(h,v,w,a,b)
    (f,g),(j,k) = prepare(4,True)
    main["coarse"] = h.measure(f,j,g,k)
    (f,g),(j,k) = prepare(24,False)
    main["full"] = h.measure(f,j,g,k)
    main["clock"] = h.measure(v,v,a,b)
    (v1,a1),(v2,a2) = items
    main["duration"] = float(.5+.5*np.sign((len(v1)-len(v2))*(len(a1)-len(a2))))
    return main


def old_readouts(data,h):
    spec,codes,levels,split,groups = data
    feat = old["features"](codes,levels)
    dev = feat[split==1]
    centered = dev-dev.mean(1,keepdims=True)
    X = centered[:,:,:4].reshape(-1,4)
    Y = centered[:,:,4:].mean(2).ravel()
    gram = X.T@X
    alpha = .1*np.trace(gram)/4
    check(alpha>0)
    coef = np.linalg.solve(gram+alpha*np.eye(4),X.T@Y)
    check(np.isfinite(coef).all())
    held = np.flatnonzero(split==2)
    v = feat[held,:,:4]
    a = feat[held,:,4:].mean(2)
    hand = v@np.array([1.,1.,-1.,-1.])
    ridge = v@coef
    actors = [groups[i][0] for i in held]
    phrases = [groups[i][1] for i in held]
    order = sorted(set(actors),key=lambda who:sha(b"phrase-replication-01\0"+who.encode()))
    check(len(order)==16 and len(set(phrases))==12)
    ar = [rank(r) for r in a]
    reports = {}
    for method,signal in (("hand",hand),("dev_ridge",ridge)):
        scores = [rank(r) for r in signal]
        person_rows = []
        total = tied = 0
        for who in order:
            per_class = []
            for label in sorted(set(phrases)):
                active = [i for i in range(len(held)) if actors[i]==who and phrases[i]==label]
                check(5<=len(active)<=16)
                rows = []
                for i,n in enumerate(active):
                    for m in active[:i]:
                        row = pair(h,scores[n],scores[m],ar[n],ar[m])
                        rows.append(row)
                        total += 1
                        tied += int(row["match"]==.5)
                per_class.append(mean(rows))
            person_rows.append(mean(per_class))
        reports[method] = dict(pairs=total,match_ties=tied,
                               invariant_streams=sum(int(not np.any(r)) for r in scores),
                               groups=[aggregate(person_rows[::2]),aggregate(person_rows[1::2])])
    reports["dev_statistics"] = dict(rows=len(dev),ridge=float(alpha),coefficient=coef.tolist())
    return reports


def synthetic(h):
    rng = np.random.default_rng(497108)
    for t in (4,24):
        x = rank(np.arange(t))
        y = rank(np.arange(t)[::-1])
        z = np.zeros_like(x)
        check(h.measure(x,y,x,y)==1. and h.measure(x,y,y,x)==0.)
        check(h.measure(x,x,x,y)==.5 and h.measure(z,z,z,z)==.5)
        check(event(h,x,x)==1 and event(h,x,y)==0 and event(h,z,x)==.5)
        for _ in range(24):
            a,b,c,d = [rank(r) for r in rng.integers(-4,5,size=(4,t))]
            check(np.array_equal(rank(a),rank(3*a+9)))
            check(h.measure(a,b,c,d)+h.measure(a,b,d,c)==1.)
            check(h.measure(a,b,c,d)==h.measure(b,a,d,c))
    class Synthetic:
        def collect(self,actor):
            x = np.linspace(0.,1.,96)
            a = np.repeat(x,16)
            return [(x,a),(x[::-1],a[::-1])]
    test = public(Synthetic(),0,h)
    check(test["match"]==1 and test["reverse"]==0 and test["event"]==1 and test["swap"]==0)
    check(test["duration"]==test["clock"]==.5)
    result = aggregate([test]*5)
    check(all(v==[5,0,0] for v in result["tests"].values()))
    return dict(seed=497108,construction="synthetic",order_and_pair_controls=True,
                tests=sorted(TESTS),synthetic_only=True)


old = load("history_av_legacy.py","0dcf3ea7f897a04eb389fb9879693e01ba25ddb6c0e0fad49c78348af9d27efa")
pub = load("history_av_public.py","e891f7a674d354813ae7ea02ab86b12bbaefa7d3b10075e5f762c6d53ac6cd84")


def write(out,h,report):
    report.update(HIA=h.receipt(),script_sha256=sha(pathlib.Path(__file__).read_bytes()))
    raw = json.dumps(report,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    with out.open("xb") as f:
        f.write(raw)
    print("receipt",out.name,len(raw),sha(raw),flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--mode",choices=["synthetic","old","public"],required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--root",type=pathlib.Path)
    p.add_argument("--emit",action="store_true")
    p.add_argument("--blocks",type=int,nargs="+",default=[0,1,2,3])
    args = p.parse_args()
    for suffix,b in ((".hepta",ASM.encode()),(".i8",WEIGHT.tobytes()+OUT.tobytes())):
        dest = pathlib.Path(__file__).with_suffix(suffix)
        if args.emit:
            check(args.mode=="synthetic")
            with dest.open("xb") as f:
                f.write(b)
        check(dest.read_bytes()==b)
    h = Hia(args.hia_deps)
    out = args.output
    if args.mode in ("synthetic","old"):
        check(not out.is_symlink() and not out.exists())
        report = synthetic(h) if args.mode=="synthetic" else old_readouts(old["read"](args.root),h)
        write(out,h,report)
    else:
        check(sorted(set(args.blocks))==args.blocks and set(args.blocks)<=set(range(4)))
        check(out.is_dir())
        paths = {i:out/("history_av_public_%d.json"%i) for i in args.blocks}
        check(not any(p.exists() or p.is_symlink() for p in paths.values()))
        source = pub["Data"]()
        for block in args.blocks:
            h = Hia(args.hia_deps)
            source.seal = hashlib.sha256()
            before = source.received
            rows = [public(source,k,h) for k in range(5+5*block,10+5*block)]
            report = dict(block=block,summary=aggregate(rows),source=source.receipt(),
                          member_request_bytes=source.received-before,segments=10)
            write(paths[block],h,report)


if __name__=="__main__":
    main()
