"""Reprice 2-draw causal pairs from original packet archives, with no neural inference."""
import hashlib,io,json,math,sys,tarfile
from collections import Counter
from fractions import Fraction
from pathlib import Path
import numpy as np
import torch
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation

SUFFIX={"text":"text.txt","audio":"audio.wav","image":"image.png","video":"video.apng"}
def load(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def checks(x,s):
    if not x:raise ArithmeticError(s)
def vec(a,b):
    distance=0
    for name,scale in (("image",255),("video",255),("audio",32767)):
        diff=a[name].astype(np.int64)-b[name].astype(np.int64)
        distance+=int(np.vdot(diff.ravel(),diff.ravel()))/(diff.size*scale**2)
    return np.mean(np.exp(-np.outer(distance+np.arange(3),[50,50/9,.5])),axis=1)
def masses(a,b):
    return np.array([a*b,a*(1-b)+(1-a)*b,(1-a)*(1-b)])
def hits(a,b):return np.count_nonzero(a["text"]!=b["text"])
def reciprocal(rows,term,prefix=()):
    deeper=[r[0] for r in rows]
    if all(len(h)==len(prefix) for h in deeper):return float(np.mean(term))
    checks(all(len(h)>len(prefix) for h in deeper),"mixed stop/continue in reached node")
    branches={}
    for j,h in enumerate(deeper):branches.setdefault(h[len(prefix)],[]).append(j)
    checks(len({key[0] for key in branches})==1,"policy uses hidden information")
    v=sum(len(ii)*reciprocal([rows[j] for j in ii],np.asarray(term)[ii],prefix+(key,)) for key,ii in branches.items())/len(rows)
    return 1/(1/v+1/16)
def price(rows,targets,weights,tt):
    (h,c,a,pa),(h2,c2,b,pb)=rows
    kp=vec(a,b)
    pp=kp[hits(a,b)]
    pp2=kp@masses(*(np.dot(sa,sb) for sa,sb in zip(pa,pb)))
    pt=pt2=ll=0.; terms=[];terms2=[]
    for hist,price,obs,ps in rows:
        zs=[];zs2=[]
        for t,wt in zip(targets,weights):
            kernel=vec(obs,t);j=hits(obs,t);px,py=(q[int(k)] for q,k in zip(ps,t["text"]))
            prob=masses(px,py);inv=1/(1+kernel+(190-price)/760)
            pt+=wt*kernel[j]/2;pt2+=wt*np.dot(prob,kernel)/2
            zs.append(wt*inv[j]);zs2.append(wt*np.dot(prob,inv))
            ll-=wt*(math.log(px)+math.log(py))/2
        terms.append(sum(zs));terms2.append(sum(zs2))
    return dict(R_U=float(tt+pp-2*pt),R_RB=float(tt+pp2-2*pt2),U_plugin=1/reciprocal(rows,terms),
                U_RB_plugin=1/reciprocal(rows,terms2),text_NLL=ll,credits=(c+c2)/2)
def trace(path,index):
    receipt=path["PATH.json"]
    checks(sha(path["OBSERVATION.npz"])==receipt["observation_npz_sha256"],"observation SHA")
    checks(sha(path["RAW_DECODER.pt"])==receipt["decoder"]["file_sha256"],"decoder SHA")
    for k,name in SUFFIX.items():checks(path["media/"+name]==receipt["media_sha256"][k],"actual media SHA")
    with np.load(io.BytesIO(path["OBSERVATION.npz"]),allow_pickle=False) as d: obs={k:d[k] for k in d.files}
    logits=torch.load(io.BytesIO(path["RAW_DECODER.pt"]),map_location="cpu",weights_only=True)["text"]
    ps=[]
    for z in logits:
        v=z.numpy().ravel();w=np.exp(v-v.max());ps.append(w/w.sum())
    h=tuple(map(tuple,receipt["history_word"]))
    cost=receipt["service_account"]["spent_service_credits"]
    checks(65+sum(40 if a=="shared" else 25 for a,_ in h)==cost,"policy service bill")
    return (h,cost,obs,ps),receipt
def main(folder,targets_root,out):
    posterior=load(targets_root/"POSTERIOR.json")["groups"]
    templates=[read_observation(targets_root/f"templates/config-{i:03d}/media")[0] for i in range(64)]
    gram=np.empty((64,64))
    for i in range(64):
        for j in range(i+1):
            a,b=templates[i],templates[j];gram[i,j]=gram[j,i]=vec(a,b)[hits(a,b)]
    overall=load(folder/"RESULT.json")
    streams=set();total=Counter();worst=0.;records=[]
    for p in sorted(folder.glob("group-*.json")):
        row=load(p);i=row.get("id",row.get("index"));g=posterior[i]
        checks(g["group_id"]==row["group"] and row["prior"]==g["input_mass"],"posterior")
        archive=row["archive"];tarpath=p.with_suffix(".tar.gz")
        checks(tarpath.stat().st_size==archive["bytes"] and digest(tarpath)==archive["sha256"],"archive SHA")
        needed={};n=0;size=0;names=set()
        with tarfile.open(tarpath,"r|gz") as tf:
            for member in tf:
                checks(member.isfile() and member.name not in names,"archive member");names.add(member.name);n+=1;size+=member.size
                parts=member.name.split("/")
                buf=tf.extractfile(member).read();checks(len(buf)==member.size,"archive short member")
                if member.name=="SCORE.json":checks(json.loads(buf)=={k:v for k,v in row.items() if k!="archive"},"embedded score")
                if len(parts)<3 or not parts[0].startswith("rep-"):continue
                rep,arm=parts[:2];leaf="/".join(parts[2:]);dest=needed.setdefault((rep,arm),{})
                if leaf=="PATH.json":dest[leaf]=json.loads(buf)
                elif leaf in ("OBSERVATION.npz","RAW_DECODER.pt"):dest[leaf]=buf
                elif leaf.startswith("media/"):dest[leaf]=sha(buf)
        checks(n==archive["members"] and size==archive["raw_bytes"],"archive physical counts")
        ids=[z["representative_config_id"] for z in g["observable_law"]]
        wt=np.array([float(Fraction(*map(int,z["weight"]))) for z in g["observable_law"]])
        tt=float(wt@gram[np.ix_(ids,ids)]@wt)
        delivery={};costs={};local={};src=[templates[z] for z in ids]
        for arm,k in row["choices"].items():
            paired=[]
            for j in range(2):
                sample,receipt=trace(needed[f"rep-{j:02d}",arm],i)
                paired.append(sample)
                seed=json.dumps(receipt["owned_streams"],sort_keys=True)
                keys=(j,k)
                if keys in delivery:checks(delivery[keys]==receipt["media_sha256"],"common configuration delivery")
                delivery[keys]=receipt["media_sha256"]
                if j in costs:checks(costs[j]==seed,"unpaired seeds")
                costs[j]=seed
            metrics=price(paired,src,wt,tt)
            for key,v in metrics.items():worst=max(worst,abs(v-row["scores"][arm][key]))
            local[arm]=metrics
        checks(len(set(costs.values()))==2 and streams.isdisjoint(costs.values()),"reused fresh seed cluster");streams.update(costs.values())
        total.update(dict(group=1,path=len(needed),media=4*len(needed),files=n,raw_bytes=size,compressed_bytes=archive["bytes"]))
        records.append((float(Fraction(*map(int,row["prior"]))),local))
        if total["group"]%80==0:print("repriced",total["group"],flush=True)
    checks(worst<2e-11 and total["path"]==overall["actual_paths"] and total["media"]==overall["actual_media"],"cohort readout")
    scale=sum(p for p,_ in records)
    arms={}
    for a in records[0][1]:
        m={k:sum(p*r[a][k] for p,r in records)/scale for k in ("R_U","R_RB","text_NLL","credits")}
        for k,v in (("U","U_plugin"),("U_RB","U_RB_plugin")):m[k]=scale/sum(p/r[a][v] for p,r in records)
        original=overall["all"].get("strategies",overall["all"].get("arms"))[a]
        checks(max(abs(v-original[k]) for k,v in m.items())<2e-11,"aggregate");arms[a]=m
    with out.open("x") as f:
        json.dump({"counts":dict(total),"unique_seeds":len(streams),"prior":scale,"max_group_score_error":worst,
          "all":arms,"original_result_sha256":digest(folder/"RESULT.json"),"neural_calls":0,"optimizer_calls":0},f,indent=2)
        f.write("\n")
    print(dict(total),worst,flush=True)
if __name__=="__main__":main(*(Path(x) for x in sys.argv[1:]))
