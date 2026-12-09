"""Reprice all registered cells by decoding physical media; no producer or first reader imports."""
from pathlib import Path
from fractions import Fraction
from functools import lru_cache
from collections import Counter
import hashlib, io, itertools, json, math, re, sys, wave
import numpy as np
from PIL import Image

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fraction(a):return Fraction(int(a[0]),int(a[1]))
def close(a,b):
    assert abs(a-b)<3e-12,(a,b)
    return abs(a-b)
def main(root,price,output):
    records=read(price/"GROUP_SCORES.json");whole=read(price/"RESULT.json")
    mp=root/"media";post=read(root/"POSTERIOR.json")["groups"];targetpins=read(root/"TARGETS.json")
    @lru_cache(256)
    def decode(k,hh):
        p=mp/hh;b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==hh
        if k=="audio":
            with wave.open(io.BytesIO(b),"rb") as h:
                assert (h.getnchannels(),h.getsampwidth(),h.getframerate(),h.getnframes())==(1,2,2048,1024)
                return np.frombuffer(h.readframes(1024),dtype="<i2").copy()
        if k=="text":
            m=re.fullmatch(rb"action=([0-9]+);sound=([0-9]+)\n",b)
            return np.array([int(z) for z in m.groups()])
        with Image.open(io.BytesIO(b)) as img:
            if k=="image":return np.array(img).transpose(2,0,1)
            frames=[]
            for i in range(img.n_frames):
                img.seek(i);n=int(img.info["duration"]);assert n%120==0 and n>0
                frames.extend([np.array(img.convert("RGB")).transpose(2,0,1)]*(n//120))
            assert len(frames)==4
            return np.stack(frames)
    def decode_all(m):return {k:decode(k,h) for k,h in m.items()}
    # Exact integer distances with one rational roundoff per pair, then stdlib exp.
    def K(a,b):
        d=Fraction(0)
        for k,n in (("image",255),("audio",32767),("video",255)):
            v=np.subtract(a[k],b[k],dtype=np.int64);d+=Fraction(int(np.vdot(v,v)),v.size*n*n)
        return [math.fsum(math.exp(-float((d+j)*c)) for c in (50,Fraction(50,9),Fraction(1,2)))/3 for j in range(3)]
    def integrate(k,u,v,U,V):
        return math.fsum((k[0]*u*v,k[1]*u*(V-v),k[1]*(U-u)*v,k[2]*(U-u)*(V-v)))
    def compose(z,d):return 16*z/(16+d*z)
    def two_history(hist,z):
        depth=len(hist[0]);assert depth==len(hist[1])
        split=next((j+1 for j,(a,b) in enumerate(zip(*hist)) if a!=b),depth)
        return compose(math.fsum(compose(t,depth-split) for t in z)/2,split)
    targets=[decode_all(m) for m in targetpins];tt={}
    def truth(i,j):
        k=tuple(sorted((i,j)))
        if k not in tt:tt[k]=K(targets[i],targets[j])[int(np.count_nonzero(targets[i]["text"]!=targets[j]["text"]))]
        return tt[k]
    count=obs=0;maximum=0.;agg={};masks={};sign=Counter();unique=set()
    for i,(group,row) in enumerate(zip(post,records,strict=True)):
        assert i==row["id"] and row["group"]==group["group_id"]
        rootg=root/"groups"/f"group-{i:03d}";o=read(rootg/"ORIGINS.json")
        orig={(x["arm"],x["rep"]):x for x in o["paths"]};src=root/"original-index"/f"group-{i:03d}.json";assert sha(src)==o["old_result_sha256"]
        ob=read(src); assert all(a["parent_archive"]==ob["archive"]["sha256"] for a in o["paths"])
        w=[float(fraction(x["weight"])) for x in group["observable_law"]];ind=[x["representative_config_id"] for x in group["observable_law"]]
        gtt=math.fsum(x*y*truth(j,k) for x,j in zip(w,ind) for y,k in zip(w,ind))
        with np.load(rootg/"TERMINALS.npz",allow_pickle=False) as ff:
            for policy in ("original","encoder"):
                t=[orig[policy,j] for j in (0,1)];labels=[tuple(map(tuple,r["history"])) for r in t];cost=[r["credits"] for r in t]
                ps=[tuple(ff[f"{policy}_{j}_p{h}"] for h in (0,1)) for j in (0,1)]
                ptotal=[[math.fsum(u) for u in p] for p in ps]
                for mode,key in (("old_media",policy+"_1"),("new_media",policy+"_7_8")):
                    rr=row["scores"][key];o1=[decode_all(v[mode]) for v in t]
                    for v in t:
                        unique.update(v[mode].values())
                        assert all(v["old_media"][k]==v[mode][k] for k in ("image","video","text"))
                    for j,b in enumerate(o1):
                        for k,a in b.items():
                            prefix=f"{policy}_{j}_";n=(("one" if mode=="old_media" else "seven_eighths")+"_audio") if k=="audio" else k
                            assert np.array_equal(a,ff[prefix+n]);obs+=1
                    kpp=K(*o1)
                    ppdot=[math.fsum(float(x)*float(y) for x,y in zip(ps[0][j],ps[1][j])) for j in (0,1)]
                    rpp=integrate(kpp,*ppdot,*[ptotal[0][j]*ptotal[1][j] for j in (0,1)])
                    rb_target=[];zs=[]
                    for j,d in enumerate(o1):
                        kv=[];zz=[]
                        for h in ind:
                            target=targets[h];kc=K(d,target);u,v=[ps[j][k][target["text"][k]] for k in (0,1)]
                            kv.append(integrate(kc,u,v,*ptotal[j]))
                            zz.append(integrate([1/(1+a+(190-cost[j])/760) for a in kc],u,v,*ptotal[j]))
                        rb_target.append(math.fsum(v*k for v,k in zip(w,kv)));zs.append(math.fsum(v*k for v,k in zip(w,zz)))
                    kt=math.fsum(rb_target)/2;W=two_history(labels,zs);R=gtt+rpp-2*kt
                    for a,b in [(rr["Kself"],rpp),(rr["Ktarget"],kt),(rr["Ktt"],gtt),(rr["R"],R),(rr["W"],W),*zip(rr["z"],zs)]: maximum=max(maximum,close(a,b))
                    for k,v in dict(Kself=rpp,Ktarget=kt,Ktt=gtt,W=W,R=R).items():
                        agg.setdefault((key,k),[]).append(float(fraction(row["weight"]))*v)
                        masks.setdefault((row["mask"],key,k),[]).append((fraction(row["weight"]),v))
                    count+=1
                delta=row["scores"][policy+"_7_8"]["R"]-row["scores"][policy+"_1"]["R"];sign[policy+("_R_decreased" if delta<0 else "_R_increased" if delta>0 else "_R_equal")]+=1
    for (k,field),values in agg.items():maximum=max(maximum,close(math.fsum(values),whole["whole"]["cells"][k][field]))
    for (m,k,field),pairs in masks.items():
        w=sum(p for p,v in pairs);maximum=max(maximum,close(math.fsum(float(p/w)*v for p,v in pairs),whole["masks"][str(m)]["cells"][k][field]))
    assert count==2240 and obs==17920 and len(records)==560
    res={"status":"passed","group_cell_prices":count,"delivered_modality_array_checks":obs,"groups":len(records),"recovered_masks":15,"distinct_touched_student_media":len(unique),"direction":dict(sign),"maximum_cross_implementation_error":maximum,"actual_probability_mass_model":"frozen loss ignores floating mass defect; reader uses actual head masses for all four match patterns; differences within recorded maximum","terminal_score":"common-prefix closed composition, per stored physical branch","source":sha(Path(__file__)),"producer":sha(root/"RESULT.json"),"independently_priced_file":sha(price/"RESULT.json"),"new_neural_or_gradient_calls":0}
    with output.open("x") as f:json.dump(res,f,indent=2,sort_keys=True);f.write("\n")
    print(json.dumps(res),flush=True)
if __name__=="__main__":main(*(Path(v) for v in sys.argv[1:]))
