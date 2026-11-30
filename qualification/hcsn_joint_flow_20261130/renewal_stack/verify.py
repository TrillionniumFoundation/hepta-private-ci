from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from stack import cell, initial, GRID, EDGE, SIGMA, DT, MU

base=Path(__file__).parent
for path in sorted((base/"results").glob("*.json")):
    r=json.loads(path.read_text()); npz=path.with_suffix(".npz")
    assert sha256(npz.read_bytes()).hexdigest()==r["weights_sha256"]
    assert sha256((base/"stack.py").read_bytes()).hexdigest()==r["stack_sha256"]
    with np.load(npz) as h:
        for name,a in r["encoders"].items():
            p=h[name+"_pred"]; y=h["truth"]
            assert (p==y).sum()==a["correct"]
            assert sha256(p.astype("<i2").tobytes()).hexdigest()==a["prediction_sha256"]
            assert h[name+"_w"].shape==(a["features"],len(r["classes"]))
            assert np.isfinite(h[name+"_w"]).all()
            if a["held_state"]:
                for subset in ["held_state","train_state"]:
                    c=a[subset]
                    assert c["mass_error"]<2e-14 and c["row_probability_error"]<2e-14
            if name=="no_reset":
                c=a["held_state"]
                assert abs(c["mean_total_expected_hits"]-c["final_refractory_or_absorbed_fraction"])<2e-14

# Independent quadrature for the killed Gaussian and inverse-Gaussian density
# on signed wall jumps and all eight live bins. Feed one-hot rows individually.
maxerr=0.; rows=0; cases=0
be=np.zeros(8);bq=np.zeros(8)
width=SIGMA*np.sqrt(DT)
for wall in [-.14,0.,.12]:
 for u in [-.9,0.,.9]:
  drift=MU+.20*u
  for i in range(8):
   p,r,old=initial((1,));p*=0;p[0,i]=1
   (live,held,_),port,ck=cell((p,r,old),np.array([u]),np.array([wall]),be,bq,"no_feedback")
   x=GRID[i]-wall
   if x<=0:
    truth=np.zeros(8);hit=1.;cases+=1
   else:
    def density(z):
     unkill=np.exp(-.5*((z-x-drift*DT)/width)**2)/(width*np.sqrt(2*np.pi))
     return unkill*(-np.expm1(-2*z*x/width**2))
    truth=np.array([quad(density,lo,hi,epsabs=1e-13)[0] for lo,hi in zip(EDGE[:-1],EDGE[1:])])
    def first(t):
     return x/(SIGMA*np.sqrt(2*np.pi*t**3))*np.exp(-.5*((x+drift*t)/(SIGMA*np.sqrt(t)))**2)
    hit=quad(first,0,DT,epsabs=1e-13)[0]
   maxerr=max(maxerr,abs(hit-held[0]),np.max(abs(live[0]-truth)));rows+=1
assert maxerr<3e-12
print("64 head digests, probability/refractory invariants, 72 independent single-step integrations",
      {"rows":rows,"immediate_crossings":cases,"max_error":maxerr})
