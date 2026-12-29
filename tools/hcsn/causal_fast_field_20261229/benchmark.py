"""End-to-end synthetic comparison. Timing is separate from the full state audit."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import sys
import time
import numpy as np
from structured import STEM,HERE,Stem,Structured,Native,digest,F,Q,check
from program import pick

SIZES = ("0.1B","0.5B","1B")
PATHS = ("dense","cos","table")
REPEATS = 3


def timed(f):
    t0 = time.perf_counter()
    c0 = time.process_time()
    result = f()
    return result,dict(cpu=time.process_time()-c0,elapsed=time.perf_counter()-t0)


def cases():
    n,t,j = np.indices((2,96,32))
    x = (((29*n+7*t+17*j+3*j*t+11*n*j)%53-26)/26).astype(F)
    x[:,7:20,:] = x[:,6:7,:]
    x[:,45:60] = 0
    x[:,63:80] = -x[:,6:7]
    x[:,:,16:20] = (x[:,:,16:20]>0).astype(F)
    short = x[:1,:8].copy()
    return {"short": short,"long":x}


class Trace:
    def __init__(self,op,x,m):
        self.op = op
        self.saved = np.empty((m.layers,x.shape[1],2,x.shape[0],m.d),dtype=np.int32)
        self.compare = False
        self.reset()

    def reset(self):
        self.changes = np.zeros(2,dtype=np.int64)
        self.total = np.zeros(2,dtype=np.int64)
        self.peaks = np.zeros(2,dtype=np.int64)
        self.first = None
        self.pairs = 0

    def __call__(self,q,b,a,l,k):
        out = self.op(q,b,a,l,k)
        self.pairs += b.size
        if not self.compare:
            self.saved[l,k] = out
        else:
            for i in (0,1):
                error = abs(out[i]-self.saved[l,k,i])
                if self.first is None and error.max()>0:
                    n,j = np.argwhere(error>0)[0]
                    self.first = dict(layer=l,tick=k,side=i,batch=int(n),channel=int(j),
                       dense=int(self.saved[l,k,i,n,j]),candidate=int(out[i][n,j]))
                self.peaks[i] = max(self.peaks[i],int(error.max()))
                self.total[i] += error.sum()
                self.changes[i] += np.count_nonzero(error)
        return out

    def report(self):
        return dict(pairs=self.pairs,changed_ba=self.changes.tolist(),
                    peak_ticks_ba=self.peaks.tolist(),mean_ticks_ba=(self.total/self.pairs).tolist(),
                    first=self.first)


def run(m,x,op):
    h,s = m.run(x,native=op)
    return h,s,m.predict(h)


def compare(x,baseline,alt):
    k,s,y = baseline
    k1,s1,y1 = alt
    e = abs(y.astype("d")-y1)
    legal = x[:,:,16:20].astype(bool)
    def actions(a):
        return pick(a[:,:,5],legal)
    def decisions(a):
        p = np.clip(a[:,:,2].astype("d"),0,1)
        q = np.floor(Q*p).astype(np.int64)
        return (2*q<Q),(6*(Q-q)>=Q)
    p0,p1 = decisions(y),decisions(y1)
    score = y[:,:,2].astype("d")
    eps = float(e[:,:,2].max())
    # Exact integer cells use q<Q/2 and q<=floor(5Q/6).
    off = []
    for a,b,theta in zip(p0,p1,(.5,(5*Q//6+1)/Q),strict=True):
        changed = np.count_nonzero(a!=b)
        unsafe = abs(score-theta)<=eps
        check(not np.any((a!=b)&~unsafe),"threshold margin")
        off.append(dict(flips=int(changed),compared=int(a.size),within_peak=int(unsafe.sum())))
    return dict(output_peak=float(e.max()),output_rms=float(np.sqrt((e*e).mean())),
                output_changed=int(np.count_nonzero(e)),output_count=int(e.size),
                per_head_peak=e.max(axis=(0,1,3)).tolist(),sign_flips=int(np.count_nonzero((y>=0)!=(y1>=0))),
                keys_peak=float(abs(k.astype("d")-k1).max()),
                final_ba_changed=np.count_nonzero(s!=s1,axis=(0,2,3)).tolist(),
                final_ba_peak=abs(s-s1).max(axis=(0,2,3)).tolist(),
                pred_thresholds=off,act_flips=int((actions(y)!=actions(y1)).sum()),
                act_count=int(y.shape[0]*y.shape[1]),output_sha256=digest(y1))


def ident(result):
    return [digest(z) for z in result]


def study(size,op,repeat):
    root = STEM/"results"/size
    path = root/"weights.npz"
    manifest = json.loads((root/"manifest.json").read_bytes())
    programs = {}
    cost = dict(init={})
    for name in PATHS:
        programs[name],cost["init"][name] = timed(
            lambda: Stem.load(path) if name=="dense" else Structured(path,name))
    baseline = programs["dense"]
    receipt,cost["materialize"] = timed(lambda:baseline.materialize())
    check(receipt==manifest,"complete materialization")
    for m in programs.values():
        check(np.array_equal(m.input,baseline.input) and np.array_equal(m.head,baseline.head)
              and np.array_equal(m.book,baseline.book) and m.gain==baseline.gain,"weights")
    result = dict(size=size,packed_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
         expanded_sha256=receipt["sha256"],scalars=receipt["weights"],tensors=len(receipt["tensors"]),
         width=baseline.d,layers=baseline.layers,
         stored_operator_bytes={n:programs[n].array_bytes for n in PATHS[1:]},
         indexed_parts=len(programs["table"].op.parts),indexed_positions=programs["table"].op.positions,
         dense_basis_bytes=baseline.C.nbytes)
    for tag,x in cases().items():
        timing = {name:[] for name in PATHS}
        proof = {}
        for turn in range(repeat):
            for j in range(3):
                key = PATHS[(turn+j)%3]
                val,elapsed = timed(lambda:run(programs[key],x,op))
                timing[key].append(elapsed)
                check(ident(val)==proof.setdefault(key,ident(val)),"repeat")
                del val
        cost[tag] = timing
        tracker = Trace(op,x,baseline)
        obs = run(baseline,x,tracker)
        check(ident(obs)==proof["dense"],"traced baseline")
        tracker.compare = True
        test = dict(shape=list(x.shape),inputs=digest(x),outputs=proof)
        for key in PATHS[1:]:
            tracker.reset()
            got = run(programs[key],x,tracker)
            check(ident(got)==proof[key],"traced candidate")
            test[key] = dict(trace=tracker.report(),**compare(x,obs,got))
            check(tracker.pairs==baseline.layers*baseline.d*x.shape[0]*x.shape[1],"all states")
            del got
        result[tag] = test
        print(size,tag,{k:float(np.median([a["cpu"] for a in v])) for k,v in timing.items()},
              file=sys.stderr,flush=True)
        del tracker,obs
    return result,cost


def main(folder,repeat):
    folder.mkdir(mode=0o700,exist_ok=False)
    with TemporaryDirectory(dir=HERE) as tmp:
        op,build = timed(lambda:Native(tmp))
        records = []
        for size in SIZES:
            record,measurement = study(size,op,repeat)
            records.append(record)
            (folder/(size+".json")).write_text(json.dumps(measurement,indent=2))
    (folder/"build.json").write_text(json.dumps(build))
    # The native implementation validates its integer output for each call.
    return dict(records=records,source=op.report["source_sha256"],artifact=op.report["artifact_sha256"])


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else REPEATS),
                     indent=2,sort_keys=True,allow_nan=False))
