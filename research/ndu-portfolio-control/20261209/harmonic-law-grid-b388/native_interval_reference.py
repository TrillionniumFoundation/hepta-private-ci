"""Independent exact-grid certification from WAV, PNG, APNG and literal text, without solver imports."""
import csv, hashlib, io, json, math, re, sys, wave
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image
G=2**224
def jread(p):return json.loads(p.read_bytes())
def fpair(v):return F(int(v[0]),int(v[1]))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def down(x):return (x.numerator*G)//x.denominator
def up(x):return -down(-x)
def interval(x,y):return down(x),up(y)
def inv(x,d):return interval(1/(F(1,x[0])*G+d),1/(F(1,x[1])*G+d))
def mixed(co,iv):
    # Signed dot product enclosing both extrema with no PSD assumption on rounded Gram entries.
    a=sum(p*F(v[p<0],G) for p,v in zip(co,iv,strict=True));b=sum(p*F(v[p>=0],G) for p,v in zip(co,iv,strict=True))
    return interval(a,b)
def check_overlap(ours,peer,Q):
    assert F(ours[0],G)<=F(peer[1],Q) and F(peer[0],Q)<=F(ours[1],G)
@lru_cache(None)
def expneg(x):
    if not x:return G,G
    y=x/1024;assert 0<y<F(1,2)
    # Taylor terms are nonincreasing, Sum_51 <= e^-y <= Sum_50. y rational; directed fixed-grid term recurrence.
    t=(G,G);acc=(G,G);even=None
    for k in range(1,52):
        a=y.numerator;b=y.denominator*k;t=(t[0]*a//b,-((-t[1]*a)//b))
        acc=(acc[0]-t[1],acc[1]-t[0]) if k%2 else (acc[0]+t[0],acc[1]+t[1])
        if k==50:even=acc[1]
    lo,hi=max(0,acc[0]),min(G,even)
    for _ in range(10):lo,hi=lo*lo//G,-((-hi*hi)//G)
    return lo,hi
def decode(media,pin):
    p=media/pin;bb=p.read_bytes();assert hashlib.sha256(bb).hexdigest()==pin
    return bb
def read_output(root,refs):
    with wave.open(io.BytesIO(decode(root,refs["audio"])),"rb") as f:
        assert (f.getframerate(),f.getnframes(),f.getsampwidth(),f.getnchannels())==(2048,1024,2,1)
        aud=np.frombuffer(f.readframes(1024),"<i2").astype(np.int64)
        assert np.max(np.abs(aud))<=32767
    rgb=[]
    for k in ("image","video"):
        with Image.open(io.BytesIO(decode(root,refs[k]))) as h:
            pieces=[]
            for i in range(h.n_frames):
                h.seek(i);a=np.array(h.convert("RGB"),dtype=np.int64).transpose(2,0,1)
                d=h.info.get("duration",120);assert d>0 and d%120==0
                pieces.extend([a]*int(d/120))
            assert len(pieces)==(1 if k=="image" else 4)
            rgb.append(np.stack(pieces))
    m=re.fullmatch(rb"action=(\d+);sound=(\d+)\n",decode(root,refs["text"]));text=tuple(map(int,m.groups()))
    return [rgb[0].ravel(),aud,rgb[1].ravel()],text
def execute(inp,reported,output):
    source=jread(reported/"RESULT.json");decs=jread(reported/"DECISIONS.json");law=jread(inp/"POSTERIOR.json")["groups"];refs=jread(inp/"TARGETS.json")
    assert len(refs)==64 and len(law)==len(decs)==560 and len({x["public_sha256"] for x in law})==560
    qd=int(source["denominator"]);a=[read_output(inp/"media",r) for r in refs]
    # Verify full physical equality to the arrays in the other reader in the same orientation.
    with np.load(inp/"targets.npz",allow_pickle=False) as z:
        for j,(v,t) in enumerate(a):
            assert tuple(z["text"][j])==t
            for k,b in zip(("image","audio","video"),v):assert np.array_equal(z[k][j].ravel(),b)
    kernel={};dist={};terminal={};pair_count=0
    with (reported/"GRAM.csv").open() as f:
        for row in csv.DictReader(f):
            i,j=int(row["i"]),int(row["j"]);assert 0<=j<=i<64 and (i,j) not in kernel
            xi,ti=a[i];xj,tj=a[j]
            d=F(sum(int(b!=c) for b,c in zip(ti,tj)))
            for u,v,m in zip(xi,xj,(255,32767,255)):
                # Integer norms and dot product instead of squaring differences.
                n=int(u@u)+int(v@v)-2*int(u@v);d+=F(n,len(u)*m*m)
            assert d==F(row["squared_distance"]) and 0<=d<=8 and (i==j)==(not d)
            bands=[expneg(d*b) for b in (F(1,2),F(50,9),F(50))];k=(sum(z[0] for z in bands)//3,-((-sum(z[1] for z in bands))//3))
            check_overlap(k,tuple(int(row[s]) for s in ("kernel_low","kernel_high")),qd)
            c=F(81,76);z=interval(1/(c+F(k[1],G)),1/(c+F(k[0],G)))
            for key in ((i,j),(j,i)):dist[key]=d;kernel[key]=k;terminal[key]=z
            pair_count+=1
    assert len(kernel)==4096 and pair_count==2080
    allrows=[];origins=[];tested=0;ties=0;maxwidth=F(0)
    with (reported/"ALL_35840_TERMINALS.csv").open() as fp:
        it=csv.DictReader(fp)
        for i,(group,picked) in enumerate(zip(law,decs,strict=True)):
            weights={b["representative_config_id"]:fpair(b["weight"]) for b in group["observable_law"]};assert sum(weights.values())==1
            proper=fpair(group["input_mass"]);assert picked["public_sha256"]==group["public_sha256"]
            values=[];keys=[]
            for j in range(64):
                row=next(it);assert (int(row["group"]),int(row["j"]))==(i,j)
                z=mixed(weights.values(),[terminal[j,t] for t in weights]);w=inv(z,F(3,16));qk=mixed(weights.values(),[kernel[j,t] for t in weights])
                for local,prefix in ((z,"z"),(w,"W"),(qk,"K_Q")):check_overlap(local,[int(row[prefix+"_low"]),int(row[prefix+"_high"])],qd)
                sig=Counter()
                for t,b in weights.items():sig[dist[j,t]]+=b
                keys.append(tuple(sorted(sig.items())));values.append(w);tested+=1;maxwidth=max(maxwidth,F(w[1]-w[0],G))
            best=sorted(range(64),key=lambda j:(values[j][1],j))[0];eq=[j for j in range(64) if keys[j]==keys[best]];j=min(eq)
            assert all(values[j][1]<values[h][0] for h in range(64) if h not in eq) and picked["j"]==j and picked["all_exact_minimizers"]==eq
            ties+=len(eq)>1
            # Full signed quadratic over (onehot(selected) - posterior), including all off-diagonal terms.
            d={o:-b for o,b in weights.items()};d[j]=d.get(j,0)+1
            signed=[(pa*pb,kernel[a,b]) for a,pa in d.items() for b,pb in d.items() if pa*pb]
            risk=mixed([v[0] for v in signed],[v[1] for v in signed]);honest=mixed(weights.values(),[values[j] for j in weights]);tt=mixed([p*q for p in weights.values() for q in weights.values()],[kernel[a,b] for a in weights for b in weights])
            for new,label in ((risk,"optimal_R"),(honest,"calibrated_W"),(values[j],"optimal_W"),(tt,"Ktt")):check_overlap(new,picked[label],qd)
            orig=group["target_pair_kernel_expectation"];assert F(tt[0],G)<=fpair(orig["upper"]) and fpair(orig["lower"])<=F(tt[1],G)
            allrows.append({"group":i,"best":j,"optimal_R":risk,"optimal_W":values[j],"calibrated_W":honest,"mask":group["mask"],"px":group["input_mass"]})
        assert next(it,None) is None
    def reduce(rows,data):
        ps=[fpair(x["px"]) for x in rows];pp=sum(ps);ps=[p/pp for p in ps];res={k:mixed(ps,[x[k] for x in rows]) for k in ("optimal_R","optimal_W","calibrated_W")}
        for n in ("optimal","calibrated"):
            pair=res[n+"_W"];res[n+"_U"]=interval(F(G,pair[1]),F(G,pair[0]))
        for k,v in res.items():check_overlap(v,data[k],qd)
        return res
    assert sum(fpair(v["px"]) for v in allrows)==1 and tested==35840
    whole=reduce(allrows,source["whole"]);masks={m:reduce([a for a in allrows if a["mask"]==m],source["masks"][str(m)]) for m in range(1,16)}
    result={"passed":True,"scope":"Outward 224-bit alternating-Taylor witness from actual codec bytes. Complete discrete oracle with free public choice of retained terminal then cheapest three actions, conditionally independent external truth.","actual_codecs":256,"complete_distinct_templates":64,"actual_target_media_blobs":len(set().union(*(v.values() for v in refs))),"pairs":pair_count,"candidates":tested,"groups":560,"conditional_laws_with_multiple_equal_minimizers":ties,"max_single_terminal_enclosure":str(maxwidth),"denominator":str(G),"whole":whole,"mask":masks,"reference_results":sha(reported/"RESULT.json"),"primary_all_cells":sha(reported/"ALL_35840_TERMINALS.csv"),"primary_gram":sha(reported/"GRAM.csv"),"primary_decisions":sha(reported/"DECISIONS.json"),"checked_caps":[[str(rho),F(whole["optimal_R"][1],G)<=rho] for rho in (F(13,20),F(7,10))],"source_sha256":sha(Path(__file__))}
    with output.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print("PASS",sha(output),tested)
if __name__=="__main__":execute(*(Path(v) for v in sys.argv[1:]))
