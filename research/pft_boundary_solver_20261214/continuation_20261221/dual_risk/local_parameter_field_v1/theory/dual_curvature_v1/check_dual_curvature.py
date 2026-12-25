from pathlib import Path
import argparse, hashlib, json, math, time
import numpy as np
from scipy.special import logsumexp, softmax
from scipy.optimize import root
PROBLEMS = [
 {"z":[0.7,-0.2],"y":1,"q":0.5},
 {"z":[-0.3,0.9,0.1],"y":0,"q":1.7},
 {"z":[1.3,-0.7,0.0,0.5,-0.2,0.8,-1.1],"y":6,"q":3.0},
]
LAMBDAS = [0.0,0.05,0.7,3.0,10.0]
def solve(problem, lam):
 z=np.asarray(problem["z"],dtype=np.float64); k=len(z); y=problem["y"]; q=problem["q"]
 target=np.eye(k)[y]
 def fun(v):return v/q+lam*(softmax(z+v)-target)
 def jac(v):
  p=softmax(z+v);return np.eye(k)/q+lam*(np.diag(p)-np.outer(p,p))
 if lam==0:v=np.zeros(k)
 else:
  r=root(fun,np.zeros(k),jac=jac,method="hybr",options={"xtol":1e-11})
  v=r.x
 p=softmax(z+v);g=p-target;H=jac(v);S=float(g@np.linalg.solve(H,g))
 return {"v":v,"g":g,"H":H,"S":S,"L":float(logsumexp(z+v)-z[y]-v[y]),"E":float(v@v/(2*q)),"R":float(np.linalg.norm(fun(v))),"mean":float(np.sum(v))}
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--out",required=True);args=ap.parse_args()
 out=Path(args.out)
 if out.exists():raise RuntimeError("output already exists; do not replay with a new identity")
 out.mkdir(parents=True)
 t=time.perf_counter();c=time.process_time();rows=[];checks=[]
 def check(name,ok,actual,limit):
  checks.append({"name":name,"pass":bool(ok),"actual":float(actual),"limit":float(limit)})
 for j,p in enumerate(PROBLEMS):
  for lam in LAMBDAS:
   a=solve(p,lam);q=p["q"];g2=float(a["g"]@a["g"]);lo=g2/(1/q+lam/2);hi=q*g2
   check(f"{j}/{lam}/residual",a["R"]<2e-10,a["R"],2e-10)
   check(f"{j}/{lam}/mean",abs(a["mean"])<2e-10,abs(a["mean"]),2e-10)
   check(f"{j}/{lam}/curvature_lo",a["S"]+2e-12>=lo,lo-a["S"],2e-12)
   check(f"{j}/{lam}/curvature_hi",a["S"]<=hi+2e-12,a["S"]-hi,2e-12)
   if lam>0:
    eps=1e-4*(1+lam)
    plus=solve(p,lam+eps);minus=solve(p,lam-eps)
    loss_derivative=(plus["L"]-minus["L"])/(2*eps)
    energy_derivative=(plus["E"]-minus["E"])/(2*eps)
    check(f"{j}/{lam}/loss_derivative",abs(loss_derivative+a["S"])<2e-7,abs(loss_derivative+a["S"]),2e-7)
    check(f"{j}/{lam}/energy_derivative",abs(energy_derivative-lam*a["S"])<2e-7,abs(energy_derivative-lam*a["S"]),2e-7)
   for delta in [-0.03,0.1]:
    oldlam=max(0.0,lam+delta);old=solve(p,oldlam);d=abs(oldlam-lam)
    loss_error=abs(old["L"]-a["L"]);energy_error=abs(old["E"]-a["E"])
    check(f"{j}/{lam}/{delta}/stale_loss",loss_error<=2*q*d+2e-11,loss_error,2*q*d+2e-11)
    check(f"{j}/{lam}/{delta}/stale_energy",energy_error<=q*abs(oldlam**2-lam**2)+2e-11,energy_error,q*abs(oldlam**2-lam**2)+2e-11)
    residual=old["v"]/q+lam*old["g"]
    limit=old["R"]+math.sqrt(2)*d+2e-12
    check(f"{j}/{lam}/{delta}/stale_residual",np.linalg.norm(residual)<=limit,np.linalg.norm(residual),limit)
    # Independently use the current exact optimum to check the corrected dual lower bound.
    old_lagrangian=old["E"]+lam*old["L"]
    lower=old_lagrangian-q*float(residual@residual)/2
    exact=a["E"]+lam*a["L"]
    check(f"{j}/{lam}/{delta}/dual_lower",lower<=exact+2e-10,lower-exact,2e-10)
   # Perturb exact optimum once to exercise computable inner-residual envelopes.
   perturb=np.arange(len(a["v"]),dtype=float)*0.0007-0.0004
   v=a["v"]+perturb;z=np.asarray(p["z"]);prob=softmax(z+v)
   g=prob-np.eye(len(v))[p["y"]];r=v/q+lam*g;e=q*np.linalg.norm(r)
   gn=np.linalg.norm(g);slo=max(0.,gn-e/2)**2/(1/q+lam/2);shi=min(2*q,q*(gn+e/2)**2)
   check(f"{j}/{lam}/approx_curvature_low",slo<=a["S"]+2e-11,slo-a["S"],2e-11)
   check(f"{j}/{lam}/approx_curvature_high",shi+2e-11>=a["S"],a["S"]-shi,2e-11)
   Lhat=float(logsumexp(z+v)-z[p["y"]]-v[p["y"]])
   check(f"{j}/{lam}/approx_loss_low",max(0.,Lhat-gn*e)<=a["L"]+2e-11,max(0.,Lhat-gn*e)-a["L"],2e-11)
   check(f"{j}/{lam}/approx_loss_high",a["L"]<=Lhat+gn*e+e*e/4+2e-11,a["L"]-(Lhat+gn*e+e*e/4),2e-11)
   rows.append({"problem":j,"lambda":lam,"L":a["L"],"E":a["E"],"S":a["S"],"residual":a["R"]})
 result={"schema":"pft.dense-dual-curvature.synthetic.v1","problem_count":len(PROBLEMS),"points":len(rows),"rows":rows,"checks":checks,"passed":sum(x["pass"] for x in checks),"total":len(checks),"all_pass":all(x["pass"] for x in checks),"scientific_wall_seconds":time.perf_counter()-t,"scientific_cpu_seconds":time.process_time()-c,"model_loads":0,"actual_training_fits":0,"new_population_samples":0,"scope":"finite numerical transcription checks; not outward interval or universal proof","problems":PROBLEMS,"lambdas":LAMBDAS,"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
 raw=(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode()
 (out/"RESULTS.json").write_bytes(raw)
 print(json.dumps({"all_pass":result["all_pass"],"passed":result["passed"],"total":result["total"],"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"scientific_wall_seconds":result["scientific_wall_seconds"],"scientific_cpu_seconds":result["scientific_cpu_seconds"]}))
 if not result["all_pass"]:raise SystemExit(2)
if __name__=="__main__":main()
