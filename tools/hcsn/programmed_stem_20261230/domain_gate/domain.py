"""Domain scores require the Optdigits support images and a fixed, label-free split only."""
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/"optical"))
import transfer as t

PIN = "240d6fdce1e598591a90740ee99122fd8aad637df8ac207e8b396cf3dd562a9e"
TRA = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"
KEYS = ("raw", "clock", "contrast")
AUTHORITY = "DENY_ALL"


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def check(test):
    if not test:
        raise ValueError("domain gate invariant violated")


def support(path):
    raw = path.read_bytes()
    check(sha(raw) == TRA and sha((HERE/"PROTOCOL_ZH.md").read_bytes()) == PIN)
    check(t.identity()==json.loads((ROOT/"optical"/"LOCK.json").read_text()))
    fit = t.sensor(raw,3823)
    return fit, t.embed(fit,"clock")


def split():
    order = sorted(range(3823),key=lambda i:sha(f"optical-domain-v1/{i}".encode()))
    ref, calibration = order[:3000], order[3000:]
    check(not set(ref)&set(calibration))
    return ref, calibration


def valid(images):
    if (not isinstance(images,np.ndarray) or images.ndim!=3 or images.shape[1:]!=(8,8)
            or not len(images) or images.dtype.kind not in "iuf"):
        raise ValueError("expected a nonempty numeric batch of 8 by 8 observations")
    x = images.astype(np.float64)
    return (np.isfinite(x).all(axis=(1,2)) & (x.min((1,2))>=0) &
            (x.max((1,2))<=16) & (x.max((1,2))>x.min((1,2))))


def scores(x, features, anchors, bank):
    # Never center the raw pixels. The normalized HCSN embedding loses brightness.
    a = x.astype(float).reshape(len(x),64)/16
    b = anchors.astype(float).reshape(len(anchors),64)/16
    squared = (a*a).sum(1)[:,None]+(b*b).sum(1)[None,:]-2*(a@b.T)
    raw = np.maximum(0.,squared.min(1)/64)
    clock = np.maximum(0.,1-(features@bank.T).max(1))
    contrast = 1-np.ptp(a, axis=1)
    out = np.column_stack((raw, clock, contrast))
    check(np.isfinite(out).all())
    return out


def calibrate(file):
    x,f = support(file)
    ref, cal = split()
    check(valid(x).all())
    v = scores(x[cal], f[cal], x[ref], f[ref])
    ordered = np.sort(v, axis=0)
    # For the joint test a p-value numerator of 13 is rejected, 14 accepted.
    m = len(cal)+1
    k = m//60
    return dict(protocol_sha256=PIN, support_sha256=TRA, source_sha256=sha(Path(__file__).read_bytes()),
                ref_n=len(ref), cal_n=len(cal), split_sha256=sha(np.asarray(ref+cal,dtype=">u2").tobytes()),
                score_order=list(KEYS), joint_rank_max_rejected=k,
                single_rank_max_rejected=m//20, joint_score_limits=ordered[-k].tolist(),
                marginal_score_limits=ordered[-(m//20)].tolist(),
                sorted_calibration=ordered.T.tolist(), numpy=np.__version__)


class DomainGate:
    def __init__(self, x, f, lock):
        check(sha((HERE/"PROTOCOL_ZH.md").read_bytes())==lock["protocol_sha256"]==PIN)
        check(sha(Path(__file__).read_bytes())==lock["source_sha256"])
        ref, cal = split()
        check(sha(np.asarray(ref+cal,dtype=">u2").tobytes())==lock["split_sha256"])
        self.ref = x[ref]
        self.bank = f[ref]
        self.m = len(cal)+1
        self.cdf = np.asarray(lock["sorted_calibration"])
        check(self.cdf.shape==(3,len(cal)) and np.all(np.diff(self.cdf,axis=1)>=0))
        self.cdf.flags.writeable=False

    def assess(self,x):
        """Invalid rows cannot affect decisions for adjacent observations."""
        good = valid(x)
        ranks = np.zeros((len(x),3),np.int64)
        values = np.full((len(x),3), np.inf)
        features = np.zeros((len(x),self.bank.shape[1]))
        if np.any(good):
            try:
                features[good] = t.embed(x[good],"clock")
            except ValueError:
                # Near-constant floating arrays can be nonzero and too small to normalize.
                for i in np.flatnonzero(good):
                    try:
                        features[i] = t.embed(x[i:i+1],"clock")[0]
                    except ValueError:
                        good[i]=False
        if np.any(good):
            v = scores(x[good],features[good],self.ref,self.bank)
            values[good]=v
            for j, cdf in enumerate(self.cdf):
                ranks[good,j] = self.m-np.searchsorted(cdf,v[:,j],side="left")
        masks = {"valid":good, "joint":good & (60*ranks.min(1)>self.m)}
        masks.update({key:good & (20*ranks[:,j]>self.m) for j,key in enumerate(KEYS)})
        return masks, ranks, values, features


if __name__ == "__main__":
    if len(sys.argv)!=2:
        raise SystemExit("usage: python -B domain.py PATH/TO/optdigits.tra")
    print(json.dumps(calibrate(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
