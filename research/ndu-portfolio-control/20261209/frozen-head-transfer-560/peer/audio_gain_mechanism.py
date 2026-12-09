"""Paired integer PCM identities and exact three-band change decomposition over the fixed study."""
import csv, json, math, hashlib, sys
from fractions import Fraction
from pathlib import Path
import numpy as np
def read(p):return json.loads(p.read_bytes())
def frac(x):return Fraction(int(x[0]),int(x[1]))
def main(raw,prices,out):
    records=read(prices/"GROUP_SCORES.json");groups=read(raw/"POSTERIOR.json")["groups"];prior=[frac(r["weight"]) for r in records]
    with np.load(raw/"targets.npz") as z:target=[{k:z[k][i] for k in z} for i in range(64)]
    n=1024*32767**2;r=np.array([50.,50/9,.5]);qband={}
    def triple(a,b,dp,dq,u,v):
        # Exact difference of integer squared PCM distances; no lossy equality on the sign.
        e=np.subtract(a["audio"],b["audio"],dtype=np.int64);h=np.subtract(dp,dq,dtype=np.int64)
        ii=int(2*(e@h)+h@h);assert ii==int(((e+h)@(e+h))-(e@e))
        dist=float((e@e)/n)
        for k in ("image","video"):
            z=np.subtract(a[k],b[k],dtype=np.int64).ravel();dist+=float((z@z)/(z.size*255**2))
        # E[exp(-r*d_text)] for independently integrated terminal heads, 0/1 mismatch per head.
        mt=(u+(1-u)*np.exp(-r))*(v+(1-v)*np.exp(-r))
        dk=mt*np.exp(-r*dist)*np.expm1(-r*(ii/n))/3
        return ii,dk
    mx=0.;zero=np.zeros(1024,dtype=np.int64);rows=[]
    for i,(g,row) in enumerate(zip(groups,records,strict=True)):
        law=g["observable_law"];j=[v["representative_config_id"] for v in law];w=np.array([float(frac(v["weight"])) for v in law])
        with np.load(raw/"groups"/f"group-{i:03d}"/"TERMINALS.npz") as f:ds={k:f[k] for k in f}
        for arm in ("original","encoder"):
            x=[];d=[];p=[]
            for k in (0,1):
                s=f"{arm}_{k}_";obs={m:ds[s+m] for m in ("image","video")};obs["audio"]=ds[s+"one_audio"];x.append(obs)
                d.append(np.subtract(ds[s+"seven_eighths_audio"],obs["audio"],dtype=np.int64))
                p.append([ds[s+"p0"],ds[s+"p1"]])
            I,dk=triple(*x,*d,*[float(p[0][k]@p[1][k]) for k in (0,1)])
            dt=0.;dd=np.zeros(3)
            for a,di,pp in zip(x,d,p):
                for ix,ww in zip(j,w):
                    z=target[ix];nn,kl=triple(a,z,di,zero,*[float(pp[q][z["text"][q]]) for q in (0,1)])
                    dt+=ww*nn/(2*n);dd+=ww*kl/2
            one=row["scores"][arm+"_1"];new=row["scores"][arm+"_7_8"];A=new["Kself"]-one["Kself"];B=new["Ktarget"]-one["Ktarget"]
            mx=max(mx,abs(A-sum(dk)),abs(B-sum(dd)),abs(new["R"]-one["R"]-sum(dk-2*dd)))
            rows.append([i,arm,int(g["mask"]),str(prior[i]),I/n,dt,*dk,*dd,*(dk-2*dd)])
    assert mx<2e-13 and len(rows)==1120
    out.mkdir();path=out/"SOURCE_BANDS.csv"
    with path.open("x") as f:
        cw=csv.writer(f);cw.writerow(["group","arm","mask","prior","delta_pair_audio_MSE","delta_target_audio_MSE",*[f"{p}_b{b}" for p in ("delta_self","delta_target","delta_R") for b in ("0.1","0.3","1")]]);cw.writerows(rows)
    cols=["pair_audio_MSE","target_audio_MSE","Kself_b01","Kself_b03","Kself_b1","Ktarget_b01","Ktarget_b03","Ktarget_b1","delta_R_b01","delta_R_b03","delta_R_b1"]
    aggregate={a:{c:math.fsum(float(Fraction(x[3]))*x[k] for x in rows if x[1]==a) for k,c in enumerate(cols,4)} for a in ("original","encoder")}
    res={"complete":True,"registered_paths_and_choices_unchanged":True,"scope":"Post hoc mechanistic read of the same fixed native outputs with both categorical heads integrated; not additional independent deployment.","max_absolute_three_band_vs_primary_difference":mx,"rows":len(rows),"aggregate":aggregate,"source":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"csv":hashlib.sha256(path.read_bytes()).hexdigest()}
    (out/"RESULT.json").write_text(json.dumps(res,indent=2,sort_keys=True)+"\n");print(json.dumps(res))
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
