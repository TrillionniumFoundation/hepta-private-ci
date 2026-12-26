"""Post-hoc sensitivity to stronger repeats and common-input probability."""
from blocks import inputs,WEIGHT,ETA,rows,ROOT,restore,np,json
from itertools import combinations


def winner_ranges(common,independent):
    x=common.mean(0)
    z=independent.mean(0)
    a=x-z
    active=[]
    for i in range(len(x)):
        lo,hi=0.,1.
        # Intersect the pairwise halfspaces where line i is no larger.
        for j in range(len(x)):
            delta=a[i]-a[j]
            if abs(delta)<1.e-13:
                if z[i]>z[j]+1.e-13:
                    hi=-1.
                    break
            elif delta>0:
                hi=min(hi,(z[j]-z[i])/delta)
            else:
                lo=max(lo,(z[j]-z[i])/delta)
        if hi-lo>1.e-10:
            active.append([float(lo),float(hi),i])
    return sorted(active)


def run():
    prev=json.loads((ROOT/"block_results.json").read_text())
    model=restore(ROOT/"stratified.npz")
    reference=prev["config"]["indices"]["shared"]["exact"]
    uniform_ids=np.flatnonzero(WEIGHT.max(1)==1.)
    out={}
    for label in ("fit","test","shift"):
        x,sha=inputs(label,model)
        assert sha==(prev["training"] if label=="fit" else prev[label]["digest"])
        d=rows(x)
        common=d["shared"][0]
        private=d["independent"][0]
        winners=winner_ranges(common,private)
        summary=dict(ranges=winners)
        if label!="fit":
            stats={}
            for name,mat in (("shared",common),("independent",private)):
                resamples=np.random.default_rng(11357).integers(64,size=(9999,64))
                blocks=mat[:,reference]
                repeats=mat[:,uniform_ids]
                alt=repeats.mean(0)
                opt=alt.argmin()
                trial=repeats[resamples].mean(1)
                base=blocks[resamples].mean(1)
                def ci(v):
                    return np.quantile(np.log(base/v)/ETA,[.025,.975]).tolist()
                stats[name]=dict(all_ce=(np.log(alt)/ETA).tolist(),best_repeat=int(opt),
                  best_excess=float(np.log(blocks.mean()/alt.min())/ETA),
                  fixed_ci=ci(trial[:,opt]),reselected_ci=ci(trial.min(1)),
                  vs_precommit=ci(trial[:,6]),vs_feedback=ci(trial[:,7]))
            summary["four_block_shared_choice"]=stats
        out[label]=summary
    return out


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
