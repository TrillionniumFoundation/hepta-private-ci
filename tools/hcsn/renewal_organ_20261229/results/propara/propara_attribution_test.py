"""No blind files. Test fixed groupings on training rows and synthetic output arrays only."""
import argparse,os
from pathlib import Path
from propara_attribution import (training,analyze,check_against_main,PER_ARM,PER_PAIR,PER_TRIPLE,COMMON,site_region)
from propara_score import eval_arm,compare
from propara_grid import check,write,jsonb,denominators

def simulate(items):
    p={"baseline":[],"candidate":[],"guard":[]}
    for i,row in enumerate(items):
        T=len(row["sentence_texts"])
        base=[];change=[];guard=[]
        for j,item in enumerate(row["participants"]):
            z=("-", "?", "",item,item.casefold(),"other",row["sentence_texts"][0])
            bs=[];cs=[];gs=[]
            for t in range(T+1):
                k=i+2*j+3*t
                b=z[k%len(z)]
                c=z[(k+1)%len(z)]if k%4 else b
                g=(b,c,c,z[(k+2)%len(z)],b)[k%5]
                bs.append(b);cs.append(c);gs.append(g)
            base.append(bs);change.append(cs);guard.append(gs)
        for a,result in zip(("baseline","candidate","guard"),(base,change,guard)):
            p[a].append(result)
    return p

def check_all(train,vis,answers,guesses,exclude):
    pairs=["candidate/baseline","guard/baseline","guard/candidate"]
    trees=["guard/candidate/baseline"]
    out=analyze(train,vis,answers,guesses,pairs,trees,exclude)
    order=list(enumerate(vis))
    summary={"dimensions":denominators(order),"arms":{},"comparisons":{}}
    hits={}
    for k,p in guesses.items():
        hits[k],summary["arms"][k]=eval_arm(order,p,answers)
    for k in pairs:
        a,b=k.split("/")
        summary["comparisons"][k]=compare(hits[a],hits[b])
    check_against_main(out,summary)
    return out

def run(train):
    rows=training(train)
    vis=[{k:r[k] for k in ("sentence_texts","participants")}for r in rows]
    ans=[r["states"]for r in rows]
    out=check_all(rows,vis,ans,simulate(vis),True)
    checks=out["groups"]
    check(checks["all"]["support"][:3]==[373,1439,9904],"training dimensions")
    check(checks["name_fold/1"]["support"][2]==6236,"name overlap")
    check(checks["near/near"]["support"][2]==3794,"Jaccard stratum")
    check(out["same_name_constraints"]["normalized"]["min_tied_post_loss"]==18,"normalized collision")
    check(out["same_name_constraints"]["raw"]["min_tied_post_loss"]==16,"raw collision")
    for k,n in [("current",1884),("earlier",1732),("future",352),("unwritten",283)]:
        check(checks["location/"+k]["support"][2]==n,"copy stratum")
    # A fabricated two-row collision fixture exercises aliases and terminal stale output.
    toy=[{"participants":["x;x2","X;X2","x","w"],"sentence_texts":["x2 y","x y","z","z","z"]}]
    ref=[[["-","?","y","z","z","-"],["-","-","-","-","-","?"],
          ["-","-","y","?","-","-"],["-","?","?","?","?","?"]]]
    example=simulate(toy)
    example["baseline"][0][0]=["-","?","y","y","y","y"]
    toy_report=check_all(rows,toy,ref,example,False)
    tb=toy_report["groups"]
    check(tb["slot_tied/disagree"]["support"][2]==10,"same names")
    v=dict(zip(PER_ARM,tb["mention/after3plus"]["arms"]["baseline"]))
    check(v["error_was_last_correct_stale"]>0,"persistent stale prediction")
    check(tb["mention/unmentioned"]["support"][2]==5,"missing alias")
    check(site_region(["a b","c"],2,"b c",False)=="straddles","cross-sentence")
    check(site_region(["ab","c"],1,"b",True)=="unwritten","word bounds")
    try:
        analyze(rows,toy,ref,example,[],["guard/guard/candidate"],False)
    except ValueError:
        pass
    else:
        raise ValueError("invalid triad accepted")
    wrong=simulate(toy)
    wrong["candidate"][0][1].pop()
    try:
        analyze(rows,toy,ref,wrong,[],[],False)
    except ValueError:
        pass
    else:
        raise ValueError("invalid shape accepted")
    return {"scope":"training projection and synthetic predictions only",
      "training_paragraphs":len(rows),"simulated_arms":3,"paired_controls":3,
      "training_post_n":9904,"stratified_axes":len(set(k.split("/")[0]for k in checks if k!="all")),
      "exclusive_errors_reconciled":True,"primary_measures_reconciled":10,
      "subject_stage_collisions_raw":16,"subject_stage_collisions_normalized":18,
      "same_name_seen_post":6236,"high_similarity_post":3794,
      "case_and_alias_collision_fixture":True,"temporal_fixture":True,"shape_and_triads":True,
      "source_span_reconciled":True,"columns":[len(COMMON),len(PER_ARM),len(PER_PAIR),len(PER_TRIPLE)]}

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("train",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    print(write(a.out,jsonb(run(a.train))))
