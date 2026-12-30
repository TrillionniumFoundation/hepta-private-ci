"""Post-seal only. Aggregated error diagnosis, no model retuning or scored replacement."""
from collections import Counter, defaultdict
from pathlib import Path
import os,argparse
from babi_release import SEAL,PROGRAM
from babi_judge import verify,validate_input,decode_labels,check,write_new,jsonb
from babi_project import corpus

def support_refs(archive):
    out={}
    for t,_,data in corpus(archive,"test"):
        if t not in (5,16):
            continue
        n=0
        for raw in data.splitlines():
            if not raw.strip():
                continue
            row,v=raw.decode().split(" ",1)
            if row=="1":
                s={}
            if "\t" in v:
                out[t,n]=[s[int(j)] for j in v.split("\t")[-1].split()]
                n+=1
            else:
                s[int(row)]=len(s)
        check(n==1000,"count")
    return out

def qa5(row,y,p,sup):
    w=row["question"].rstrip("?").lower().split()
    args=[]
    # Match surface role constraints, allowing multiple events for a pair.
    if w[:2]==["what","did"]:
        role=1; match={0:w[2],2:w[5]}
    elif w[:2]==["who","received"]:
        role=2; match={1:w[3]}
    elif w[:2]==["who","did"]:
        role=2; match={0:w[2],1:w[5]}
    elif w[:2]==["who","gave"]:
        role=0; match={1:w[3]}
        if len(w)==6:
            match[2]=w[5]
    else:
        raise ValueError("unknown role")
    for i,s in enumerate(row["story"]):
        a=s.rstrip(".").split()
        if len(a)!=6 or a[1] not in ("passed","gave","handed"):
            continue
        values=(a[0],a[3],a[5])
        if all(values[k].lower()==v for k,v in match.items()):
            args.append((i,values[role]))
    check(len(args)>0,"no transfer candidate")
    vals=[v for i,v in args]
    ss=[(i,v) for i,v in args if i in sup]
    return {"n":1,"repeated_matching_transfer":len(args)>1,
            "asks_for_object":role==1,"nonunique_matching_value":len(set(vals))>1,
            "object_and_nonunique":role==1 and len(set(vals))>1,
            "ref_first":y==vals[0],"ref_last":y==vals[-1],
            "main_first":p==vals[0],"main_last":p==vals[-1],
            "main_in_events":p in vals,"ref_in_events":y in vals,
            "support_matches_one_event":len(ss)==1,
            "support_latest":args[-1] in ss,
            "support_earliest":args[0] in ss,
            "support_has_ref":any(y==v for i,v in ss),
            "support_has_main":any(p==v for i,v in ss),
            "main_correct":p==y}

def qa16(row,y,p,sup,early):
    w=row["question"].rstrip("?").lower().split()
    q=w[-1]
    entries=[s.rstrip(".").lower().split() for s in row["story"]]
    cat={x[0]:(n,x[-1]) for n,x in enumerate(entries)if len(x)==4}
    col={x[0]:(n,x[-1]) for n,x in enumerate(entries)if len(x)==3}
    check(len(cat)+len(col)==len(entries),"duplicate role")
    opts=[(nr,col[u][0],col[u][1]) for u,(nr,t) in cat.items() if u!=q and t==cat[q][1] and u in col]
    check(len(opts)>0 and q not in col,"target has direct color")
    cols=Counter(x[2] for x in opts)
    mode={k for k,v in cols.items() if v==max(cols.values())}
    support=[x for x in opts if x[0] in sup and x[1] in sup]
    last_cat=max(opts,key=lambda x:x[0]); last_color=max(opts,key=lambda x:x[1])
    return {"n":1,"multiple_examples":len(opts)>1,"conflicted":len(cols)>1,
            "last_category_and_color_disagree":last_cat[2]!=last_color[2],
            "main_correct":p==y,"early_correct":early==y,
            "main_is_latest_color":p==last_color[2],"ref_is_latest_color":y==last_color[2],
            "main_is_latest_category":p==last_cat[2],"ref_is_latest_category":y==last_cat[2],
            "ref_among_examples":y in cols,"main_among_examples":p in cols,
            "support_has_one_observed_pair":len(support)==1,
            "support_includes_last_category":last_cat in support,
            "support_includes_last_color":last_color in support,
            "support_has_ref":any(x[2]==y for x in support),
            "support_has_main":any(x[2]==p for x in support),
            "unique_plurality":len(mode)==1,
            "ref_in_plurality":y in mode,
            "main_in_plurality":p in mode,"all_types_before_color":all(x[0]<x[1] for x in opts)}

def diagnose(archive,private,folder):
    _,pred=verify(folder,SEAL,PROGRAM)
    order=validate_input(archive,private)
    refs=decode_labels(archive)
    support=support_refs(archive)
    z=defaultdict(Counter)
    for i,(t,j,row) in enumerate(order):
        if t not in (5,16):
            continue
        y=refs[t,j][-1]
        p=pred["main"][i]
        if t==5:
            a=qa5(row,y,p,support[t,j])
            ambiguous=a["nonunique_matching_value"]
        else:
            a=qa16(row,y,p,support[t,j],pred["early"][i])
            ambiguous=a["conflicted"]
        z["qa%d_all"%t].update(a)
        if ambiguous:
            z["qa%d_multiple_surface_candidates"%t].update(a)
        if p!=y:
            z["qa%d_main_errors"%t].update(a)
    return {k:dict(v) for k,v in z.items()}

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ["keras","private","predictions","out"]:
        p.add_argument(k,type=Path)
    a=p.parse_args()
    print(write_new(a.out/"babi_errors.json",jsonb(diagnose(a.keras,a.private,a.predictions))))
