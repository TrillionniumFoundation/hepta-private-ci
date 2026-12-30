"""Training-only ProPara count controls. No external prediction material.
All scores are computed twice: direct label checks and the frozen JSON scorer.
"""
import os,json,re,hashlib,itertools
from pathlib import Path
from collections import Counter,defaultdict
from propara_prior import (key,check,lexical,norm,aliases,packed,record,collect,
     combine,target,candidate_locations,all_predictions,training_rows,ARMS,TRAIN_SHA)
from propara_score import eval_arm

STAT_SHA="d56b2f547354644a4d5a5a04800a11bfc76502667c3925298cd1325efd56ade7"
SCHEMES=("leave_one","similar_group","no_subject","purged","joint_group")
def graph(rows):
    names=[{a for n in r["participants"]for a in aliases(n)}for r in rows]
    terms=list(map(lexical,rows))
    pairs=[]
    for r in rows:
        v=re.findall("[a-z0-9]+"," ".join(r["sentence_texts"]).lower())
        pairs.append(set(zip(v,v[1:])))
    def jaccard(a,b):return len(a&b)/max(1,len(a|b))
    neighbors=[{i}for i in range(len(rows))]
    shared=[{i}for i in range(len(rows))]
    high=[0.0]*len(rows);highbi=high.copy()
    for i,j in itertools.combinations(range(len(rows)),2):
        s=jaccard(terms[i],terms[j])
        b=jaccard(pairs[i],pairs[j])
        for k in (i,j):
            high[k]=max(high[k],s);highbi[k]=max(highbi[k],b)
        if s>=.25 or b>=.15:
            neighbors[i].add(j);neighbors[j].add(i)
        if names[i]&names[j]:
            shared[i].add(j);shared[j].add(i)
    def connected(adj):
        groups=[None]*len(adj)
        remaining=set(range(len(adj)))
        while remaining:
            start=remaining.pop()
            stack=[start];active={start}
            while stack:
                js=adj[stack.pop()]&remaining
                active.update(js);stack.extend(js);remaining-=js
            for j in active:groups[j]=active
        return groups
    near=connected(neighbors)
    both=[a|b for a,b in zip(near,shared)]
    blocked=connected(both)
    schemes={"leave_one":[{i}for i in range(len(rows))],"similar_group":near,
             "no_subject":shared,"purged":both,"joint_group":blocked}
    stats={}
    for k,g in schemes.items():
        groups={tuple(sorted(x))for x in g}
        stats[k]={"distinct_train_sets":len(groups),"max_removed":max(map(len,g)),
                  "min_removed":min(map(len,g)),"mean_removed":sum(map(len,g))/len(g),
                  "with_exclusion_beyond_self":sum(len(x)>1 for x in g),
                  "any_shared_subject_after":sum(bool(shared[i]-q) for i,q in enumerate(g)),
                  "any_close_paragraph_after":sum(bool(neighbors[i]-q)for i,q in enumerate(g)),
                  "partition":k in ("leave_one","similar_group","joint_group")}
        if stats[k]["partition"]:
            stats[k]["size_hist"]=dict(Counter(map(len,groups)))
    # Number of distinct paragraphs with the same whole participant name.
    occurrence=Counter(x for r in rows for x in {norm(n) for n in r["participants"]})
    strata=[]
    for i,r in enumerate(rows):
        bins=["near" if len(neighbors[i])>1 else "far",
              "lex_lt_0.2" if high[i]<.2 else "lex_0.2_to_0.4"if high[i]<.4 else "lex_ge_0.4"]
        z=[]
        for n in r["participants"]:
            name="same_name_seen" if occurrence[norm(n)]>1 else "same_name_unseen"
            z.append((*bins,name,bins[0]+"/"+name))
        strata.append(z)
    return schemes,stats,strata

def projected_subset(table,records,excluded,needed):
    # Sparse subtraction of whole paragraphs at all levels. No labels of
    # excluded rows remain, including in fallback vocabularies.
    get={}
    for k in needed:
        get[k]=dict(table[k])
    for i in excluded:
        r=records[i]
        for k in needed&r.keys():
            d=get[k]
            for y,n in r[k].items():
                left=d[y]-n
                if left:
                    check(left>0)
                    d[y]=left
                else:
                    del d[y]
    return get

def exact_name_predictions(table,features,spans):
    # Replicate earlier name and name+progress baselines without imposing
    # the visible-source copy restriction. Used here only for diagnostics.
    out=[[],[]]
    for j,t,a,b,c in features:
        for k,indices in enumerate(((3,0),(4,3,1,0))):
            if j==len(out[k]):
                out[k].append([])
            d=next(table[a[ix]]for ix in indices if table[a[ix]])
            y=min(d,key=lambda q:(-d[q],spans[q]))
            out[k][j].append(spans[y])
    return out

def eventcode(x,y):
    return 0 if x==y else 1 if x=="-" else 2 if y=="-" else 3 if "?"in (x,y) else 4

def verify_and_stratify(visible,predictions,ref,groups):
    by=defaultdict(Counter)
    for i,(attempt,answer) in enumerate(zip(predictions,ref,strict=True)):
        for j,(attempts,truth)in enumerate(zip(attempt,answer,strict=True)):
            a=list(map(norm,attempts));y=list(map(norm,truth))
            c=Counter()
            c["n"]=len(y)-1;c["terminal_n"]=1;c["terminal"]=int(a[-1]==y[-1])
            for t in range(1,len(y)):
                right=(a[t]==y[t])
                c["post"]+=right
                if y[t] not in ("-","?"):
                    c["named_n"]+=1;c["named_location"]+=right
                ec=eventcode(y[t-1],y[t])
                match=ec==eventcode(a[t-1],a[t])
                c["transition"]+=match
                if ec:
                    c["change_n"]+=1;c["changed_cells"]+=right;c["changed_event"]+=match
            for g in ("all",*groups[i][j]):
                by[g].update(c)
    return {k:dict(v)for k,v in by.items()}

def summarize(visible,ref,predictions,strata):
    scores={};checks={};grouped={}
    for name,pred in predictions.items():
        hits,summary=eval_arm(list(enumerate(visible)),pred,ref)
        grouped[name]=verify_and_stratify(visible,pred,ref,strata)
        checks[name]=hits
        scores[name]={"correct":{k:s["correct"]for k,s in summary["scores"].items()},
                      "post_fraction":summary["scores"]["post"]["accuracy"],
                      "paragraph_macro":summary["macro_paragraph_post"],
                      "events_macro_f1":summary["events"]["macro_f1_fixed_classes"],
                      "tags_macro_f1":summary["tags"]["macro_f1_fixed_classes"]}
        for k in ("post","terminal","named_location","transition","changed_event","changed_cells"):
            check(grouped[name]["all"][k]==scores[name]["correct"][k])
    comparisons={}
    for name,base in [("blend","name_full"),("blend","order"),("blend","retrieval"),
                      ("blend","name"),("retrieval","name_full")]:
        z={}
        for metric in ("post","terminal","named_location","changed_cells","changed_event"):
            gains=loss=improved=damaged=0
            for a,b in zip(checks[name][metric],checks[base][metric],strict=True):
                improved+=sum(a)>sum(b);damaged+=sum(a)<sum(b)
                for x,y in zip(a,b,strict=True):
                    gains+=x>y;loss+=x<y
            z[metric]={"gain":gains,"loss":loss,"net":gains-loss,
                       "paragraphs_better":improved,"paragraphs_worse":damaged}
        comparisons[name+"/"+base]=z
    return {"arms":scores,"paired":comparisons,"strata":grouped}

def run(train):
    from propara_prior import FAMILY,sha
    rows=training_rows(train)
    visible=[{k:r[k] for k in ("sentence_texts","participants")}for r in rows]
    target_text={target(y):norm(y) for r in rows for seq in r["states"]for y in seq}
    ref=[r["states"]for r in rows]
    schemes,summary,strata=graph(visible)
    records=list(map(collect,rows))
    table=combine(records)
    check(sha(packed({"scope":FAMILY,"training_sha256":TRAIN_SHA,"counts":table}))==STAT_SHA)
    cases=Counter()
    predictions={a:{k:[] for k in (*ARMS,"plain_name","name_full")}for a in SCHEMES}
    for i,row in enumerate(visible):
        features=list(record(row))
        words=candidate_locations(row)
        keys={k for j,t,a,b,c in features for ids in (a,b,c)for k in ids}
        previous={}
        for name in SCHEMES:
            ids=frozenset(schemes[name][i])
            check(i in ids)
            if ids not in previous:
                subset=projected_subset(table,records,ids,keys)
                if i%61==0:
                    direct=defaultdict(Counter)
                    for ix,tr in enumerate(records):
                        if ix not in ids:
                            for k in keys&tr.keys():
                                direct[k].update(tr[k])
                    check(all(direct[k]==subset[k]for k in keys))
                    cases["feature_tables"]+=len(keys)
                    cases["views"]+=1
                guess=all_predictions(row,subset.__getitem__,features,words)
                guess["plain_name"],guess["name_full"]=exact_name_predictions(subset,features,target_text)
                previous[ids]=guess
            for arm,x in previous[ids].items():
                predictions[name][arm].append(x)
    per={name:summarize(visible,ref,predictions[name],strata)for name in SCHEMES}
    check(per["leave_one"]["arms"]["name_full"]["correct"]["post"]==4172)
    check(per["leave_one"]["arms"]["plain_name"]["correct"]["post"]==4052)
    return {"scope":"training-only","statistics":STAT_SHA,"training":TRAIN_SHA,
            "splits":summary,"explicit_recounts":dict(cases),"evaluation":per}

if __name__=="__main__":
    import argparse
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("train")
    p.add_argument("out")
    a=p.parse_args()
    report=run(a.train)
    b=packed(report)
    with Path(a.out).open("xb")as f:f.write(b)
    print(len(b),hashlib.sha256(b).hexdigest())
