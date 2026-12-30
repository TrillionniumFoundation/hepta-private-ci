"""Post-seal, paragraph-aggregated diagnostic, not a prediction procedure.
Only the declared output partitions and aggregate counts are written.
"""
import argparse,os,hashlib,re,json
from pathlib import Path
from collections import Counter,defaultdict
from propara_grid import check,write,sha,jsonb,grid,axes
from propara_score import norm,tag,event,validate,references
LOCK="4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c"
DROP=set("also and are has have for the with when then into each from which this they that their where them will these other through until one two been".split())
COMMON="paragraphs slots cells terminal_n actual_absent actual_unknown actual_named changed_n stable_n".split()
PER_ARM=("post raw_post terminal tag exists named_correct named_predicted changed_cell "
         "event changed_event stable_cell empty false_absent false_existence "
         "unknown_as_named named_as_unknown wrong_named string_unsupported "
         "error_matches_previous_prediction error_matches_last_prediction "
         "error_matches_previous_truth_after_change error_matches_last_truth_after_change "
         "error_was_prev_correct_stale error_was_last_correct_stale").split()
PER_PAIR=("gain loss both_correct net different raw_different gain_named loss_named "
          "gain_terminal loss_terminal gain_changed_event loss_changed_event "
          "gain_changed_cell loss_changed_cell went_empty left_empty both_wrong_changed").split()
PER_TRIPLE=("proposal_changed same_all followed_proposal kept_base different_third "
            "changed_outside_proposal proposal_gain proposal_loss accepted_gain accepted_loss "
            "missed_gain avoided_loss residual_gain residual_loss").split()

def training(path):
    raw=Path(path).read_bytes()
    check(sha(raw)==LOCK,"training projection")
    return list(map(json.loads,raw.splitlines()))

def aliases(name):
    return frozenset(norm(x)for x in name.split(";")if norm(x))

def paragraph_signature(row):
    v=re.findall("[a-z0-9]+"," ".join(row["sentence_texts"]).lower())
    return (set(x for x in v if len(x)>=3 and x not in DROP),set(zip(v,v[1:])),set(v))

def maximum_jaccard(x,sets):
    return max((len(x & y)/max(1,len(x|y)) for y in sets),default=0.)

def jacbin(s):
    for bound,text in ((.2,"lt20"),(.4,"20_40"),(.6,"40_60"),(.8,"60_80"),(1.,"80_100")):
        if s<bound:return text
    return "equal_set"

def start_end(t,p):
    if not p:return "unmentioned"
    if t<p[0]:return "pre_first"
    if t==p[-1]:return "last"
    if t in p:return "active"
    if t<p[-1]:return "gap"
    return ("after1" if t-p[-1]==1 else "after2" if t-p[-1]==2 else "after3plus")

def has(v,name):
    return re.search(r"(?<!\w)"+re.escape(name)+r"(?!\w)",v) is not None

def site_region(s,t,y,whole):
    if y in ("-","?"):return "not_named"
    fn=(lambda txt:has(txt,y)) if whole else (lambda txt:y in txt)
    if fn(s[t-1]):return "current"
    if any(fn(z) for z in s[:t-1]):return "earlier"
    if any(fn(z)for z in s[t:]):return "future"
    if fn(" ".join(s)):return "straddles"
    return "unwritten"

def increment(a,v):
    check(len(a)==len(v),"counter width")
    for i,x in enumerate(v):a[i]+=x

class TrainView:
    def __init__(self,train):
        self.by=[paragraph_signature(r)for r in train]
        self.tables=defaultdict(lambda:defaultdict(set))
        for i,r in enumerate(train):
            def put(name,value):self.tables[name][value].add(i)
            put("raw_text",tuple(r["sentence_texts"]))
            put("normal_text",tuple(map(norm,r["sentence_texts"])))
            for v in r["sentence_texts"]:put("sent",norm(v))
            for a,states in zip(r["participants"],r["states"]):
                put("raw",a);put("norm",norm(a))
                for x in aliases(a):put("alias",x)
                for q in states[1:]:
                    if tag(norm(q))=="named":
                        put("label",norm(q));put("pair",(norm(a),norm(q)))
    def seen(self,k,v,exclude):
        parents=self.tables[k].get(v,set())
        return len(parents)>int(exclude in parents)
    def overlap(self,r,exclude):
        sig=paragraph_signature(r)
        a,b,c=[maximum_jaccard(x,(z[j]for i,z in enumerate(self.by)if i!=exclude))for j,x in enumerate(sig)]
        return a,b,c

def features(r,truth,V,exclude,bounds):
    ns=r["participants"]; T=len(r["sentence_texts"])
    s=list(map(norm,r["sentence_texts"]))
    names=list(map(norm,ns)); aa=list(map(aliases,ns))
    def seen(k,v):return V.seen(k,v,exclude)
    a,b,c=V.overlap(r,exclude)
    near="near" if a>=.25 or b>=.15 else "far"
    overlaps=[{k for k,u in enumerate(aa)if k!=j and u&v}for j,v in enumerate(aa)]
    raw_dupe=len(set(ns))!=len(ns)
    norm_dupe=len(set(names))!=len(ns)
    alias_dupe=any(overlaps)
    dstatus="duplicate_raw" if raw_dupe else ("duplicate_normalized" if norm_dupe else
            "duplicate_alias" if alias_dupe else "distinct")
    textmatch="raw" if seen("raw_text",tuple(r["sentence_texts"])) else (
        "normalized" if seen("normal_text",tuple(s)) else "none")
    prefix=["all","word/"+jacbin(a),"bigram/"+jacbin(b),"unfiltered/"+jacbin(c),
            "near/"+near,"text/"+textmatch,"paragraph_slots/"+dstatus]
    for axis,ids in [("raw",ns),("normalized",names)]:
        same=defaultdict(list)
        for j,v in enumerate(ids):
            same[v].append(j)
        q=bounds[axis]
        q["paragraphs"]+=1
        q["has_duplicate"]+=int(any(len(g)>1 for g in same.values()))
        for slots in same.values():
            if len(slots)<2:continue
            q["repeated_groups"]+=1
            q["repeated_slots"]+=len(slots)
            q["trajectory_ambiguous"]+=len({tuple(truth[j])for j in slots})>1
            for t in range(1,T+1):
                cnt=Counter(truth[j][t]for j in slots)
                d=len(slots)-max(cnt.values())
                q["conflicting_steps"]+=int(d>0)
                q["min_tied_post_loss"]+=d
                if t==T:q["min_tied_terminal_loss"]+=d
    for j,n in enumerate(ns):
        raw=seen("raw",n);fold=seen("norm",names[j])
        na=sum(seen("alias",x)for x in aa[j])
        status="none" if not na else ("all" if na==len(aa[j])else "partial")
        seenclass="exact" if raw else "normalized" if fold else "alias_only" if na else "none"
        tied=[k for k,u in enumerate(names) if u==names[j] and j!=k]
        conflict=any(truth[j]!=truth[k] for k in tied)
        track="distinct" if not tied else "disagree" if conflict else "agree"
        pos=[t for t,v in enumerate(s,1)if any(has(v,g)for g in aa[j])]
        slot=prefix+["name_raw/"+str(int(raw)),"name_fold/"+str(int(fold)),
            "name_alias/"+status,"name_seen/"+seenclass,"near_name/"+near+("/seen"if fold else "/alias_only" if na else "/unseen"),
            "slot_tied/"+track,"slot_alias_overlap/"+str(int(bool(overlaps[j]))),
            "alias_count/"+("single" if len(aa[j])==1 else "multiple")]
        for t in range(1,T+1):
            y=truth[j][t];yy=tag(y)
            change=event(truth[j][t-1],y)
            phase=start_end(t,pos)
            after="post_last" if pos and t>pos[-1] else "never" if not pos else "through_last"
            disagreement=any(y!=truth[k][t] for k in tied)
            aliasconflict=any(y!=truth[k][t] for k in overlaps[j])
            gs=slot+["mention/"+phase,"horizon/"+after,"mention_tag/"+phase+"/"+yy,
                     "last_change/"+after+"/"+("stable" if change=="same" else "changed"),
                     "step_name_conflict/"+("multiple"if disagreement else "compatible"if tied else "distinct"),
                     "step_alias_conflict/"+("multiple"if aliasconflict else "compatible"if overlaps[j] else "distinct"),
                     "event/"+change,"tag/"+yy,"end/"+("terminal" if t==T else "internal"),
                     "sentence_in_train/"+str(int(seen("sent",s[t-1])))]
            if yy=="named":
                v=site_region(s,t,y,False)
                q=site_region(s,t,y,True)
                reuse="same_name" if seen("pair",(names[j],y))else "other_name" if seen("label",y)else "unseen"
                gs.extend(["location/"+v,"location_boundary/"+q,"location_label/"+reuse,
                           "location_after/"+after+"/"+v,"location_length/"+str(min(4,len(y.split()))),
                           "location_is_alias/"+str(int(any(y in vals for vals in aa)))])
            yield j,t,gs,pos[-1]if pos and t>pos[-1] else None

def single(value,raw,d,prev_pred,y,raw_y,previous,old_at_last,pred_at_last,e,terminal,unsupported):
    hit=value==y; wrong=not hit
    near=tag(value); goal=tag(y)
    stale=bool(value) and wrong and value==previous
    old=bool(value) and wrong and value==old_at_last
    return (hit,raw==raw_y,terminal and hit,near==goal,
            bool(value)and (value=="-")== (y=="-"),
            goal=="named" and hit,near=="named",e!="same"and hit,
            d==e,d==e and e!="same",e=="same" and hit,not value,
            near=="absent"and goal!="absent",goal=="absent"and near in ("unknown","named"),
            goal=="unknown" and near=="named",goal=="named"and near=="unknown",
            wrong and goal==near=="named",unsupported,
            wrong and bool(value)and value==prev_pred,
            wrong and bool(value)and value==pred_at_last,stale,old,
            stale and value==prev_pred,old and value==pred_at_last)

def comparison(a,b,y,e,terminal,ea,eb,ra,rb):
    win=a==y and b!=y; loss=a!=y and b==y
    return (win,loss,a==b==y,int(win)-int(loss),a!=b,ra!=rb,
            win and tag(y)=="named",loss and tag(y)=="named",
            terminal and win,terminal and loss,e!="same"and ea==e and eb!=e,
            e!="same"and eb==e and ea!=e,e!="same"and win,e!="same"and loss,
            bool(b)and not a,bool(a)and not b,a!=b and a!=y and b!=y)

def triple(g,c,b,y):
    proposed=c!=b
    gain=c==y and b!=y;loss=b==y and c!=y
    follow=proposed and g==c;keep=proposed and g==b
    rest=proposed and g!=b and g!=c
    return (proposed,g==c==b,follow,keep,rest,c==b!=g,gain,loss,follow and gain,
            follow and loss,keep and gain,keep and loss,rest and g==y and b!=y,rest and b==y and g!=y)

def spec(arms,pairs,triads):
    check(len(pairs)==len(set(pairs))and len(triads)==len(set(triads)),"repeated comparison")
    for size,values in [(2,pairs),(3,triads)]:
        for k in values:
            bits=k.split("/")
            check(len(bits)==len(set(bits))==size and set(bits)<=set(arms),"invalid roster")

def analyze(training_rows,inputs,reference,prediction,pairs,triads,leave_self=False):
    spec(prediction,pairs,triads)
    n=len(inputs)
    check(n==len(reference)and all(len(p)==n for p in prediction.values()),"rows")
    index=TrainView(training_rows)
    seen=defaultdict(lambda:(set(),set()))
    bounds={"raw":Counter(),"normalized":Counter()}
    def group():
        return {"support":[0]*len(COMMON),
                "arms":{k:[0]*len(PER_ARM)for k in prediction},
                "pairs":{k:[0]*len(PER_PAIR)for k in pairs},
                "triples":{k:[0]*len(PER_TRIPLE)for k in triads}}
    out=defaultdict(group)
    contrast={z:z.split("/")for z in pairs}
    trios={z:z.split("/")for z in triads}
    for i,r in enumerate(inputs):
        P,T=axes(r)
        check(grid(r,reference[i]) and all(grid(r,p[i])for p in prediction.values()),"shape")
        normref=[list(map(norm,v)) for v in reference[i]]
        normpred={k:[list(map(norm,seq)) for seq in x[i]]for k,x in prediction.items()}
        text=norm(" ".join(r["sentence_texts"]))
        if leave_self:
            check(r["sentence_texts"]==training_rows[i]["sentence_texts"] and
                  r["participants"]==training_rows[i]["participants"],"self exclusion requires original order")
        for j,t,gs,last in features(r,normref,index,i if leave_self else None,bounds):
            y=normref[j][t];yp=normref[j][t-1]
            goal=tag(y)
            e=event(yp,y); terminal=(t==T)
            old=normref[j][last]if last is not None else None
            common=(0,0,1,terminal,goal=="absent",goal=="unknown",goal=="named",e!="same",e=="same")
            a={k:v[j][t]for k,v in normpred.items()}
            raw={k:v[i][j][t]for k,v in prediction.items()}
            evt={k:event(v[j][t-1],a[k])for k,v in normpred.items()}
            per={k:single(a[k],raw[k],evt[k],v[j][t-1],y,reference[i][j][t],yp,old,
                v[j][last]if last is not None else None,e,terminal,
                tag(a[k])=="named"and a[k]not in text)for k,v in normpred.items()}
            paired={k:comparison(a[u],a[v],y,e,terminal,evt[u],evt[v],raw[u],raw[v])for k,(u,v) in contrast.items()}
            triples={k:triple(a[g],a[c],a[b],y)for k,(g,c,b) in trios.items()}
            check(len(set(gs))==len(gs),"duplicate group")
            for k in gs:
                ids=seen[k]
                ids[0].add(i);ids[1].add((i,j))
                z=out[k]
                increment(z["support"],common)
                for name,v in per.items():increment(z["arms"][name],v)
                for name,v in paired.items():increment(z["pairs"][name],v)
                for name,v in triples.items():increment(z["triples"][name],v)
    for k,g in out.items():
        g["support"][:2]=[len(v)for v in seen[k]]
        d=dict(zip(COMMON,g["support"]))
        check(d["actual_named"]+d["actual_unknown"]+d["actual_absent"]==d["cells"],"tag accounting")
        for name,v in g["arms"].items():
            q=dict(zip(PER_ARM,v))
            check(q["post"]+sum(q[t]for t in ("empty","false_absent","false_existence",
                "unknown_as_named","named_as_unknown","wrong_named"))==d["cells"],"exclusive error accounting")
        for name,v in g["pairs"].items():
            u,w=contrast[name]
            check(v[0]-v[1]==v[3]==g["arms"][u][0]-g["arms"][w][0],"net accounting")
        for name,v in g["triples"].items():
            check(v[0]==sum(v[2:5])and v[0]+v[1]+v[5]==d["cells"],"triad accounting")
    report={"columns":{"support":COMMON,"arms":PER_ARM,"pairs":PER_PAIR,"triples":PER_TRIPLE},
            "same_name_constraints":bounds,"groups":dict(out)}
    reconcile(report)
    return report

def reconcile(report):
    groups=report["groups"]; cols=report["columns"]
    D=groups["all"]
    # Every grouping axis partitions all post-cells, or only named-location
    # reference cells for location axes. Distinct paragraph and slot counts
    # are not additive for time-dependent groups.
    axes=sorted({k.split("/")[0]for k in groups if k!="all"})
    axes_named={"location","location_boundary","location_after","location_label","location_length","location_is_alias"}
    for axis in axes:
        subset=[v for k,v in groups.items()if k.startswith(axis+"/")]
        expected=D["support"][6 if axis in axes_named else 2]
        check(sum(q["support"][2]for q in subset)==expected,"cell totals")
        for arm in D["arms"]:
            if axis in axes_named:
                check(sum(q["arms"][arm][0]for q in subset)==D["arms"][arm][5],"named totals")
            else:
                check(all(sum(q["arms"][arm][j]for q in subset)==z
                         for j,z in enumerate(D["arms"][arm])),"arm totals")
        for family in ("pairs","triples"):
            if axis in axes_named:continue
            for pair in D[family]:
                check(all(sum(q[family][pair][j]for q in subset)==z
                         for j,z in enumerate(D[family][pair])),"paired totals")

def check_against_main(report,primary):
    z=report["groups"]["all"]
    support=dict(zip(COMMON,z["support"]))
    check(support["cells"]==primary["dimensions"]["post_sentence_cells"],"expected cells")
    for arm,v in z["arms"].items():
        x=dict(zip(PER_ARM,v))
        main=primary["arms"][arm]["scores"]
        for k,b in (("post","post"),("raw_post","raw_post"),("tag","post_tag"),("exists","post_exists"),
            ("named_correct","named_location"),("terminal","terminal"),("changed_cell","changed_cells"),
            ("stable_cell","stable_cells"),("event","transition"),("changed_event","changed_event")):
            check(x[k]==main[b]["correct"],"main score mismatch")
        check(x["empty"]==primary["arms"][arm]["extra_counts"]["post_abstentions"],"abstention count")
    for pair,v in z["pairs"].items():
        g=dict(zip(PER_PAIR,v))
        q=primary["comparisons"][pair]
        for k,a in [("post",""),("named_location","_named"),("terminal","_terminal"),
                      ("changed_event","_changed_event"),("changed_cells","_changed_cell")]:
            for eventname in ("gain","loss"):
                check(q[k][eventname]==g[eventname+a],"pair totals")

def diagnostic(train,root,split,private,predictions,seal,program,input_hash,primary,secondary,triads):
    p=json.loads(primary.read_bytes()); q=json.loads(secondary.read_bytes())
    check(p["split"]==split and p["seal"]==seal and p["program"]==program and p["input"]==input_hash,
          "primary identity")
    check(q["verified"] is True and q["split"]==split and q["paired_numerators"] is True and
         q["raw_input_reconstruction"] is True and q["paragraphs"]==p["dimensions"]["paragraphs"] and
         q["arms"]==len(p["arms"]) and q["contrasts"]==len(p["comparisons"]),"secondary check")
    pairs=list(p["comparisons"])
    spec(p["arms"],pairs,triads)
    trainset=training(train)
    order,outputs,metadata,seed=validate(root,split,private,predictions,seal,program,input_hash,pairs)
    check(seed.hex()==p["order_key_after_seal"]and p["outputs"]==metadata["outputs"]and
        set(outputs)==set(p["arms"]),"prediction identity")
    answers=references(root,split,order)
    z=analyze(trainset,[r for i,r in order],answers,outputs,pairs,triads)
    check_against_main(z,p)
    z.update({"split":split,"seal":seal,"program":program,"input":input_hash,
              "training":LOCK,"primary_sha256":sha(primary.read_bytes()),"secondary_sha256":sha(secondary.read_bytes()),
              "post_seal_descriptive_only":True,"main_totals_checked":True})
    return z

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("train",type=Path)
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=["dev","test"])
    p.add_argument("private",type=Path)
    p.add_argument("predictions",type=Path)
    p.add_argument("seal")
    p.add_argument("program")
    p.add_argument("input")
    p.add_argument("primary",type=Path)
    p.add_argument("secondary",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("triples",nargs="*")
    a=p.parse_args()
    report=diagnostic(a.train,a.root,a.split,a.private,a.predictions,a.seal,a.program,a.input,
                      a.primary,a.secondary,a.triples)
    print(write(a.out,jsonb(report)))

if __name__=="__main__":
    main()
