"""Training-only audit of retained ProPara grid, without development or test reads.
Requires the frozen propara_grid, propara_score and propara_recheck Python modules.
Results contain no texts, location strings, per-example predictions or IDs.
"""
from collections import Counter,defaultdict
from itertools import combinations
from pathlib import Path
import json,os,re,argparse
from propara_grid import source,check,sha,keep,visible,axes,grid,projected,denominators,jsonb,write
from propara_score import norm,tag,event,eval_arm
from propara_recheck import rows,audit

FIXED="4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c"

def canonical_aliases(name):
    return tuple(sorted(set(norm(x) for x in name.split(";") if norm(x))))

def lexical_match(haystack,needle):
    return bool(re.search(r"(?<!\w)"+re.escape(needle)+r"(?!\w)",haystack))

def first_mention(sentences,name):
    names=canonical_aliases(name)
    return next((i for i,s in enumerate(sentences) if any(lexical_match(s,k) for k in names)),None)

def ordering(base,order,second):
    check(len(order)==len(second)==373,"retained count")
    raw=source(base,"train")
    fileids=[]
    # IDs and structural markers only, no use of these identifiers for prediction.
    for b in raw:
        marker=b.find(b',"states"')
        if marker<0:
            marker=re.search(rb',\s*"states"\s*:',b).start()
        fileids.append(json.loads(b[:marker]+b"}")["para_id"])
    tsids=[];markers=defaultdict(list)
    for line in (base/"grids.v1.train.tsv").read_bytes().splitlines():
        if line.strip():
            pid,marker,_=line.split(b"\t",2)
            k=pid.decode()
            if not tsids or k!=tsids[-1]:
                tsids.append(k)
            if marker.startswith((b"event",b"state")):
                markers[k].append(marker.decode())
    check(tsids==fileids and len(set(tsids))==len(raw),"unexpected raw ID mismatch")
    info=Counter()
    ids=[]; texts=Counter(); names=Counter()
    pos=Counter()
    duplicated=Counter()
    bylen=Counter()
    for (i,row),(j,tsv,states) in zip(order,second):
        check(i==j and row==dict(tsv,states=states),"cross-format alignment")
        check(grid(row,row["states"]),"grid")
        P,T=axes(row)
        bylen[T]+=1
        ix=fileids[i]
        ids.append(int(ix))
        pattern=["state1"]
        for step in range(1,T+1):
            pattern.extend([f"event{step}",f"state{step+1}"])
        info["bad_state_or_event_numbering"]+=int(markers[ix]!=pattern)
        sentences=list(map(norm,row["sentence_texts"]))
        texts[tuple(sentences)]+=1
        parts=list(map(norm,row["participants"]))
        names.update(parts)
        info["same_sentence_reused_in_paragraph"]+=T-len(set(sentences))
        info["same_name_extra_slots"]+=P-len(set(parts))
        info["paragraphs_repeated_names"]+=int(len(set(parts))!=P)
        info["participants_multiple_aliases"]+=sum(len(canonical_aliases(n))>1 for n in parts)
        occ=[first_mention(sentences,n)for n in parts]
        pos["unmentioned_slots"]+=sum(x is None for x in occ)
        pos["mentioned_slots"]+=sum(x is not None for x in occ)
        has_inversion=False
        for a,b in combinations(range(P),2):
            ma,mb=occ[a],occ[b]
            if ma is None or mb is None:
                pos["pairs_with_unmentioned"]+=1
            elif ma==mb:
                pos["pairs_with_same_first_sentence"]+=1
            elif ma<mb:
                pos["pairs_increasing_first_mention"]+=1
            else:
                pos["pairs_inverted_first_mention"]+=1
                has_inversion=True
            if set(canonical_aliases(parts[a])) & set(canonical_aliases(parts[b])):
                duplicated["alias_overlap_pairs"]+=1
                duplicated["alias_overlap_inconsistent_profiles"]+=int(states[a]!=states[b])
            if parts[a]==parts[b]:
                duplicated["same_name_pairs"]+=1
                duplicated["same_name_inconsistent_profiles"]+=int(states[a]!=states[b])
                duplicated["same_name_post_disagreements"]+=sum(norm(x)!=norm(y) for x,y in zip(states[a][1:],states[b][1:]))
        pos["paragraphs_inverted_first_mentions"]+=int(has_inversion)
    info.update({"raw_groups":len(raw),"distinct_raw_ids":len(set(tsids)),
                 "retained_unique_text":len(texts),"unique_normalized_participants":len(names),
                 "retained_id_descents":sum(a>b for a,b in zip(ids,ids[1:])),
                 "retained_row_inversions":sum(a[0]>=b[0] for a,b in zip(order,order[1:]))})
    return {"raw_json_tsv_group_order_exact":True,"retained_projection_in_source_order":True,
            "matches":dict(info),"sentences_per_paragraph_histogram":dict(bylen),
            "participant_order":dict(pos),"duplicate_slots":dict(duplicated),
            "initial_tsv_state_suffix":1,"terminal_tsv_state_offset_from_T":1}

def sample_rows(order):
    # Plain deterministic features only. t=0 is always a separate bin.
    for i,s in order:
        P,T=axes(s)
        for j,(name,seq) in enumerate(zip(s["participants"],s["states"])):
            c=norm(name)
            for t,raw in enumerate(seq):
                frac=-1 if t==0 else (5*(t-1))//T
                slot=(5*j)//P
                yield i,j,t,norm(raw),{
                    "constant":0,
                    "phase":int(t>0),
                    "step":t,
                    "progress":frac,
                    "slot_time":(slot,frac),
                    "shape_slot_time":(P,T,j,t),
                    "name":(c,int(t>0)),
                    "name_time":(c,frac),
                    "same_name_same_t_in_para":(i,c,t),
                    "one_output_per_participant_in_para":(i,j),
                    "single_prefix_name":(tuple(map(norm,s["sentence_texts"][:t])),c)}

def attainability(order):
    tabs=defaultdict(lambda:defaultdict(Counter))
    total=0
    for i,j,t,y,f in sample_rows(order):
        if t==0:
            continue
        total+=1
        for a,k in f.items():
            tabs[a][k][y]+=1
    out={}
    for a,counts in tabs.items():
        c=sum(max(tab.values())for tab in counts.values())
        out[a]={"n":total,"contexts":len(counts),
                "multiple_references":sum(len(tab)>1 for tab in counts.values()),
                "rows_in_ambiguous_contexts":sum(sum(tab.values())for tab in counts.values() if len(tab)>1),
                "post_upper":c,"unavoidable":total-c,"upper_fraction":c/total}
    return out

def mode(full,remove):
    # Stable Unicode codepoint tie break. Withheld paragraph counts are
    # subtracted from every level of the chosen feature hierarchy.
    best=None; top=0
    for y,n in full.items():
        support=n-remove.get(y,0)
        if support>top or (support==top and top and y<best):
            top=support;best=y
    return best

FEATURES=("phase","step","progress","slot_time","shape_slot_time","name","name_time")
PATHS={
  "lopo_global":["phase"],
  "lopo_named_global":["concrete_phase"],
  "lopo_step":["step","phase"],
  "lopo_progress":["progress","phase"],
  "lopo_relative_slot_progress":["slot_time","progress","phase"],
  "lopo_shape_slot_step":["shape_slot_time","slot_time","progress","phase"],
  "lopo_name":["name","phase"],
  "lopo_name_progress":["name_time","name","progress","phase"]}
def predictions(order):
    all_counts=defaultdict(Counter)
    withheld=defaultdict(Counter)
    def insert(i,f,k,y):
        all_counts[f,k][y]+=1
        withheld[i,f,k][y]+=1
    for i,j,t,y,feat in sample_rows(order):
        for a in FEATURES:
            insert(i,a,feat[a],y)
        if tag(y)=="named":
            insert(i,"concrete_phase",feat["phase"],y)
    cache={}
    def read(i,a,k):
        ix=(i,a,k)
        if ix not in cache:
            cache[ix]=mode(all_counts[a,k],withheld[ix])
        return cache[ix]
    roster=["absent","unknown","participant_literal","first_alias_literal","lopo_rotated_name",*PATHS]
    coverage=defaultdict(Counter)
    for arm in roster:
        pred=[]
        for i,s in order:
            P,T=axes(s)
            guesses=[]
            for j,n in enumerate(s["participants"]):
                seq=[]
                for t in range(T+1):
                    slot=5*j//P; step=-1 if not t else 5*(t-1)//T
                    key={"phase":int(t>0),"concrete_phase":int(t>0),"step":t,"progress":step,
                         "slot_time":(slot,step),"shape_slot_time":(P,T,j,t),
                         "name":(norm(n),int(t>0)),"name_time":(norm(n),step)}
                    if arm in ("absent","unknown","participant_literal","first_alias_literal"):
                        guess={"absent":"-","unknown":"?","participant_literal":n,
                               "first_alias_literal":n.split(";")[0].strip()}[arm]
                    else:
                        if arm=="lopo_rotated_name":
                            key["name"]=(norm(s["participants"][(j+1)%P]),int(t>0))
                            path=PATHS["lopo_name"]
                        else:
                            path=PATHS[arm]
                        guess=None
                        for a in path:
                            guess=read(i,a,key[a])
                            if guess is not None:
                                if t:coverage[arm][a]+=1
                                break
                        check(guess is not None,"no fallback")
                    seq.append(guess)
                guesses.append(seq)
            pred.append(guesses)
        yield arm,pred,dict(coverage[arm])

def bound_copy(order):
    by=defaultdict(Counter); totals=Counter()
    strata=defaultdict(Counter)
    for i,s in order:
        text=list(map(norm,s["sentence_texts"]))
        words=" ".join(text)
        aliases={a for name in s["participants"] for a in canonical_aliases(name)}
        for each in s["states"]:
            ref=list(map(norm,each))
            path=Counter()
            known=0
            for t,y in enumerate(ref):
                if tag(y)!="named":
                    if t:
                        totals["post_free_tags"]+=1
                    continue
                if not t:
                    totals["initial_named"]+=1
                else:
                    totals["post_named"]+=1
                    known+=1
                group=["initial"] if t==0 else ["post"]
                if t:
                    group.append("changed_named" if y!=ref[t-1] else "stable_named")
                if t==len(text):
                    group.append("terminal")
                for key in group:
                    totals[key+"_named_total"]+=1
                prev=" ".join(text[:t])
                chars_prefix=y in prev
                in_sentence=t>0 and y in text[t-1]
                each_sentence=any(y in z for z in text)
                by_word=any(lexical_match(z,y) for z in text)
                prefix_by_word=any(lexical_match(z,y) for z in text[:t])
                prefix_single=any(y in z for z in text[:t])
                candidates={
                    "current_substring":in_sentence,
                    "current_wordbounded":t>0 and lexical_match(text[t-1],y),
                    "prefix_joined_substring":chars_prefix,
                    "prefix_single_substring":prefix_single,
                    "prefix_single_wordbounded":prefix_by_word,
                    "prefix_single_or_alias":prefix_single or y in aliases,
                    "paragraph_single_substring":each_sentence,
                    "paragraph_single_wordbounded":by_word,
                    "paragraph_joined_substring":y in words,
                    "paragraph_or_alias":each_sentence or y in aliases,
                    "alias_only":y in aliases}
                for n in (1,2,3,4):
                    candidates["prefix_max_%d_words"%n]=prefix_by_word and len(y.split())<=n
                    candidates["paragraph_max_%d_words"%n]=by_word and len(y.split())<=n
                for k,ok in candidates.items():
                    for g in group:
                        by[k][g]+=int(ok)
                    if not ok:
                        path[k]+=1
                if t:
                    if in_sentence:src="visible_current"
                    elif prefix_single:src="earlier_only"
                    elif each_sentence:src="future_only"
                    elif y in words:src="cross_sentence_only"
                    else:src="not_in_joined"
                    strata["coverage"][src]+=1
                    strata["new" if y!=ref[t-1] else "stable"][src]+=1
                    strata["prevalence"][src+"_alias_match"]+=int(y in aliases)
            totals["participants"]+=1
            totals["participants_with_post_named"]+=int(known>0)
            for k in by:
                by[k]["trajectory_infeasible"]+=int(bool(path[k]))
    totals["n_post"]=totals["post_free_tags"]+totals["post_named"]
    for k,v in by.items():
        v["trajectory_feasible"]=totals["participants"]-v["trajectory_infeasible"]
        v["post_free_tag_upper"]=v["post"]+totals["post_free_tags"]
        v["named_post_fraction"]=v["post"]/totals["post_named"]
        v["upper_fraction"]=v["post_free_tag_upper"]/totals["n_post"]
    return {"totals":dict(totals),"available":dict(by),"named_visibility":dict(strata)}

def statistic(order,second):
    summary={}
    main={"post","raw_post","post_tag","post_exists","terminal","terminal_tag","trajectory","paragraph",
          "named_location","changed_cells","stable_cells","transition","changed_event"}
    truth=[s["states"]for i,s in order]
    for arm,pred,hit in predictions(order):
        _,obs=eval_arm(order,pred,truth)
        c,g,_,_=audit(pred,second)
        for measure,v in obs["scores"].items():
            check(c[measure]==v["n"] and len(g[measure])==v["correct"],"independent count")
        summary[arm]={"correct":{k:v["correct"]for k,v in obs["scores"].items()if k in main},
                      "source_counts_post":hit, "accuracy":obs["scores"]["post"]["accuracy"],
                      "tag_macro_f1":obs["tags"]["macro_f1_fixed_classes"],
                      "transition_macro_f1":obs["events"]["macro_f1_fixed_classes"]}
    return {"denominators":{k:v["n"]for k,v in obs["scores"].items() if k in main},"arms":summary}

def direct_lopo(order):
    # A second, explicit exclusion implementation for all post-state global
    # and name-only votes, no subtraction and no in-paragraph target leakage.
    data={i:[(norm(name),tuple(map(norm,seq[1:])))for name,seq in zip(s['participants'],s['states'])]
          for i,s in order}
    def argmax(tab):
        return min(tab,key=lambda s:(-tab[s],s))
    good=Counter()
    for i,entries in data.items():
        freq=Counter()
        nfreq=defaultdict(Counter)
        for j,x in data.items():
            if i==j:continue
            for name,seq in x:
                freq.update(seq); nfreq[name].update(seq)
        global_mode=argmax(freq)
        for name,seq in entries:
            pick=argmax(nfreq[name]) if nfreq[name] else global_mode
            good["global"]+=seq.count(global_mode)
            good["name"]+=seq.count(pick)
            good["name_known_cells"]+=int(bool(nfreq[name]))*len(seq)
    return dict(good)

def run(base,train):
    trainbytes=train.read_bytes()
    check(sha(trainbytes)==FIXED,"retained projection identity")
    order=projected(base,"train")
    check(trainbytes==b"".join(jsonb(r)for i,r in order),"retained rows")
    second=rows(base,"train",None)
    report={"scope":"training only","train_sha256":FIXED,
            "dimensions":denominators(order),"order":ordering(base,order,second),
            "feature_upper":attainability(order),"copy_upper":bound_copy(order),
            "frequency_baselines":statistic(order,second),"independent_lopo":direct_lopo(order)}
    verify=report["independent_lopo"]
    arms=report["frequency_baselines"]["arms"]
    check(verify["global"]==arms["lopo_global"]["correct"]["post"],"global count")
    check(verify["name"]==arms["lopo_name"]["correct"]["post"],"name count")
    check(verify["name_known_cells"]==arms["lopo_name"]["source_counts_post"]["name"],"name support")
    return report

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("training",type=Path)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    v=run(a.source,a.training)
    print(write(a.report,jsonb(v)))
