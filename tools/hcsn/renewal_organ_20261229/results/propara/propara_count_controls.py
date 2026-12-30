"""Count-matched removal controls after the count prior was frozen.
For each retained query, subtract entire similar/name groups or the same
number chosen outside those groups by a deterministic hash. Training only.
"""
from propara_prior_cv import *
from propara_prior import FAMILY,sha

def masked_digest(i,j,k):
    v=f"heldout-size-control-v1/{k}/{i}/{j}".encode()
    return hashlib.sha256(v).digest()

def pair_counts(answer,base,pred):
    result=Counter()
    for target,b,p in zip(answer,base,pred,strict=True):
        prev=norm(target[0])
        for t,y in enumerate(target[1:],1):
            y=norm(y)
            flags={"post":(norm(b[t])==y,norm(p[t])==y)}
            if y not in ("-","?"):
                flags["named_location"]=flags["post"]
            if t+1==len(target):
                flags["terminal"]=flags["post"]
            if y!=prev:
                ref=eventcode(prev,y)
                flags["changed_event"]=(eventcode(norm(b[t-1]),norm(b[t]))==ref,
                                        eventcode(norm(p[t-1]),norm(p[t]))==ref)
            for k,(u,v)in flags.items():
                result[k+"/n"]+=1
                result[k+"/base"]+=u
                result[k+"/control"]+=v
                result[k+"/gain"]+=v>u
                result[k+"/loss"]+=v<u
            prev=y
    return result

def matched(train,old):
    rows=training_rows(train)
    records=list(map(collect,rows))
    table=combine(records)
    check(sha(packed({"scope":FAMILY,"training_sha256":TRAIN_SHA,"counts":table}))==STAT_SHA)
    visible=[{k:r[k]for k in ("sentence_texts","participants")}for r in rows]
    schemes,summary,strata=graph(visible)
    out={k:[Counter()for _ in range(3)]for k in ("similar_group","no_subject","purged")}
    for i,row in enumerate(visible):
        features=list(record(row))
        words=candidate_locations(row)
        query={k for _,_,a,b,c in features for h in (a,b,c)for k in h}
        guesses={}
        def predict_for(mask):
            freeze=frozenset(mask)
            if freeze not in guesses:
                tab=projected_subset(table,records,mask,query)
                guesses[freeze]=all_predictions(row,tab.__getitem__,features,words)["blend"]
            return guesses[freeze]
        for mode,comparisons in out.items():
            mask=schemes[mode][i]
            base=predict_for(mask)
            choices=set(range(len(rows)))-mask
            check(i in mask and len(mask)-1<=len(choices))
            for repeat,total in enumerate(comparisons):
                control={i}
                if len(mask)>1:
                    control.update(sorted(choices,key=lambda j:masked_digest(i,j,repeat))[:len(mask)-1])
                check(len(control)==len(mask) and control&mask=={i})
                p=predict_for(control)
                measured=pair_counts(rows[i]["states"],base,p)
                total.update(measured)
                total["paragraphs_control_better"]+=measured["post/gain"]>measured["post/loss"]
                total["paragraphs_control_worse"]+=measured["post/gain"]<measured["post/loss"]
                total["paragraphs_with_real_mask"]+=len(mask)>1
    for mode,counts in out.items():
        x=old["evaluation"][mode]["arms"]["blend"]["correct"]
        for c in counts:
            for field in ("post","terminal","named_location","changed_event"):
                check(c[field+"/base"]==x[field])
    return {"scope":"train-only","controls":out,"arm":"blend","statistics":STAT_SHA}
if __name__=="__main__":
    import argparse
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ("train","primary","out"):p.add_argument(k)
    a=p.parse_args()
    r=matched(a.train,json.loads(Path(a.primary).read_bytes()))
    data=packed(r)
    with Path(a.out).open("xb")as f:f.write(data)
    print(len(data),sha(data))
