"""Freeze model digests, centers and finite adoption decisions before C."""
import json
from pathlib import Path
import sys

from lag_control import Kernels,boundaries,train_gate
from offspring_core import INPUTS,data
from offspring_fit import fit
from replay import HERE,digest,read,same

NEW=read("route_inputs.json")
FILES=("ROUTE_PLAN.md","route_inputs.json","lag_blend.hepta","lag_kernel.json","lag_control.py",
       "lag_fit.py","lag_score.py","lag_theory.py","offspring_fit.py","offspring_core.py",
       "event_fit.py","event_kernel.py","event_data.py","fused_step.py","candidate_image.py",
       "candidate_lock.json","write_adjoint.py","pair_peer.py")


def pins():
    return {name:digest(HERE/name) for name in FILES}


def init():
    old=set()
    for p in ("event","mix","lineage","menu","wide","offspring"):
        for v in read(p+"_inputs.json").values():
            old.add(v if isinstance(v,str) else v["raw_sha256" if p=="wide" else "raw"])
    same(len(set(r["raw"] for r in NEW.values())),24,"distinct raw inputs")
    for k,r in NEW.items():
        if r["raw"] in old:
            raise ValueError("duplicate source")
        same(INPUTS.setdefault(k,r),r,"catalogue")


def counts(api):
    return dict(trace=api.count[0],gate=api.count[1],register=api.count[2],
                fused=api.pulses,blend=api.extra)


def main(image,extension,src,work):
    init()
    api=Kernels(image,extension)
    work.mkdir()
    limits=boundaries(api)
    api.extra=0
    sources={}
    for k in NEW:
        base=fit(api,src,k)
        x,y,info=data(src,k,"fit")
        gate=train_gate(api,x,y,info,base)
        dest=work/(k+".json")
        dest.write_text(json.dumps(base,sort_keys=True,indent=2)+"\n")
        sources[k]=dict(base=digest(dest),gate=gate,options={m:r["option"] for m,r in base["baseline"].items()})
    return dict(code=pins(),inputs=sources,limits=limits,counts=counts(api))


if __name__=="__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,indent=2))
