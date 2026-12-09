import csv
import hashlib
import math
from collections import Counter
import numpy as np
from base import AUDIO, DATA, KDEN, OLD, OUT, Q, cat, chk, inputs_manifest, read, sha, uniform, write

def main():
    pub=OUT/"allowed-inputs";pub.mkdir();nlabel=0
    source=DATA/"POSTERIOR.json"
    chk(sha(source)=="c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23","Original finite law changed")
    post=read(source);gr=post["groups"];pro=post["projections"]
    chk(len(gr)==560 and len(pro)==960 and len({g['public_sha256'] for g in gr})==560,"Bad public population")
    lookup={g["group_id"]:i for i,g in enumerate(gr)}
    allg=[]
    assigned=[-1]*560
    for m in range(1,16):
        ids=[i for i,g in enumerate(gr) if g['mask']==m]
        def order(i):
            s=gr[i]["public_sha256"]
            return hashlib.sha256(("hepta-template-split-v1/"+s).encode()).digest(),s
        for rank,i in enumerate(sorted(ids,key=order)):assigned[i]=(rank+m)%5
    for i,g in enumerate(gr):
        chk(assigned[i]>=0,"No fold")
        allg.append({"id":i,"group_id":g["group_id"],"public_sha256":g["public_sha256"],"mask":g["mask"],"p":g["input_mass"],"fold":assigned[i]})
    assignment=[{"mask":x["mask"],"group":lookup[x["group_id"]],"outer_test_fold":assigned[lookup[x["group_id"]]]} for x in pro]
    write(pub/"PUBLIC_GROUPS.json",allg);write(pub/"PROJECTED_INPUT_FOLDS.json",assignment)
    for snap in ("initial","final"):
        src=OLD/"actual-encoder"/("slot-00-"+snap+"-groups.npy")
        ref=next(x for x in read(OLD/"actual-encoder/ENCODER_RESULT.json")["checkpoints"] if x["key"]=="slot-00-"+snap)
        chk(sha(src)==ref["group_contexts_sha256"],"Frozen encoder mismatch");(pub/(snap+".npy")).write_bytes(src.read_bytes())
    fp=AUDIO/"features/FEATURES.json"
    chk(sha(fp)=="bb82d7c07e85bc205ae71ac8a7a2678da8a8c58a978cba20dffa29a596cc42ff","Public audio view changed")
    features=read(fp)
    chk(features["group_ids"]==[g["group_id"] for g in gr],"Feature/group mismatch")
    write(pub/"PUBLIC_AUDIO.json",{"views":[{"samples":x["masked_wave_n"],"d":x["wave_d"],"mask":x["mask_mean"]} for x in features["unique_views"]],"group_view":features["group_view_ids"]})
    kg=DATA/"TARGET_GRAM.json";chk(sha(kg)=="b8f441541a8d5aff1e49eb43cf8442f124f55f88a0ca74f2c005d155d6d89f8f","Wrong original delivery kernel")
    K=np.empty((64,64),np.float64)
    for row in read(kg):
        i,j=row["left"],row["right"];a,b=[Q(*map(int,row[k])) for k in ("lower","upper")]
        K[i,j]=K[j,i]=float((a+b)/2)
    np.save(pub/"OUTPUT_KERNEL.npy",K)
    for rep in range(4):
        for outer in range(5):
            for role in ("FIT","DEV"):
                rows=[]
                for i,g in enumerate(gr):
                    fold=assigned[i];eligible=(fold not in (outer,(outer+1)%5)) if role=="FIT" else fold==(outer+1)%5
                    if not eligible:continue
                    dist=[Q(0)]*64
                    for item in g["observable_law"]:dist[item["representative_config_id"]]=Q(*map(int,item["weight"]))
                    den=math.lcm(*(q.denominator for q in dist));w=[int(q*den) for q in dist];chk(sum(w)==den,"Teacher law invalid")
                    draws=[cat(w,uniform(den,["label",outer,rep,role,g["public_sha256"],k])) for k in range(16)]
                    freq=[0]*64
                    for k in draws:freq[k]+=1
                    rows.append({"group":i,"draws":draws,"counts":freq});nlabel+=len(draws)
                write(pub/f"{role}-{outer}-{rep}.json",rows)
    chk(nlabel==143360,"Wrong number of external observations")
    write(pub/"INPUT_MANIFEST.json",{"files":inputs_manifest(pub),"label_draws":nlabel,"outer_fold_counts":dict(Counter(assigned)),
        "split_sha256":sha(pub/"PUBLIC_GROUPS.json"),"outer_assigned_projection_count":len(assignment),
        "target_law_objects_exported_to_learner":0,"true_global_target_prior_exported":False})
if __name__=="__main__":main()
