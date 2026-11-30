from pathlib import Path
import argparse,sys,json
import numpy as np
a=argparse.ArgumentParser();a.add_argument("resolution",type=Path);a.add_argument("--out",type=Path,default=Path("stress.json"));v=a.parse_args()
sys.path.insert(0,str(v.resolution.resolve()))
from resolution import grid,step_matrices,W,S,DT
from scipy.special import ndtr
def stable(g,mu,d):
    edge=np.r_[0.,(g[:-1]+g[1:])/2,np.inf]
    x=(g-d)[:,None];positive=x>0;x=np.maximum(x,0.)
    def weight(z):
        a=z[:,:-1];b=z[:,1:]
        return np.where(a+b>0,ndtr(-a)-ndtr(-b),ndtr(b)-ndtr(a))
    return np.maximum((weight((edge-x-mu*DT)/W)-np.exp(-2*mu*x/S**2)*weight((edge+x-mu*DT)/W))*positive,0.)
from fast import transition
rng=np.random.default_rng(11524);rows=[]
for k,last in [(1,.56),(2,1.16),(4,2.06)]:
    g=grid(k,last)
    for j in range(64):
        mu=rng.uniform(-1.0,.55,10);wall=rng.uniform(-.36,.36,10)
        p=rng.dirichlet(np.full(len(g),.35),size=10)
        fp,fh,neg=transition(p,mu,wall,g)
        for i in range(10):
            K,F=step_matrices(g,mu[i],wall[i]);direct=p[i]@K
            rows.append([k,float(abs(fp[i]-direct).max()),abs(fh[i]-p[i]@F),neg,float(abs(fp[i]-p[i]@stable(g,mu[i],wall[i])).max())])
r=np.asarray(rows);summary={"trials":len(r),"worst_absolute_positive_port_error":r[:,1].max(),
    "worst_hit_error":r[:,2].max(),"worst_stable_dense_error":r[:,4].max(),"max_fft_preclamp_negative":r[:,3].max(),
    "specification":"native matrix vs FFT, reserve mixture with Dirichlet(.35), drift [-1,.55], wall jumps [-.36,.36]"}
v.out.write_text(json.dumps(summary,indent=2)+"\n");print(summary)
