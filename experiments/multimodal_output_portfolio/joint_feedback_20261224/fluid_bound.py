"""Recompute curvature constants independently of the selected continuous allocations."""
from fluid import (np,torch,time,Law,Book,Portfolio,read,require,dump,check_sources,initialize,
                   digest,codebook,Path,DESIGN)
from fluid_uniform import uniform
from fluid_curve import tighten


@torch.no_grad()
def run():
    clock=time.monotonic()
    net,panel,_=initialize(False)
    law=Law(panel.tree)
    fit=read("fluid-training.json")
    check_sources(fit)
    require(codebook(panel)==fit["codes"] and len(fit["reports"])==len(DESIGN),"same opportunity")
    b=Book(net,panel,law)
    results=[]
    for i,item in enumerate(fit["reports"]):
        p=Portfolio(b,i)
        report={}
        for label,flag in (("recursive",True),("constant",False)):
            obj=p.objective(flag)
            # No fitted action or downstream score enters the uniform construction.
            u=uniform(obj)
            old=item["controls"][label]
            x=np.array(old["x"])
            require(p.real(x).min()>=-2.e-9,"incumbent")
            trials=[tighten(obj,x,t) for t in (0.,1.e-7)]
            best=min(trials,key=lambda v:v["gap"])
            require(all(abs(v["value"]-item["scores"][label][label])<2.e-12 for v in trials)
                    and best["bound"]>=max(item["scores"][k][label] for k in
                    ("off","on","recursive","constant"))-2.e-12, "price check")
            report[label]=dict(uniform=u,tangent=best)
        results.append(report)
        a=report["recursive"]
        print(i,a["uniform"]["passed"],a["tangent"]["gap"],round(time.monotonic()-clock,2),flush=True)
    files=("fluid-training.json","fluid.py","fluid_curve.py","fluid_uniform.py","fluid_bound.py",
           "test_fluid.py","tree-policy-plans.json")
    out=Path("fluid-bounds.json")
    require(not out.exists(),"fresh")
    dump(out,dict(reports=results,sources={k:digest(k) for k in files},seconds=time.monotonic()-clock))


if __name__=="__main__":
    run()
