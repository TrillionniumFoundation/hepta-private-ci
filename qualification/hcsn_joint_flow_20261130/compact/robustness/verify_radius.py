"""Gallery-wide rank stability for a frozen affine head plus a radial compact edit."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.optimize import brentq
from threadpoolctl import threadpool_limits


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Gate:
    def __init__(self, curve, kind):
        self.kind = kind
        self.curve = curve.astype(float)
        self.peak = 0.4
        self.h = self.peak/len(curve)
        self.critical = []
        mins, maxs, slopes, jumps = [], [], [], []
        for i,(a,b,c,d) in enumerate(self.curve):
            crit = [float(r.real) for r in np.roots([3*a,2*b,c]) if abs(r.imag)<1e-12 and 0<r.real<self.h]
            self.critical.append(crit)
            vals = [np.clip(np.polyval([a,b,c,d],u),0.,1.) for u in [0.,self.h,*crit]]
            mins.append(min(vals)); maxs.append(max(vals))
            candidates = [0.,self.h]
            if a and 0 < -b/(3*a) < self.h: candidates.append(-b/(3*a))
            slopes.append(max(abs(np.polyval([3*a,2*b,c],u)) for u in candidates))
            if i < len(curve)-1:
                jumps.append(abs(np.clip(np.polyval([a,b,c,d],self.h),0.,1.) -
                                 np.clip(self.curve[i+1,3],0.,1.)))
        self.jump_tv = float(sum(jumps)) if kind=="equity" else 0.
        self.lipschitz_smooth = 2*self.peak*max(slopes) if kind=="equity" else 8/(3*math.sqrt(3))
        self.suffix_min = np.minimum.accumulate(mins[::-1])[::-1]
        self.suffix_max = np.maximum.accumulate(maxs[::-1])[::-1]

    def value(self, fraction):
        u = max(0.,1.-fraction**2)
        if self.kind=="square": return u*u
        i = min(int(u*len(self.curve)),len(self.curve)-1)
        return float(np.clip(np.polyval(self.curve[i],self.peak*u-i*self.h),0.,1.))

    def range_between(self, lower, upper):
        if lower==0: return self.range_to(upper)
        if self.kind=="square": return self.value(upper),self.value(lower)
        left = self.peak*max(0.,1.-upper**2)
        right = self.peak*max(0.,1.-lower**2)
        n=len(self.curve)
        i0=min(int(left/self.h),n-1); i1=min(int(right/self.h),n-1)
        vals=[]
        for i in range(i0,i1+1):
            lo=max(0.,left-i*self.h); hi=min(self.h,right-i*self.h)
            nodes=[lo,hi,*[q for q in self.critical[i] if lo<=q<=hi]]
            vals.extend(np.clip(np.polyval(self.curve[i],nodes),0.,1.).tolist())
        return min(vals),max(vals)

    def range_to(self, fraction):
        if self.kind=="square": return self.value(fraction),1.
        x = self.peak*max(0.,1.-fraction**2)
        i = min(int(x/self.h),len(self.curve)-1)
        lo = x - i*self.h
        vals = [float(np.clip(np.polyval(self.curve[i],q),0.,1.))
                for q in (lo,self.h,*[q for q in self.critical[i] if q>=lo])]
        if i+1 < len(self.curve):
            vals.extend((self.suffix_min[i+1],self.suffix_max[i+1]))
        return min(vals),max(vals)


def radius(query, delta, w, bias, captions, target, support_radius, gate):
    raw = w @ query + bias
    diffs = captions[target]-captions
    keep = np.arange(len(diffs))!=target
    labels = np.flatnonzero(keep)
    vecs = diffs[keep]
    a, b = vecs @ raw, vecs @ delta
    grad = vecs @ w
    norms = np.linalg.norm(grad,axis=1)
    g0 = gate.value(0.)
    m0 = a + g0*b
    assert m0.min()>0
    def safe(f):
        gmin,gmax = gate.range_to(f)
        return a+np.maximum(b,0)*gmin+np.minimum(b,0)*gmax - f*support_radius*norms

    def worst(f):
        return a + gate.value(f)*b - f*support_radius*norms

    # Lower endpoint uses a strict positive gap. All intermediate radii are covered
    # by the gate's full interval range, including any jump in the stored FP32 spline.
    lo,hi=0.,1.
    if safe(hi).min()>0:
        lo=1.
    else:
        for _ in range(45):
            mid=(lo+hi)/2
            if safe(mid).min()>0: lo=mid
            else: hi=mid
    # Confirm an actual worst-direction violation. Starting at the proved frontier
    # avoids assuming monotonicity for competitors whose residual contribution is negative.
    start = lo
    at = None
    for f in np.r_[np.minimum(1.,lo+np.array([1e-12,1e-10,1e-8,1e-6,1e-4])),
                   np.linspace(min(1.,lo+1e-4),1.,128)]:
        if worst(float(f)).min()<=0:
            at=float(f)
            break
        start=float(f)
    ret = {"mathematical_safe_fraction":lo,"mathematical_safe_radius":lo*support_radius,
           "center_min_raw_gap":float(m0.min()),"support_radius":support_radius,
           "one_interval_safe_margin_at_99pct":float(safe(lo*.99).min()),
           "lipschitz_fraction":float(np.clip(np.min(
            (m0 - np.abs(b)*gate.jump_tv) /
            (support_radius*norms+np.abs(b)*gate.lipschitz_smooth)),0,1))}
    if at is None:
        return ret,None
    # Only an upper bound on the first failure is needed. For these frozen keys the
    # computed upper and proven lower coincide to rounding; the JSON retains that gap.
    if worst(start).min()>0 and at>start:
        root=brentq(lambda f:float(worst(f).min()),start,at,xtol=1e-14)
    else:
        root=at
    # For negative b the single interval can be loose. Certify the remaining
    # interval by subdivision. For each subinterval use its actual clipped
    # polynomial extrema and the largest magnitude of the affine term.
    simple_lo=lo
    proposed=root-1e-9
    checked=0
    if proposed>lo:
        pending=[(lo,proposed)]
        while pending:
            l,h=pending.pop()
            qmin,qmax=gate.range_between(l,h)
            bound=a+np.maximum(b,0)*qmin+np.minimum(b,0)*qmax-h*support_radius*norms
            checked+=1
            if bound.min()>0:
                continue
            if (h-l)<1e-13 or checked>10000:
                break
            m=(l+h)/2
            pending.extend(((l,m),(m,h)))
        else:
            lo=proposed
    ret.update({"one_interval_safe_fraction":simple_lo,"mathematical_safe_fraction":lo,
                "mathematical_safe_radius":lo*support_radius,"additional_intervals_examined":checked,
                "sphere_worst_margin_at_99pct":float(worst(lo*.99).min())})
    failure=min(1.,root+1e-4)
    j=int(np.argmin(worst(failure)))
    n=-grad[j]/norms[j]
    ret.update({"witness_upper_fraction":failure,"computed_crossing_fraction":root,
                "crossing_minus_proved_fraction":root-lo,
                "competitor":int(labels[j]), "witness_raw_margin":float(worst(failure)[j]),
                "derivative_norm":float(norms[j])})
    return ret,n


@torch.inference_mode()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("coco_root",type=Path)
    ap.add_argument("compact",type=Path)
    ap.add_argument("--output",type=Path,default=Path("rank_radius_results.json"))
    opt=ap.parse_args()
    path=opt.coco_root.resolve(); compact=opt.compact.resolve()
    sys.path.insert(0,str(path/"independent/alphaedit"));sys.path.insert(0,str(compact))
    from study import SEEDS,POSITIONS,load_inputs
    from equity_memory import LocalEquityReadout
    torch.set_num_threads(1)
    archive=np.load(compact/"compact_weights.npz")
    curve=archive["curve"]
    sealed=json.loads((compact/"results.json").read_text())
    assert digest(compact/"compact_weights.npz")==sealed["weights_sha"]
    records={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False)
        model=ctx["model"]; head=model.img.readout
        keys=ctx["keys"][2048+POSITIONS]
        qs=torch.from_numpy(archive[f"centers_{seed}"])
        rr=torch.from_numpy(archive[f"radii_{seed}"])
        delta=torch.from_numpy(archive[f"deltas_{seed}"])
        assert torch.equal(keys,qs)
        assert bool((torch.cdist(qs,qs) + torch.eye(len(qs))*1e5
                     > rr[:,None]+rr[None,:]).all())
        gallery=[ctx["text"]]
        for name,lo in [("cohort",2304),("external_512",0)]:
            p=path/"working"/(name+".npz")
            seal=(ctx["seal"]["binding"]["cohort_sha256"] if lo else
                  json.loads((path/"direct/external_source.json").read_text())["prepared_sha"])
            assert digest(p)==seal
            with np.load(p) as d:
                cap=torch.from_numpy(d["captions"][d["owners"]>=lo].astype("int64"))
                gallery.append(torch.cat([model.txt(t) for t in cap.split(64)]))
        full=torch.cat(gallery); assert full.shape==(6405,32)
        by={}
        for kind in ["equity","square"]:
            gate=Gate(curve,kind)
            arm=LocalEquityReadout(head,qs,rr,delta,torch.from_numpy(curve),kind)
            positions=[]
            for j,it in enumerate(ctx["targets"]):
                rec, vec=radius(qs[j].double().numpy(),delta[j].double().numpy(),
                               head.weight.double().numpy(),head.bias.double().numpy(),
                               full.double().numpy(),int(it),float(rr[j]),gate)
                rec["target"]=int(it)
                if vec is not None:
                    direction=torch.tensor(vec,dtype=torch.float32)
                    guarded=rec["mathematical_safe_fraction"]*.99
                    bad=rec["witness_upper_fraction"]
                    x=qs[j]+torch.tensor([guarded,bad])[:,None]*rr[j]*direction
                    logits=torch.nn.functional.normalize(arm(x),dim=-1)@full.T
                    alt=logits.clone();alt[:,it]=-float("inf")
                    gaps=(logits[:,it]-alt.max(1).values).tolist()
                    rec["module_float32_gaps_99pct_and_outside"]=gaps
                    rec["module_float32_winners"]=logits.argmax(1).tolist()
                    rec["witness_direction"]=vec.tolist()
                positions.append(rec)
            by[kind]={"gate_derivative_bound_in_support_units":gate.lipschitz_smooth,
                      "total_table_seam_variation":gate.jump_tv,"queries":positions}
        records[str(seed)]=by
        print(seed,{k:[round(x["mathematical_safe_fraction"],5) for x in v["queries"]]
                   for k,v in by.items()},flush=True)
    doc={"source_sha256":digest(Path(__file__)),"compact_weights_sha256":sealed["weights_sha"],
         "parent_checkpoints_sha256":{str(k):v["parent_sha"] for k,v in sealed["seeds"].items()},
         "gallery_size":6405,"records":records}
    opt.output.write_text(json.dumps(doc,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1): main()
