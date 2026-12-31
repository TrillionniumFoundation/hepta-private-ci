"""Synthetic invariance proof and two analytical alternatives. No data acquisition."""
import argparse, hashlib, json, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
PROGRAM = """hia-asm.v1 hepta.hia.program.v9 hcsn_phrase_projection
fn coeff(choice:i64,r:i64,c:i64,m:i64,n:i64) -> (i64) effects(trap) entry(start)
block start(choice:i64,r:i64,c:i64,m:i64,n:i64)
  zero:i64 = const() {"value":0}
  one:i64 = const() {"value":1}
  count:i64 = const() {"value":12}
  scale:i64 = const() {"value":840}
  sum:i64 = const() {"value":79}
  squares:i64 = const() {"value":541}
  det:i64 = const() {"value":251}
  other:i64 = int.add.checked(r,count)
  pos:bool = compare.eq(r,c)
  neg:bool = compare.eq(other,c)
  diag:bool = bool.or(pos,neg)
  d:i64 = select(diag,count,zero)
  common:i64 = int.sub.checked(d,one)
  e:i64 = select(diag,det,zero)
  t:i64 = int.sub.checked(e,squares)
  mn:i64 = int.add.checked(m,n)
  a:i64 = int.mul.checked(sum,mn)
  u:i64 = int.add.checked(t,a)
  prod:i64 = int.mul.checked(m,n)
  b:i64 = int.mul.checked(count,prod)
  span:i64 = int.sub.checked(u,b)
  single:bool = compare.eq(choice,zero)
  z:i64 = select(single,common,span)
  k:i64 = int.div.checked(scale,m)
  val:i64 = int.mul.checked(k,z)
  opp:i64 = int.sub.checked(zero,val)
  positive:bool = compare.lt(c,count)
  out:i64 = select(positive,val,opp)
  ret(out)
end
"""


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(x):
    if not x:
        raise ValueError("projection")


def build(path):
    f = ROOT/"history_phrase_readout.py"
    check(sha(f.read_bytes())=="55d7b60827fa047bd0802e9fe5d9c069a8a7f74d2adfeccc551b02989bdf4bde")
    src = runpy.run_path(str(f))
    m = src["length"]
    check(int(m.sum())==79 and int(m@m)==541)
    old = (ROOT/"history_phrase_readout.i16").read_bytes()
    check(sha(old)=="cb2b9573ceaedc760d9d3241798ec396c6f665b0bfc688913399d33f28f9581e")
    W = np.frombuffer(old,"<i2").astype(np.int64).reshape(12,24)
    stage = src["step"]
    commit = stage["load"]("history_rls_q23_hia.py",stage["HIA_DEPS"])["deps"](path)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import _Machine, execute_program
    p = assemble_program(PROGRAM)
    vm = _Machine(p,1_000_000,4096,None,256)
    J = np.ones((12,12),np.int64)
    I = np.eye(12,dtype=np.int64)
    U = np.column_stack([np.ones(12,np.int64),m])
    adj = np.array([[541,-79],[-79,12]],np.int64)
    check(np.array_equal(U.T@U@adj,251*np.eye(2,dtype=np.int64)))
    projectors = [12*I-J,251*I-U@adj@U.T]
    direct = np.zeros((2,12,24),np.int64)
    calls = public = 0
    for k,P in enumerate(projectors):
        den = [12,251][k]
        check(np.array_equal(P@P,den*P) and np.array_equal(P,P.T))
        check(np.trace(P)==den*(11-k) and not np.any(P@U[:,:k+1]))
        for i in range(12):
            for j in range(24):
                args = (k,i,j,int(m[i]),int(m[j%12]))
                val = vm.invoke(vm.functions["coeff"],args)[0]
                calls += 1
                direct[k,i,j] = val
                if j in (i,(i+1)%12,i+12):
                    check(execute_program(p,"coeff",list(args))["result"]==val)
                    public += 1
        check(np.array_equal(direct[k],W[:,:12]@np.hstack([P,-P])))
    check(np.abs(direct).max()<2**31)
    return W,direct,m,dict(compiler=commit,calls=calls,public=public,steps=vm.steps,
                           program_sha256=sha(PROGRAM.encode()))


def proof(W,D,m):
    C = np.full(12,-16,np.int64)
    def calc(delta):
        L = C+delta
        check(np.exp(L).sum()<1 and np.exp(C).sum()<1)
        x = np.concatenate([L,C])
        return W@x,D@x
    a,pa = calc(1)
    b,pb = calc(-1)
    check(m[a.argmax()]==4 and m[b.argmax()]==8)
    check(not np.any(pa) and not np.any(pb))
    c,pc = calc(m)
    check(np.ptp(c)==0 and np.ptp(pc[0])!=0 and not np.any(pc[1]))
    # A nonzero length-aligned vector is indistinguishable from the removed nuisance.
    rng = np.random.default_rng(81937)
    x = rng.integers(-30000,30001,size=(1024,24),dtype=np.int64)
    reports = []
    for k,M in enumerate(D):
        shift = rng.integers(-128,129,size=(1024,2,1))
        slope = k*rng.integers(-128,129,size=(1024,2,1))
        changed = x+(shift+slope*m).reshape(-1,24)
        check(np.abs(changed).max()<=32767)
        check(np.array_equal(changed@M.T,x@M.T))
        bound = int(np.abs(M).sum(1).max())*32768
        check(bound<2**63)
        reports.append(dict(rank=11-k,normalizer=[12,251][k],max_coefficient=int(np.abs(M).max()),
                            worst_i16_bound=bound,trials=len(x),residual=0))
    return dict(common_positive_winner_length=int(m[a.argmax()]),
                common_negative_winner_length=int(m[b.argmax()]),
                aligned_signal_erased=True,controls=reports,seed=81937,held_rows=0)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    W,D,m,h = build(a.hia_deps)
    packed = D.astype("<i4").tobytes()
    out = proof(W,D,m)
    out.update(hia=h,shape=list(D.shape),weight_bytes=len(packed),weight_sha256=sha(packed))
    result = json.dumps(out,sort_keys=True,separators=(",",":")).encode()+b"\n"
    for suffix,b in ((".hepta",PROGRAM.encode()),(".i32",packed),(".json",result)):
        f = pathlib.Path(__file__).with_suffix(suffix)
        if a.check:
            check(f.read_bytes()==b)
        else:
            with f.open("xb") as g:
                g.write(b)
    print(result.decode())


if __name__=="__main__":
    main()
