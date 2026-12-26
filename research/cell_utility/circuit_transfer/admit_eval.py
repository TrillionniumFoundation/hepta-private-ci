"""Execute the same branching decisions on integer cases and a paired synthetic simulation."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import statistics
import sys
import tempfile
import time

import numpy as np

import admit as a
from native_head import compile_head,check


def build(hia,compiler,out):
    return compile_head(hia,compiler,out,1,generator=lambda _:(a.HERE/"admit.hia").read_bytes())


def run(kernel,buf):
    check(len(buf)%a.WIDTH==0,"frame")
    out = []
    for j in range(0,len(buf),256*a.WIDTH):
        b = buf[j:j+256*a.WIDTH]
        code,answers = kernel.call(b,16*(len(b)//a.WIDTH))
        check(code==0,"native")
        out.append(answers)
    return b"".join(out)


def even(v,k):
    return [v//k+int(i<v%k) for i in range(k)]


def boundaries(kernel):
    frames = []
    comparisons = []
    for n in (14,15):
        p0 = -(-a.START*n//14)
        t0 = -(-a.CUT*n//14)
        def around(t,m):
            return [0,m]+[k+j for k,j in product((t,m-t),(-1,0,1))]
        for p in around(p0,n*16):
            pilots = even(p,n)
            for t in [None,p,p+8176*n]+around(t0,n*8192)[2:]:
                total = None if t is None else [x+y for x,y in zip(pilots,even(t-p,n))]
                if n==15:
                    frames.append(a.pack(pilots,total))
                else:
                    for omitted in range(15):
                        for h,y in ((0,0),(16,8192),(7,2808)):
                            p1 = pilots.copy()
                            p1.insert(omitted,h)
                            t1 = None if total is None else total.copy()
                            if t1 is not None:
                                t1.insert(omitted,y)
                            frames.append(a.pack(p1,t1))
                        comparisons.append((len(frames)-3,omitted+1))
    actual = run(kernel,b"".join(frames))
    ref = b"".join(map(a.reference,frames))
    check(actual==ref,"boundary")
    for start,slot in comparisons:
        check(len(set(actual[16*(start+i)+slot] for i in range(3)))==1,"withdrawal")
    return dict(frames=len(frames),positions=len(actual),erased_triples=len(comparisons),
                sha=sha256(actual).hexdigest())


def invalid(kernel):
    good = a.pack([12]*15,[7200]*15)
    rejected = 0
    def no(buf,n,reason):
        nonlocal rejected
        status,b = kernel.call(buf,n)
        check(status==reason and b==bytes([165])*n,"reject or mutation")
        rejected += 1
    for stage in (2,255):
        no(good+bytes([stage])+good[1:],32,2)
    for i in range(15):
        for mode,p,t in ((0,17,0),(0,0,1),(1,16,15),(1,1,8178),(1,16,8193),(1,255,65535)):
            frame = bytearray(good if mode else a.pack([4]*15))
            a.ENTRY.pack_into(frame,1+i*3,p,t)
            for k in (0,1,255):
                no(good*k+frame+good*(255-k),256*16,2)
    for frame,n in ((b"",0),(good[:-1],16),(good+b"x",16),(good,0),
                    (good,15),(good,17),(good,32),(good*257,16*257)):
        no(frame,n,1)
    check(run(kernel,good*256)==a.reference(good)*256,"capacity")
    return rejected


def matrix(p,t=None):
    buf = np.zeros((len(p),46),np.uint8)
    buf[:,0] = int(t is not None)
    buf[:,1::3] = p
    if t is not None:
        buf[:,2::3] = t&255
        buf[:,3::3] = t>>8
    return buf.tobytes()


def compare(kernel,p,t=None):
    def vote(values,cut,scale):
        full = values.sum(axis=1,keepdims=True)
        count = np.column_stack((full,full-values))
        k = np.array([15]+[14]*15)
        yes = 14*count>=k*cut
        no = 14*(scale*k-count)>=k*cut
        return yes.astype(np.uint8)+2*no.astype(np.uint8)
    ref = vote(p,a.START,16)
    if t is not None:
        ref *= vote(t,a.CUT,8192)==ref
    b = run(kernel,matrix(p,t))
    check(ref.tobytes()==b,"paired decisions")
    return np.frombuffer(b,np.uint8).reshape(len(p),16)


def pipeline(kernel,p,t):
    result = np.zeros((len(p),16),dtype=np.uint8)
    pilots = compare(kernel,p)
    advance = np.any(pilots,axis=1)
    result[advance] = compare(kernel,p[advance],t[advance])
    check(compare(kernel,p,t).tobytes()==result.tobytes(),"early exit")
    return result,advance


def random_panel(kernel,seed,mean,scope):
    # Simulate sufficient counts. Generate first-bit and suffix counts independently given rates.
    rng = np.random.Generator(np.random.PCG64(seed))
    outs,logs = [],[]
    for i in range(32):
        shape = (256,15,16)
        if scope=="uniform":
            rates = np.full(shape,.5)
        else:
            latent = dict(batch=shape,member=(256,15,1),global_shift=(256,1,1))[scope]
            signs = 2*rng.integers(2,size=latent)-1
            rates = np.broadcast_to(float(mean)+float(a.D)*signs,shape)
        pilot = (rng.random(shape)<rates).sum(2)
        total = pilot+rng.binomial(511,rates).sum(2)
        out,advanced = pipeline(kernel,pilot,total)
        outs.append(out)
        logs.append(advanced)
        if i==0:
            for j in range(15):
                epoch = a.Epoch(kernel)
                live = epoch.pilot(list(enumerate(map(int,pilot[j]))))
                check(live==bool(advanced[j]),"pilot")
                if live:
                    epoch.finish(list(enumerate(map(int,total[j]-pilot[j]))))
                check(epoch.use()==out[j,0] and epoch.withdraw(j)==out[j,j+1],"live withdrawal")
                check(epoch.early==() and len(epoch.versions)==1,"consumed")
            bench = pilot.copy(),total.copy()
    all_rows = np.vstack(outs)
    adv = int(np.concatenate(logs).sum())
    expected = 1 if mean>F(1,2) else 2
    summary = dict(runs=len(all_rows),advance=adv,
                   entries=len(all_rows)*240+adv*15*8176,
                   full=np.bincount(all_rows[:,0],minlength=3).tolist(),
                   any_enabled=int((all_rows!=0).any(1).sum()),
                   all_preferred=int((all_rows==expected).all(1).sum()) if mean!=F(1,2) else None,
                   any_preferred=int((all_rows==expected).any(1).sum()) if mean!=F(1,2) else None,
                   changed=int((all_rows[:,1:]!=all_rows[:,:1]).any(1).sum()),
                   sha=sha256(all_rows.tobytes()).hexdigest())
    return summary,bench


def timings(kernel,p,t):
    def vectorized():
        def compute(x,scale,cut):
            total = x.sum(1,keepdims=True)
            c = np.column_stack((total,total-x))
            n = np.array([15]+[14]*15)
            return (14*c>=n*cut).astype(np.uint8)+2*(14*(n*scale-c)>=n*cut).astype(np.uint8)
        z = compute(p,16,175)
        return (z*(z==compute(t,8192,101475))).tobytes()
    wire = matrix(p,t)
    ref = vectorized()
    def host():
        return run(kernel,matrix(p,t))
    def native():
        return run(kernel,wire)
    methods = (native,host,vectorized)
    times = {f.__name__:[] for f in methods}
    for i in range(12):
        for f in methods[i%3:]+methods[:i%3]:
            start = time.perf_counter_ns()
            for _ in range(32):
                out = f()
            times[f.__name__].append(time.perf_counter_ns()-start)
            check(out==ref,"timing")
    return dict(frames=len(p)*32,ns=times,
                median={k:statistics.median(r)/(32*len(p)) for k,r in times.items()})


def score(kernel):
    edges,rejects = boundaries(kernel),invalid(kernel)
    results = {}
    settings = [(scope,mean) for scope in ("batch","member","global_shift")
                for mean in (a.Q,a.P,1-a.Q,1-a.P)]+[("uniform",F(1,2))]
    for i,(group,mean) in enumerate(settings):
        summary,bench = random_panel(kernel,105590+i,mean,group)
        if i==0:
            clock = timings(kernel,*bench)
        results[group+"/"+str(mean)] = summary
    return dict(thresholds=edges,rejected=rejects,panels=results,clock=clock,
                analytical=a.pilot_bound(),production=False)


def verify(hia,compiler):
    with tempfile.TemporaryDirectory() as temp:
        kernel,build_info = build(hia,compiler,Path(temp))
        result = score(kernel)
        result["build"] = build_info
        return result


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
