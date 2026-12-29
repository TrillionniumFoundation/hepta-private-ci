"""Native HIA v9 first-step readout from two F32 pairs per class. No training or examples."""
from argparse import ArgumentParser
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np


Q = 1<<29
EXTENT = 1<<20
CLASSES = 77
SRC = Path(__file__).with_name("early.hepta")
PIN = "50d991a740e74dba98cf480456b5f931c7815ee96233366faf42e2d1f395d3a9"
IDX = np.arange(CLASSES)
PAIR_ROWS = (16*(IDX//4)+2*(IDX%4))[:,None]+np.arange(2)
PAIR_ROWS.setflags(write=False)
BATCH = EXTENT//(CLASSES*4*8)


def require(valid,msg):
    if not valid:
        raise ValueError(msg)


def digest(raw):
    return sha256(raw).hexdigest()


def gather_pairs(matrix):
    """Collect lane r and lane r+1, in that order. Never infer the minus lane."""
    require(isinstance(matrix,np.ndarray) and matrix.dtype=="<f4" and matrix.ndim==2 and
            len(matrix) and matrix.shape[1]>int(PAIR_ROWS.max()),"need nonempty F32 [N,width>=306]")
    return np.ascontiguousarray(matrix[:,PAIR_ROWS])


def validate(a,b):
    require(isinstance(a,np.ndarray) and isinstance(b,np.ndarray) and a.dtype==b.dtype=="<f4" and
            a.ndim==3 and a.shape[1:]==(CLASSES,2) and len(a)>0 and b.shape==a.shape,
            "drive and time must both be nonempty F32 [N,77,2]")
    require(np.all(np.abs(a)<=2.) and np.all(np.abs(b)<=6.),"nonfinite or out of range drive/time")


def pack(a,b):
    """Only widen raw IEEE words. Rounding to Q29 happens inside HIA."""
    return np.stack((a.view("<u4"),b.view("<u4")),axis=-1).astype("<u8",order="C")


def fixed(a,b):
    """Vectorized integer oracle independent of the native code and ABI."""
    def mul(x,y):
        return (x*y+Q//2)//Q

    def phi(t):
        val = 13
        for c in (148,1479,13315,106522,745654,4473924,22369621,89478485,Q//2,Q):
            val = c-mul(t,val)
        return val

    def expminus(x):
        v = (x+8)//16
        ans = Q-mul(v,phi(v))
        for _ in range(4):
            ans = mul(ans,ans)
        return ans

    d,clock = [np.rint(x.astype(float)*Q).astype(np.int64) for x in (a,b)]
    signed = 442918502-d
    y = np.maximum(0,signed)
    z = expminus(abs(signed))
    z2 = mul(z,z)
    hit = np.where(signed>=0,mul(Q*5//8+mul(Q//2,y),z2),Q-mul(Q*3//8,z2))
    z = np.where(signed>=0,z,Q)
    z2 = mul(z,z)
    gap = Q-z
    first = mul(101775448,2*Q+z)+mul(141969637,3*Q+2*z+z2)
    tail = mul(92588893,mul(y,mul(z2,z2))-gap)
    call = np.clip(mul(mul(gap,gap),first)+tail,0,Q)
    put = np.minimum(Q,mul(Q+3*y,mul(z,z2)))
    high = Q**2//(Q+expminus(abs(clock)))
    sigmoid = np.where(clock>=0,high,Q-high)
    dt = 26843546+mul(510027366,sigmoid)
    steady = (Q**2//2)//(Q//2+hit)
    target = (3*call+9*put+4*mul(steady,hit))//16
    db = expminus(mul(3*Q//4,dt))
    cross = mul(mul(mul(mul(3*Q//16,hit),dt),db),phi(mul(hit-Q//4,dt)))
    rb = mul(Q-db,target)-mul(cross,steady)
    return 3*(db+cross)+6*rb-9*Q//4


def reference64(drive,clock):
    """Binary64 evaluation with the original Erlang coefficients and stable limit at zero."""
    d = .825-drive.astype(np.float64)
    y = np.maximum(0.,d)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = np.clip(gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+
                   (640/3711)*(y*z**4-gap),0.,1.)
    put = np.clip((1+3*y)*np.exp(-3*y),0.,1.)
    hit = np.where(d>=0,(.625+.5*y)*z**2,1-.375*np.exp(2*np.minimum(d,0.)))
    dt = .05+.95/(1.+np.exp(-clock.astype(np.float64)))
    steady = .5/(.5+hit)
    target = (3*call+9*put+4*steady*hit)/16
    v = (hit-.25)*dt
    phi = np.divide(-np.expm1(-v),v,out=np.ones_like(v),where=v!=0.)
    db = np.exp(-.75*dt)
    cross = .1875*hit*dt*db*phi
    boundary = .5*db+(1-db)*target+cross*(.5-steady)
    return 6*(boundary-.375)


def reference32(a,b):
    """Call the repository's frozen first-step F32 recurrence directly."""
    from ..renewal_evidence_20261228.runtime import scan
    return scan(a.reshape(len(a),1,-1),b.reshape(len(a),1,-1))[0].reshape(a.shape)


def rank(score):
    first,second = np.argsort(-score,axis=1,kind="stable")[:,:2].T
    ix = np.arange(len(score))
    gap = score[ix,first]-score[ix,second]
    return first,second,gap


class Probe:
    """Compile once, process N samples in bounded batches. Inspect .info for compiler hashes."""
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        raw = SRC.read_bytes()
        require(digest(raw)==PIN,"unexpected HIA program")
        with TemporaryDirectory(prefix="early-q29-") as tmp:
            path = Path(tmp)/"early.so"
            result = build_core(assemble_program(raw),path,backend="native",kind="shared",
                                foreign_buffer_exports=(("early_probe",EXTENT),))
            require(result["ok"] and digest(path.read_bytes())==result["artifact_sha256"],"compiler output")
            self.info = {k:result[k] for k in ("profile","target","core_sha256","artifact_sha256",
                         "machine_text_bytes","implementation_sha256","exports")}
            self.info["source_sha256"] = PIN
            self.lib = ct.CDLL(str(path))
        self.fn = self.lib.early_probe
        self.fn.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fn.restype = ct.c_uint64

    def _native(self,a,b):
        data = pack(a,b)
        out = np.full((len(a),3*CLASSES+3),np.iinfo(np.int64).min,dtype="<i8")
        require(max(data.nbytes,out.nbytes)<=EXTENT,"batch extent")
        status = self.fn(data.ctypes.data,data.nbytes,out.ctypes.data,out.nbytes)
        require(status==0,"HIA rejected input")
        v = out[:,:-3].reshape(len(a),CLASSES,3)
        winner,runner,gap = out[:,-3:].T
        direct = fixed(a,b)
        require(np.array_equal(v[:,:,:2],direct),"HIA field mismatch")
        require(np.array_equal(v[:,:,2],direct[:,:,0]-direct[:,:,1]),"paired score mismatch")
        order = rank(v[:,:,2])
        require(all(np.array_equal(x,y) for x,y in zip((winner,runner,gap),order,strict=True)),"rank mismatch")
        return v,winner,runner,gap

    def run(self,drive,time):
        validate(drive,time)
        pieces = []
        for start in range(0,len(drive),BATCH):
            span = slice(start,start+BATCH)
            a,b = drive[span],time[span]
            v,winner,runner,qgap = self._native(a,b)
            values = v[:,:,:2]/Q
            scores = v[:,:,2]/Q
            margin = qgap/Q
            item = dict(scores=scores,winner=winner,runner=runner,margin=margin,
                        top=scores[np.arange(len(a)),winner],values=values,score_words=v[:,:,2])
            peak = np.zeros(len(a))
            for kind,method in (("f32",reference32),("f64",reference64)):
                x = method(a,b)
                delta = (x[:,:,0]-x[:,:,1]).astype(float)
                win,second,gap = rank(delta)
                error = np.max(abs(delta-scores),axis=1)
                peak = np.maximum(peak,error)
                item.update({kind+"_winner":win,kind+"_runner":second,kind+"_margin":gap,
                             kind+"_max_error":error,kind+"_scores":delta})
                require(np.all((margin<=2*error)|(winner==win)),"margin implication")
            item["critical"] = margin<=2*peak
            item["winner_disagreement"] = (winner!=item["f32_winner"])|(winner!=item["f64_winner"])
            pieces.append(item)
        result = {k:np.concatenate([u[k] for u in pieces]) for k in pieces[0]}
        def sha_array(x):
            return digest(np.ascontiguousarray(x).tobytes())
        result["summary"] = dict(native=self.info,n=len(drive),lanes=int(drive.size),batch=BATCH,
            integer_words=len(drive)*(3*CLASSES+3),integer_mismatches=0,
            min_margin=float(result["margin"].min()),ties=int((result["margin"]==0).sum()),
            critical=int(result["critical"].sum()),changed=int(result["winner_disagreement"].sum()),
            drive_sha256=sha_array(drive),time_sha256=sha_array(time),
            score_words_sha256=sha_array(result["score_words"]),winner_sha256=sha_array(result["winner"]))
        for kind in ("f32","f64"):
            changed = result["winner"]!=result[kind+"_winner"]
            result["summary"][kind] = dict(changed=int(changed.sum()),
                        peak=float(result[kind+"_max_error"].max()),
                        runner_changed=int((result["runner"]!=result[kind+"_runner"]).sum()),
                        gap_error=float(np.max(abs(result["margin"]-result[kind+"_margin"]))))
        return result


def run(drive,time):
    """Single-shot API. Reuse Probe when processing several calls."""
    return Probe().run(drive,time)


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("input",type=Path,help="NPZ keys drive,time at [N,77,2]")
    p.add_argument("output",type=Path,help="new NPZ for scores, margins and checks")
    args = p.parse_args()
    with np.load(args.input,allow_pickle=False) as f:
        data = run(f["drive"],f["time"])
    info = data.pop("summary")
    with args.output.open("xb") as f:
        np.savez_compressed(f,**data)
    print(json.dumps(info,sort_keys=True,indent=1,allow_nan=False))
