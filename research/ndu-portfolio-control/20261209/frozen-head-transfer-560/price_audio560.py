"""Read retained integer samples and exact stored categorical vectors, then price all four cells."""
import csv, hashlib, json, math, sys, time
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
import numpy as np
PHYS=("image","audio","video")
CELLS=("original_1","original_7_8","encoder_1","encoder_7_8")
FIELDS=("Kself","Ktarget","Ktt","R","W","R_sampled","W_sampled","credits","audio_power")
def read(p):return json.loads(p.read_bytes())
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def save(p,obj):
    with p.open("x") as f:json.dump(obj,f,sort_keys=True,allow_nan=False,indent=2);f.write("\n")
def frac(pair):return Fraction(int(pair[0]),int(pair[1]))
def dot(p,q):return float(np.dot(p,q))
def ker(d):
    return np.mean(np.exp(-(d+np.arange(3)[:,None])*np.array([50.,50./9.,.5])[None,:]),axis=1)
def dist(a,b):
    k=0.
    for name in PHYS:
        d=a[name].astype(np.int64,copy=False)-b[name].astype(np.int64,copy=False)
        k+=int((d*d).sum())/(d.size*(32767 if name=="audio" else 255)**2)
    return k
def masses(x,y):return np.array([x*y,x*(1-y)+(1-x)*y,(1-x)*(1-y)])
def recurse(words,z):
    def val(group,h):
        if all(len(words[k])==len(h) for k in group):return math.fsum(z[k] for k in group)/len(group)
        part=defaultdict(list)
        for k in group:
            assert len(words[k])>len(h);part[words[k][len(h)]].append(k)
        assert len({a for a,b in part})==1
        v=math.fsum(len(inds)*val(inds,h+(token,)) for token,inds in part.items())/len(group)
        return v/(1+v/16)
    return val(tuple(range(len(words))),())
def calc(x,probs,words,cost,y,weights,tt):
    pp=ker(dist(*x));mix=masses(*[dot(probs[0][j],probs[1][j]) for j in range(2)])
    kself=dot(pp,mix);ksample=pp[int(np.count_nonzero(x[0]["text"]!=x[1]["text"]))]
    zs=[];zr=[];ks=[];ksr=[];powr=[]
    for a,p,c in zip(x,probs,cost,strict=True):
        q=[];z=[];qr=[];zz=[]
        for b in y:
            k=ker(dist(a,b));i,j=b["text"]
            m=masses(float(p[0][i]),float(p[1][j]));kk=int(np.count_nonzero(a["text"]!=b["text"]))
            it=1/(1+k+(190-c)/760);q.append(dot(k,m));z.append(dot(it,m));qr.append(float(k[kk]));zz.append(float(it[kk]))
        ks.append(dot(weights,q));ksr.append(dot(weights,qr));zs.append(dot(weights,z));zr.append(dot(weights,zz))
        powr.append(float(np.mean(np.square(a["audio"].astype(float)/32767.))))
    kt=sum(ks)/2
    return dict(Kself=kself,Ktarget=kt,Ktt=tt,R=tt+kself-2*kt,W=recurse(words,zs),R_sampled=tt+ksample-sum(ksr),W_sampled=recurse(words,zr),credits=sum(cost)/len(cost),z=zs,z_sampled=zr,Ktargets=ks,audio_power=sum(powr)/2)
def job(root,out):
    producer=read(root/"RESULT.json");assert producer["selected_paths"]==2240 and producer["source_paths"]==4480
    assert digest(root/"POSTERIOR.json")=="c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23"
    out.mkdir();post=read(root/"POSTERIOR.json")["groups"];tot=[]
    with np.load(root/"targets.npz") as f:targets=[{k:f[k][i].copy() for k in f} for i in range(64)]
    gram=np.empty((64,64))
    for i in range(64):
        for j in range(i+1):gram[i,j]=gram[j,i]=ker(dist(targets[i],targets[j]))[int(np.count_nonzero(targets[i]["text"]!=targets[j]["text"]))]
    absmax=0.; summary=[];byrow=[]
    for i,g in enumerate(post):
        name=f"group-{i:03d}";d=root/"groups"/name;old=read(root/"original-index"/(name+".json"));bound=read(d/"ORIGINS.json")
        assert digest(d/"TERMINALS.npz")==bound["arrays_sha256"] and len(bound["paths"])==8
        routes={(e["arm"],e["rep"]):e for e in bound["paths"]}
        batch={}
        with np.load(d/"TERMINALS.npz",allow_pickle=False) as f:
            arrays={k:f[k] for k in f}
        ids=[v["representative_config_id"] for v in g["observable_law"]];q=[frac(v["weight"]) for v in g["observable_law"]];assert sum(q)==1
        w=np.array(q,dtype=float);tt=dot(w,gram[np.ix_(ids,ids)]@w)
        for a in ("original","encoder"):
            refs=[routes[a,j] for j in range(2)]
            hist=[tuple(map(tuple,v["history"])) for v in refs];c=[v["credits"] for v in refs]
            assert len(set(c))==1 and all((len(h),k) in ((0,65),(3,140),(3,155)) for h,k in zip(hist,c))
            outputs=[]
            for variant,reg in (("one","1"),("seven_eighths","7_8")):
                key=a+"_"+reg;x=[];p=[]
                for j in range(2):
                    prefix=f"{a}_{j}_"
                    x.append({k:arrays[prefix+(variant+"_audio" if k=="audio" else k)] for k in ("text",*PHYS)})
                    p.append([arrays[prefix+"p"+str(v)] for v in (0,1)])
                    assert [v.size for v in p[-1]]==[63,17] and all(np.abs(v.sum()-1)<3e-14 for v in p[-1])
                r=calc(x,p,hist,c,[targets[j] for j in ids],w,tt);batch[key]=r;outputs.append(r)
                if variant=="one":
                    oldsc=old["scores"][a]
                    errors=[abs(r[k]-float(oldsc[v])) for k,v in (("R","R_RB"),("R_sampled","R_U"),("credits","credits"))]+[abs(r[k]-1/oldsc[v]) for k,v in (("W","U_RB_plugin"),("W_sampled","U_plugin"))]
                    absmax=max(absmax,*errors);assert max(errors)<3e-12,(i,a,errors)
            ks=outputs[1]["Kself"]-outputs[0]["Kself"];kt=outputs[1]["Ktarget"]-outputs[0]["Ktarget"];delta=outputs[1]["R"]-outputs[0]["R"]
            assert abs(ks-2*kt-delta)<2e-15
            byrow.append([i,g["group_id"],g["mask"],str(frac(g["input_mass"])),a,ks,kt,delta,outputs[1]["W"]-outputs[0]["W"],outputs[1]["audio_power"]-outputs[0]["audio_power"]])
        summary.append({"id":i,"group":g["group_id"],"mask":g["mask"],"weight":g["input_mass"],"scores":batch})
    assert len(summary)==560 and len(byrow)==1120 and sum(frac(g["weight"]) for g in summary)==1
    def agg(rs):
        ws=[frac(v["weight"]) for v in rs];mass=sum(ws);w=[float(v/mass) for v in ws]
        cells={}
        for a in CELLS:
            bb={k:math.fsum(p*r["scores"][a][k] for p,r in zip(w,rs)) for k in FIELDS};bb["U"]=1/bb["W"];bb["U_sampled"]=1/bb["W_sampled"];cells[a]=bb
        contrast={}
        for name,x,y in (("audio_with_original",CELLS[1],CELLS[0]),("audio_with_encoder",CELLS[3],CELLS[2]),("joint_minus_original",CELLS[3],CELLS[0]),("encoder_alone",CELLS[2],CELLS[0]),("encoder_under_audio",CELLS[3],CELLS[1])):
            contrast[name]={k:cells[x][k]-cells[y][k] for k in cells[x]}
        interaction={k:contrast["audio_with_encoder"][k]-contrast["audio_with_original"][k] for k in cells[CELLS[0]]}
        return dict(n=len(rs),mass=str(mass),cells=cells,contrasts=contrast,audio_encoder_interaction=interaction)
    save(out/"GROUP_SCORES.json",summary)
    with (out/"AUDIO_RISK_DECOMPOSITION.csv").open("x") as f:
        ww=csv.writer(f);ww.writerow(("index","group","mask","prior","policy","delta_Kself","delta_Ktarget","delta_R","delta_W","delta_normalized_PCM_energy"));ww.writerows(byrow)
    res=dict(pricing_source=digest(Path(__file__)),original_delivery=digest(root/"RESULT.json"),whole=agg(summary),masks={str(m):agg([v for v in summary if v["mask"]==m]) for m in range(1,16)},max_parent_score_diff=absmax,new_neural_forwards=0)
    save(out/"RESULT.json",res);print(json.dumps(res["whole"]),flush=True)
if __name__=="__main__":job(*(Path(s) for s in sys.argv[1:]))
