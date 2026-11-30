"""Untuned cubic smoothstep control on the same frozen COCO edit neighborhoods."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.optimize import linprog
from threadpoolctl import threadpool_limits
from verify_radius import radius


class Smoothstep:
    jump_tv=0.
    lipschitz_smooth=12*(3/5)**1.5*(2/5)
    def value(self,s):
        f=max(0.,1-s*s)
        return f*f*(3-2*f)
    def range_to(self,s): return self.value(s),1.
    def range_between(self,a,b): return self.value(b),self.value(a)


@torch.inference_mode()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("coco_root",type=Path);ap.add_argument("compact",type=Path)
    ap.add_argument("--prior",type=Path,default=Path("rank_radius_results.json"))
    ap.add_argument("--output",type=Path,default=Path("shape_control_results.json"))
    args=ap.parse_args(); root=args.coco_root.resolve(); compact=args.compact.resolve()
    sys.path.insert(0,str(root/"independent/alphaedit"))
    from study import SEEDS,POSITIONS,load_inputs,digest
    torch.set_num_threads(1)
    archive=np.load(compact/"compact_weights.npz")
    prior=json.loads(args.prior.read_text())
    assert digest(compact/"compact_weights.npz")==prior["compact_weights_sha256"]
    gate=Smoothstep(); out={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False); model=ctx["model"]; head=model.img.readout
        assert ctx["seal"]["selected_sha256"]==prior["parent_checkpoints_sha256"][str(seed)]
        text=[ctx["text"]]
        for n,lo in (("cohort",2304),("external_512",0)):
            p=root/"working"/(n+".npz")
            key=ctx["seal"]["binding"]["cohort_sha256"] if lo else json.loads((root/"direct/external_source.json").read_text())["prepared_sha"]
            assert digest(p)==key
            with np.load(p) as data:
                caps=torch.from_numpy(data["captions"][data["owners"]>=lo].astype("int64"))
                text.append(torch.cat([model.txt(t) for t in caps.split(64)]))
        gallery=torch.cat(text)
        keys=torch.from_numpy(archive[f"centers_{seed}"]); radii=torch.from_numpy(archive[f"radii_{seed}"])
        ds=torch.from_numpy(archive[f"deltas_{seed}"])
        assert torch.equal(keys,ctx["keys"][2048+POSITIONS])
        rows=[]
        for i,it in enumerate(ctx["targets"]):
            rec,vec=radius(keys[i].double().numpy(),ds[i].double().numpy(),head.weight.double().numpy(),
                           head.bias.double().numpy(),gallery.double().numpy(),int(it),float(radii[i]),gate)
            probe=torch.tensor([0.99*rec["mathematical_safe_fraction"],rec["witness_upper_fraction"]])
            h=keys[i]+probe[:,None]*radii[i]*torch.from_numpy(vec.astype("float32"))
            f=(1-(h[:,None,:]-keys).square().sum(2)/radii.square()).clamp(0,1)
            logits=torch.nn.functional.normalize(head(h)+(f.square()*(3-2*f))@ds,dim=-1)@gallery.T
            alt=logits.clone();alt[:,it]=-float("inf")
            rec["module_float32_gaps_99pct_and_outside"]=(logits[:,it]-alt.max(1).values).tolist()
            # Upper bound valid for any scalar radial profile on this frozen gallery.
            # This diagnostic uses the gallery; no new parameters are installed.
            keep=np.arange(len(gallery))!=it
            # Subtract in float64 for consistency with the main real-arithmetic theorem.
            full64=gallery.double().numpy()
            diffs=full64[int(it)]-full64[keep]
            w=head.weight.double().numpy()
            raw=w@keys[i].double().numpy()+head.bias.double().numpy()
            aa=diffs@raw
            bb=diffs@ds[i].double().numpy()
            kk=float(radii[i])*np.linalg.norm(diffs@w,axis=1)
            sol=linprog([-1.,0.],A_ub=np.column_stack((kk,-bb)),b_ub=aa,
                        bounds=[(0.,1.),(0.,1.)],method="highs")
            assert sol.success
            ff,gg=sol.x
            rec["gallery_radial_upper_fraction"]=float(ff)
            rec["gallery_radial_upper_gate_value"]=float(gg)
            rec["upper_solution_min_margin"]=float(np.min(aa+gg*bb-ff*kk))
            rec["target"]=int(it)
            rec["paired_equity_fraction"]=prior["records"][str(seed)]["equity"]["queries"][i]["mathematical_safe_fraction"]
            rec["paired_square_fraction"]=prior["records"][str(seed)]["square"]["queries"][i]["mathematical_safe_fraction"]
            rows.append(rec)
        out[str(seed)]=rows
    rows=sum(out.values(),[])
    s=np.array([r["mathematical_safe_fraction"] for r in rows])
    e=np.array([r["paired_equity_fraction"] for r in rows])
    outdoc={"source_sha256":digest(Path(__file__)),"import_sha256":digest(Path(__file__).with_name("verify_radius.py")),
            "prior_results_sha256":digest(args.prior),"compact_weights_sha256":prior["compact_weights_sha256"],
            "summary":{"smoothstep_fraction_median":float(np.median(s)),
                       "equity_fraction_median":float(np.median(e)),
                       "smoothstep_over_equity_ratio_median":float(np.median(s/e)),
                       "smoothstep_larger_count":int((s>e).sum()),
                       "any_radial_upper_fraction_median":float(np.median([r["gallery_radial_upper_fraction"] for r in rows])),"cases":len(e)},"records":out}
    args.output.write_text(json.dumps(outdoc,indent=2,allow_nan=False)+"\n")
    print(outdoc["summary"])

if __name__=="__main__":
    with threadpool_limits(limits=1): main()
