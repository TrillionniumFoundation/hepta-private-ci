"""Independent finite jet reconstruction and explicit non-identifiability probes."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from decoder import invert_jet,chart_bounds
from model import Profile
from proof import prove

HERE=Path(__file__).resolve().parent


def main():
    p=json.loads((HERE/"protocol.json").read_text()); profile=Profile(p["known_profile"])
    rng=np.random.default_rng(28191)
    x=rng.uniform(-.04,.09,(64,profile.n)); z=rng.uniform(-.1,.2,(64,profile.n))
    c=profile.features(x,z)
    slope=c["bz"]*profile.eta*profile.q(x)*(2*x-z)
    dx,dz,bounds=invert_jet(profile,c["b"],slope,p["chart"])
    errors={"margin":float(np.max(abs(dx-x))),"adaptation":float(np.max(abs(dz-z)))}
    if max(errors.values())>2e-12:
        raise AssertionError(errors)
    # Independent scalar solver on sixteen points uses Brent, not the decoder's bisection.
    reference=[]
    for k in range(16):
        zz=brentq(lambda a:profile.boundary_one(a,0)[0]-c["b"][k,0],-.12,.22,xtol=1e-14)
        v=slope[k,0]/profile.boundary_one(zz,0)[1]
        xx=brentq(lambda a:profile.eta[0]*profile.q(a)*(2*a-zz)-v,-.05,.1,xtol=1e-14)
        reference.append(max(abs(xx-dx[k,0]),abs(zz-dz[k,0])))
    rejected={}
    def expect(name,call):
        try:
            call()
        except ValueError as exc:
            rejected[name]=str(exc)
        else:
            raise AssertionError("missing rejection: "+name)
    bad_boundary=c["b"][:1].copy();bad_boundary[0,0]=profile.boundary_one(.3,0)[0]
    expect("boundary_outside_chart",lambda:invert_jet(profile,bad_boundary,slope[:1],p["chart"]))
    expect("slope_outside_branch",lambda:invert_jet(profile,c["b"][:1],slope[:1]+1,p["chart"]))
    broad={"margin":[-.95,.25],"adaptation":[-2,2]}
    expect("folding_global_domain",lambda:chart_bounds(profile,broad))
    zero={**p["known_profile"],"amplitude":[0,0,0]}
    expect("constant_boundary",lambda:Profile(zero))
    return {"schema":"boundary-only-independent-jet-checks-v1","points":64,
        "max_errors":errors,"max_brent_difference":max(reference),"rejections":rejected,
        "bounds":bounds,"exact_bound_checks":prove(p)["checks"]}


if __name__=="__main__":
    result=main()
    destination=HERE/"checks_results.json"
    if destination.exists():
        raise FileExistsError("finite check result already exists")
    destination.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
