import csv
import gzip
import math
from collections import Counter

import numpy as np

from base import ARMS, D, DATA, KDEN, OUT, Q, chk, read, sha, write

def interval(lo,hi):
    return {"lower":str(lo),"upper":str(hi),"midpoint_decimal":float((lo+hi)/2)}
def main():
    pr=OUT/"frozen-predictions";delivery=OUT/"delivered";out=OUT/"evaluation";out.mkdir()
    seal=read(pr/"PREDICTIONS_SEALED.json"); delivered=read(delivery/"DELIVERY_SEALED.json")
    chk(delivered["draws"]==11200 and sha(delivery/"DELIVERIES.csv")==delivered["delivery_ledger_sha256"] and sha(pr/"PREDICTIONS.npy")==delivered["frozen_probabilities_sha256"]==seal["file_sha256"]["PREDICTIONS.npy"],"Prediction or raw-delivery seal incomplete")
    chk(sha(DATA/"POSTERIOR.json")=="c0694c7a2a2644408be884d76d64ee137238bf81291f3bf9264b4e309f381c23","Changed TEST oracle")
    groups=read(DATA/"POSTERIOR.json")["groups"];pub=read(OUT/"allowed-inputs/PUBLIC_GROUPS.json")
    chk([g["group_id"] for g in groups]==[g["group_id"] for g in pub],"Held-out cases misbound")
    gram=read(DATA/"TARGET_GRAM.json");chk(sha(DATA/"TARGET_GRAM.json")=="b8f441541a8d5aff1e49eb43cf8442f124f55f88a0ca74f2c005d155d6d89f8f","Wrong TEST kernel")
    mat=np.zeros((64,64),dtype=object);max_width=0
    for row in gram:
        i,j=row["left"],row["right"];lo,hi=[Q(*map(int,row[k]))*KDEN for k in ("lower","upper")]
        chk(lo.denominator==hi.denominator==1,"Kernel bound off-grid");mat[i,j]=mat[j,i]=int(lo+hi);max_width=max(max_width,int(hi-lo))
    probs=np.load(pr/"PREDICTIONS.npy");chk(probs.shape==(4,5,560,64) and (probs.sum(axis=-1)==D).all(),"Bad forecast population")
    masks=[0]+list(range(1,16));masses={m:Q(0) for m in masks}
    totals={(rep,arm,m):[Q(0),Q(0)] for rep in range(4) for arm in ARMS for m in masks}
    n=0
    with gzip.open(out/"PER_GROUP_RISKS.csv.gz","xt",newline="") as f:
        w=csv.writer(f);w.writerow(["rep","group","outer_test","mask","arm","mass","mmd2_lower","mmd2_upper"])
        for i,g in enumerate(groups):
            m=g["mask"];prior=Q(*map(int,g["input_mass"]));masses[m]+=prior;masses[0]+=prior
            true=[Q(0)]*64
            for rr in g["observable_law"]:true[rr["representative_config_id"]]=Q(*map(int,rr["weight"]))
            chk(sum(true)==1,"Invalid full target distribution")
            den=math.lcm(D,*(z.denominator for z in true));rhs=np.array([int(z*den) for z in true],dtype=object)
            for rep in range(4):
                for a,arm in enumerate(ARMS):
                    v=probs[rep,a,i].astype(object)*(den//D)-rhs
                    chk(sum(v)==0,"Difference mass not zero")
                    c=int(v@(mat@v));err=max_width*int(sum(abs(k) for k in v))**2;scale=2*KDEN*den**2
                    lo=max(Q(0),Q(c-err,scale));hi=Q(c+err,scale);chk(0<=lo<=hi,"MMD negative or inverted")
                    for mask in (0,m):
                        totals[rep,arm,mask][0]+=prior*lo;totals[rep,arm,mask][1]+=prior*hi
                    w.writerow((rep,i,pub[i]["fold"],m,arm,str(prior),str(lo),str(hi)));n+=1
    chk(n==11200 and masses[0]==1 and all(masses[k]==Q(1,15) for k in range(1,16)),"Incorrect public weighting")
    absrisk=[];contrasts=[]
    for rep in list(range(4))+["mean_over_four"]:
        for mask in masks:
            est={}
            for arm in ARMS:
                reps=list(range(4)) if rep=="mean_over_four" else [rep]
                lo=sum(totals[r,arm,mask][0] for r in reps)/(len(reps)*masses[mask]);hi=sum(totals[r,arm,mask][1] for r in reps)/(len(reps)*masses[mask])
                est[arm]=(lo,hi)
                absrisk.append({"rep":rep,"mask":mask,"arm":arm,"risk":interval(lo,hi)})
            for a,b in [("initial_40","initial_32"),("final_40","final_32")]+[(a,"fit_prior") for a in ARMS[1:]]:
                lo=est[a][0]-est[b][1];hi=est[a][1]-est[b][0]
                contrasts.append({"rep":rep,"mask":mask,"left":a,"right":b,"risk_difference":interval(lo,hi),"direction":"improves" if hi<0 else ("worsens" if lo>0 else "unresolved")})
    write(out/"ABSOLUTE.json",absrisk);write(out/"CONTRASTS.json",contrasts)
    rawchoices=read(pr/"CHOICES.json");counts={a:dict(Counter(v["selected_h"] for v in rawchoices if v["arm"]==a)) for a in ARMS[1:]}
    write(out/"RESULTS.json",{"status":"complete","registered_finite_catalog_only":True,"n_public_groups":560,"n_projected_inputs":960,"no_group_in_multiple_roles_of_a_fold":True,"n_label_draws":143360,
        "total_heldout_predictor_group_replicates":n,"delivered_bundles":delivered["draws"],"delivered_files":delivered["media_files"],"n_source_templates":64,"masks":15,"replicates":4,
        "neural_generation_or_autograd_or_updates":0,"full_conditional_joint_evaluation":True,"per_arm_bandwidth_choices":counts,
        "new_fit_public_audio_rank_each_fold":[x["fit_landmarks"]["rank"] for x in read(pr/"MODELS.json")],"all_files":{x.name:sha(x) for x in out.iterdir() if x.is_file()},
        "overall_mean_risks":{x["arm"]:x["risk"]["midpoint_decimal"] for x in absrisk if x["mask"]==0 and x["rep"]=="mean_over_four"},
        "overall_paired":[r for r in contrasts if r['rep']=="mean_over_four" and r['mask']==0],
        "descriptive_only":"Exact kernel-evaluation bounds for the registered finite conditional source after observing its public-audio issue; four label-panels do not certify new-world generalization."})
if __name__=="__main__":main()
