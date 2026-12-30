"""Author-written strokes compiled into affine weights. No data are used by compile_head."""
from pathlib import Path
import hashlib
import json
import numpy as np
from stem import encode as base_encode, fingerprint, token_drives, recurrent

# Explicit piecewise-linear pen instructions in y-up coordinates on a square.
# A two-digit token is a point. Traversal order, corners and pen lifts matter.
STROKES = (
    ("59 29 07 03 20 60 92 96 79 49", "49 18 05 12 40 72 95 89 39"),
    ("06 49 50", "04 69 40", "05 99 10", "05 59 40 00 90", "99 00", "09 90"),
    ("07 29 79 97 85 00 90", "06 29 78 85 52 10 01 23 80 91", "08 39 88 74 10 90"),
    ("08 39 79 97 55 85 93 70 30 02", "09 99 45 85 93 70 10 02", "08 59 97 35 94 81 40 02"),
    ("59 03 93 73 79 70", "39 04 94 74 79 70", "69 03 93 53 70", "79 03 93 73 70"),
    ("99 19 05 45 84 92 60 20 01", "19 05 55 94 91 50 00 19 99", "99 09 05 74 93 70 00"),
    ("89 48 16 03 20 60 92 85 35 03", "79 37 15 01 30 82 94 65 24 02", "99 37 03 20 80 94 45 13"),
    ("08 19 99 52 40", "07 09 99 20", "09 99 30 24 84", "08 99 30 44 84 24"),
    ("49 18 16 84 92 70 30 02 15 87 79 49", "55 88 69 29 07 34 81 50 10 02 55",
     "49 87 56 02 20 70 92 14 07 39", "49 08 16 84 81 40 02 14 98 49"),
    ("95 78 39 17 04 35 88 80", "89 49 17 04 34 88 70", "88 49 07 05 25 99 70 10", "99 49 07 24 74 99 70"),
)
ARMS = ("full","raw","no_memory","reset","terminal","attention")
TEST_SHA = "8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015"


EXTRA = {
    1: ("00 99 90","00 79 40","02 89 30","04 99 60"),
    2: ("06 39 79 97 64 00 91","04 19 69 97 83 00 90","06 29 69 86 52 00 21 40 90",
        "07 39 88 84 00 90","06 39 98 75 02 00 22 90","06 19 59 76 00 21 91"),
    4: ("39 03 93 73 69 70","49 02 92 68 50","29 04 94 80","69 04 94 89 70",
        "39 05 95 79 70","09 03 93 75 79 80","59 04 94 69 20"),
    5: ("99 29 05 55 84 91 40 01","99 18 15 65 94 61 00","29 06 65 93 71 30 02 19 99"),
    7: ("09 99 00","06 09 99 10","09 99 30 13 74","09 99 20 44 14 94","07 99 50 34 94"),
    9: ("79 49 07 04 44 86 89 70","99 19 06 14 54 98 90","89 49 16 24 64 98 90",
        "88 38 06 04 54 99 91 60","98 69 26 35 75 99 00","98 49 07 15 65 98 40",
        "69 08 04 54 98 94 81 40 01","59 08 05 44 96 89 60","89 49 05 15 55 99 00",
        "09 06 44 95 99 90","09 05 64 99 90","19 05 45 88 79 90",
        "98 69 18 04 34 76 89 90 60","99 77 35 06 18 69 98 90",
        "79 18 07 14 44 98 82 50","88 74 24 05 18 69 97 90",
        "89 54 04 18 49 97 92 70","99 75 14 06 39 89 96 70",
        "99 54 04 08 49 98 60","99 44 04 18 69 97 82 60 20"),
}


def encode(xy,arm="full",backend="f64"):
    if arm not in ("paired","paired_reset","paired_no_theta","tangents"):
        return base_encode(xy,arm,backend)
    z = token_drives(xy)
    # Preserve direction of travel even in short strokes. Suppress zero-step noise.
    v = z[:,:,2:4]
    tangent = v/np.sqrt((v*v).sum(-1,keepdims=True)+.01)
    x = np.concatenate([z, .7*tangent],axis=2)
    if arm=="tangents":
        return x.reshape(len(x),-1)
    # Odd part removes the constant term and even-order effects of saturation.
    u = np.concatenate([x,-x],axis=0)
    if arm=="paired_reset":
        u = u.reshape(-1,1,8)
    y = recurrent(.6*u,backend,dt=2.,use_theta=arm!="paired_no_theta")[0]
    plus,minus = np.split(y.reshape(2*len(x),8,-1),2)
    diff = plus-minus
    # Undo boundary propagation in the b channels only. Other states carry time.
    diff[:,1:,:8] -= np.exp(-1.5)*diff[:,:-1,:8].copy()
    return diff.reshape(len(x),-1)


def prototypes(extended=False):
    pts, labels = [], []
    for i, paths in enumerate(STROKES):
        for path in paths + (EXTRA.get(i,()) if extended else ()):
            x = np.array([[int(c) for c in token] for token in path.split()],float)
            variants = [x]
            if i in (0,8):
                variants = [np.roll(x[:-1],j,axis=0) for j in range(0,len(x)-1,2)]
                variants = [np.vstack([v,v[0]]) for v in variants]
                variants += [v[::-1] for v in variants]
            for v in variants:
                for skew in (-.23,0.,.23):
                    z = v.copy()
                    z[:,0] += skew*z[:,1]
                    arc = np.r_[0,np.cumsum(np.linalg.norm(np.diff(z,axis=0),axis=1))]
                    for speed in (.83,1.15):
                        t = arc[-1]*np.linspace(0,1,8)**speed
                        y = np.stack([np.interp(t,arc,w) for w in z.T],axis=1)
                        span = np.ptp(y,axis=0)
                        if np.all(span>1e-9):
                            pts.append(2*(y-y.min(0))/span-1)
                            labels.append(i)
    return np.stack(pts), np.array(labels,np.int16)


class PenHead:
    def __init__(self,arm,centers,labels):
        self.arm = arm
        self.labels = np.asarray(labels,dtype=np.int16)
        self.w = 2*np.asarray(centers,dtype=float)
        self.b = -.25*np.sum(self.w*self.w,axis=1)
        if self.w.ndim!=2 or self.labels.shape!=(len(self.w),) or set(self.labels)!=set(range(10)):
            raise ValueError("invalid prototype classes")
        if not np.isfinite(self.w).all() or not np.isfinite(self.b).all():
            raise ValueError("non-finite parameters")
        for v in (self.w,self.b,self.labels):
            v.flags.writeable = False

    def digest(self):
        return fingerprint(self.w,self.b,self.labels)

    def logits_h(self,h):
        # Negative squared distance up to a common offset, per-class maxout.
        scores = h@self.w.T+self.b
        return np.column_stack([np.max(scores[:,self.labels==j],axis=1) for j in range(10)])

    def logits(self,xy,backend="f64"):
        return self.logits_h(encode(xy,self.arm,backend))

    def export(self,path):
        np.savez_compressed(path,arm=self.arm,w=self.w,b=self.b,labels=self.labels,digest=self.digest())

    @classmethod
    def load(cls,path):
        with np.load(path,allow_pickle=False) as obj:
            head = cls(str(obj['arm']),obj['w']*.5,obj['labels'])
            if head.digest()!=str(obj['digest']) or not np.array_equal(obj['b'],head.b):
                raise ValueError("readout failed integrity check")
            return head


def compile_head(arm="full",extended=False):
    strokes,labels = prototypes(extended)
    return PenHead(arm,encode(strokes,arm),labels)


def self_edit(parent,unlabelled,passes=3):
    """Unlabelled prototype refinement, using class margins and anchored proposals.

    The strongest matching unit receives the pseudo-example when the top class
    is sufficiently separated. Update by a closed-form barycentre. A child's
    edit is admissible only if authored prototypes keep their labels and its
    within-set quantization cost decreases. No claim on hidden labels.
    """
    h = encode(unlabelled,parent.arm)
    locked = parent.w*.5
    current = parent
    logs = []
    for generation in range(1,passes+1):
        centers = current.w*.5
        score = h@current.w.T+current.b
        best = score.argmax(1)
        cls = current.logits_h(h)
        top = np.partition(cls,-2,axis=1)[:,-2:]
        d = np.maximum(0,np.sum(h*h,axis=1)-top[:,1])
        use = top[:,1]-top[:,0] > .25*d
        sums = np.zeros_like(centers)
        np.add.at(sums,best[use],h[use])
        n = np.bincount(best[use],minlength=len(centers))
        candidate = PenHead(parent.arm,(sums+4*locked)/(n[:,None]+4),parent.labels)
        moved = np.max(np.linalg.norm(centers-candidate.w*.5,axis=1))
        old = current.logits_h(locked).argmax(1)
        new = candidate.logits_h(locked).argmax(1)
        errors = int(np.sum((old==parent.labels)&(new!=parent.labels)))
        gain = float((candidate.logits_h(h).max(1)-top[:,1]).mean())
        accepted = errors==0 and gain>1e-12
        logs.append(dict(generation=generation,eligible=int(use.sum()),changed=int(np.count_nonzero(n)),
                         anchor_regressions=errors,max_step=float(moved),mean_distance_gain=gain,
                         accepted=accepted,parent=current.digest(),candidate=candidate.digest()))
        if not accepted:
            break
        current = candidate
    return current, logs


def read_rows(path,subset):
    hashes = {"fit":"02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b",
              "validation":"ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6",
              "test":TEST_SHA}
    path = Path(path)
    src = path/("pendigits.tes" if subset=="test" else subset+"_inputs.bin")
    data = src.read_bytes()
    if hashlib.sha256(data).hexdigest()!=hashes[subset]:
        raise ValueError("expected pinned sample bytes")
    if subset=="test":
        raw = np.loadtxt(src,delimiter=",",dtype=int)
        if raw.shape!=(3498,17) or raw.min()<0 or raw.max()>100 or raw[:,16].max()>9:
            raise ValueError("unexpected official sample")
        return raw[:,:16].reshape(-1,8,2)/50.-1,raw[:,16]
    n = int.from_bytes(data[8:12],"big")
    u = np.frombuffer(data,"<f4",n*40,20).reshape(n,8,5)
    return np.rint(50*(u[:,:,:2].astype(float)+1))/50-1, np.frombuffer(data,"u1")[-n:]
