"""Independent protocol checker. Replay only a pinned normalized input and frozen reports."""
import argparse
from collections import Counter, defaultdict, deque
from datetime import datetime
from hashlib import sha256
import json
from math import gcd, lcm
from pathlib import Path
import re
import struct

HERE=Path(__file__).resolve().parent
FROZEN=HERE.with_name("causal_blind_grid_20261229")
LOCK="150ed7195a5b7791530016e109f2b2aaf37b3cb4aea119bdbc2e26246d678e7e"
UNIT=1<<149
SQUARE=UNIT*UNIT
SIGN=1<<48
SIZES=["0.1B","0.5B","1B"]
CAND=("four_half","jeffreys_half")
CONTROLS=("parent","guard","four","jeffreys","laplace","constant90","ewma","sma4")
EXTRA=("raw_four_half","raw_jeffreys_half","four_full","jeffreys_full")
MODEL_NAMES=CAND+CONTROLS+EXTRA


def ensure(test,label):
    if not test:
        raise ValueError(label)


def digest(b):
    return sha256(b).hexdigest()


def canonical(obj):
    return json.dumps(obj,allow_nan=False,sort_keys=True,separators=(",",":")).encode()


def document(raw):
    def distinct(pairs):
        record={}
        for k,v in pairs:
            ensure(k not in record,"duplicate JSON key")
            record[k]=v
        return record
    return json.loads(raw,object_pairs_hook=distinct)


def sealed(root,name,pin):
    raw=(root/name).read_bytes()
    ensure(digest(raw)==pin,name)
    return raw


def commitments(root,name,pin):
    lines=sealed(root,name,pin).decode("ascii").splitlines()
    contents={}
    for line in lines:
        ensure(re.fullmatch(r"[a-f0-9]{64}  [a-zA-Z0-9][a-zA-Z0-9_.-]*",line),"digest format")
        file=line[66:]
        ensure(file not in contents,"duplicate path")
        contents[file]=sealed(root,file,line[:64])
    return contents


def units(code,is_q24):
    # Every positive binary32, including subnormals, is an integer multiple of 2^-149.
    if is_q24:
        y=code<<125
    else:
        exp,frac=divmod(code,1<<23)
        y=frac if exp==0 else ((1<<23)+frac)<<(exp-1)
    ensure(0<=y<=UNIT,"probability bound")
    return y


def alert(q,cost):
    return q<UNIT//2 if cost==1 else q<=5*UNIT//6


def frozen(root=FROZEN):
    src=commitments(root,"FORECAST.sha256",LOCK)
    prereg=commitments(root,"DESIGN.sha256",digest(src["DESIGN.sha256"]))
    roster=document(prereg["ROSTER.json"])["repositories"]
    bank=bytes.fromhex(b"".join(src[f"BANK_{i:02d}.hex"] for i in range(4)).decode("ascii"))
    grid=document(src["GRID.json"])
    ensure(digest(bank)==grid["bank_sha256"] and len(bank)==1024*78,"score bank")
    expect={(size,kind,c) for size in SIZES for kind in ("q24","fp32") for c in (1,5)}
    columns={}
    for spec in grid["cells"]:
        scale,fmt,c=spec["size"],spec["encoding"],spec["cost"]
        cols=spec["columns"]
        ensure(set(cols)==set(MODEL_NAMES),"readout key")
        tables={}
        for tag,j in cols.items():
            words=struct.unpack_from("<256I",bank,1024*j)
            tables[tag]=[units(w,fmt=="q24") for w in words]
        for tag in CAND:
            for i,v in enumerate(tables["parent"]):
                ensure(alert(v,c)==alert(tables[tag][i],c),"full grid decision")
        columns[scale,fmt,c]=tables
    ensure(len(roster)==48 and set(columns)==expect,"frozen shape")
    return roster,columns


def parse_time(s):
    ensure(type(s) is str and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",s),
           "timestamp")
    return datetime.fromisoformat(s[:-1])


def schedule(row,ids):
    # Merge a stream of query starts with a separate stream of disclosures.
    # A target created at second t is evaluated before any disclosure at t.
    events=[]
    seen_sha=set()
    for source in ("history","targets"):
        probe=source=="targets"
        seq=row[source]
        ensure(type(seq) is list and len(seq)<=(24 if probe else 200),"length")
        order=[]
        for item in seq:
            ensure(set(item)=={"created_at","updated_at","id","conclusion","head_sha"},"fields")
            rid=item["id"]
            ensure(type(rid) is int and rid>0 and rid not in ids,"run identity")
            ids.add(rid)
            commit=item["head_sha"]
            ensure(re.fullmatch("[0-9a-f]{40}",commit) and commit not in seen_sha,"commit")
            seen_sha.add(commit)
            start=parse_time(item["created_at"])
            end=parse_time(item["updated_at"])
            lo,hi,limit=((datetime(2026,12,1),datetime(2026,12,28),datetime(2026,12,29)) if probe
                         else (datetime(2026,11,1),datetime(2026,12,1),datetime(2026,12,1)))
            ensure(lo<=start<hi and start<=end<limit,"temporal boundaries")
            order.append((start,rid))
            ensure(item["conclusion"] in ("failure","success"),"truth")
            y=int(item["conclusion"]=="success")
            if probe:
                events.append((start,0,rid,y))
            events.append((end,1,rid,y))
        ensure(order==sorted(order),"record order")
    tape=deque(maxlen=8)
    prefix=0
    pairs=[]
    ordered=[]
    for _,kind,rid,y in sorted(events):
        if kind:
            tape.append(rid)
            prefix=((prefix<<1)&255)|y
        else:
            ensure(len(tape)==8,"history too short")
            pairs.append((prefix,y))
            ordered.append([rid,prefix,list(tape)])
    return pairs,digest(canonical(ordered))


def population(rows):
    active=[r for r in rows if r["targets"]>0]
    return dict(enrolled=len(rows),observed=len(active),targets=sum(r["targets"] for r in active),
                successes=sum(r["successes"] for r in active),failures=sum(r["failures"] for r in active),
                repos_with_failures=sum(int(r["failures"]>0) for r in active))


def preprocess(rows,roster):
    ensure(type(rows) is list and len(rows)==len(roster)==48,"enrollment")
    indices=[]
    sources=[]
    identifiers=set()
    words=set()
    strata=defaultdict(list)
    counts=Counter()
    for i,row in enumerate(rows,1):
        spec=roster[i-1]
        ensure(set(row)=={"repo","order","status","workflow","history","targets"},"source keys")
        ensure(row["repo"]==spec["repo"] and type(row["order"]) is int and row["order"]==spec["order"]==i,
               "repository assignment")
        state=row["status"]
        w=row["workflow"]
        nh=len(row["history"])
        ensure(w is None or type(w) is int and w>0,"workflow")
        ensure(state in {"unknown","ok","ineligible"},"status")
        ensure((state=="ok" and w and nh>=8) or (state=="unknown" and not row["targets"]) or
            (state=="ineligible" and nh<8 and not row["targets"]),"source status")
        pairs,provenance=schedule(row,identifiers)
        counts[state]+=1
        n=len(pairs)
        positives=sum(y for _,y in pairs)
        if pairs:
            sources.append(Counter(pairs))
        words.update(x for x,_ in pairs)
        meta=dict(order=i,stratum=spec["stratum"],history=nh,targets=n,status=state,
                  successes=positives,failures=n-positives,words=bytes(x for x,_ in pairs).hex(),
                  ordered_run_and_context_digest=provenance)
        indices.append(meta)
        strata[spec["stratum"]].append(meta)
    cohort=population(indices)
    cohort["sufficient"]=all(cohort[k]>=v for k,v in {
        "observed":24,"targets":240,"successes":20,"failures":20,"repos_with_failures":6}.items())
    meta=dict(coverage=cohort,strata={k:population(a) for k,a in strata.items()},
              stage=dict(ok=counts["ok"],unknown=counts["unknown"],ineligible=counts["ineligible"],
                         with_targets=len(sources),ok_without_targets=counts["ok"]-len(sources),
                         retained_records=len(identifiers),distinct_prefixes=len(words)))
    return sources,indices,meta


def ratio(n,d):
    divisor=gcd(n,d)
    n,d=n//divisor,d//divisor
    return f"{n}/{d}" if d!=1 else str(n)


def upper_tail(wins,losses):
    # Count paths with at most 'losses' failures. Scale every tail to 2^48.
    n=wins+losses
    ensure(0<=n<=48,"sign denominator")
    counts=[1]+[0]*losses
    for _ in range(n):
        for i in range(losses,0,-1):
            counts[i]+=counts[i-1]
    return sum(counts)<<(48-n)


def corrected(tests):
    # Holm in terms of suffix cardinalities, with one evaluation per distinct tied p.
    return {name:min(SIGN,max(t*sum(j>=t for j in tests.values())
                  for t in set(tests.values()) if t<=value)) for name,value in tests.items()}


def metrics(cohort,scale,cols,parent32,cost):
    wden=scale*len(cohort)
    total=sum(sum(repo.values()) for repo in cohort)
    report={}
    brier={}
    fees={}
    for model in ("always","never")+MODEL_NAMES:
        learned=model in cols
        num=0
        bill=0
        fees[model]=0
        scores=[]
        confusion=Counter()
        flipped=lost=gained=added32=adjusted=0
        for repo in cohort:
            subtotal=0
            charge=0
            for (context,y),n in repo.items():
                if learned:
                    v=cols[model][context]
                    subtotal+=n*(UNIT*y-v)**2
                    predicted=alert(v,cost)
                else:
                    predicted=model=="always"
                confusion[predicted,y]+=n
                if predicted and y:
                    charge+=n
                if not predicted and not y:
                    charge+=n*cost
                parent=alert(cols["parent"][context],cost)
                fp32=alert(parent32[context],cost)
                flipped+=n*(predicted!=parent)
                lost+=n*(not y and parent and not predicted)
                gained+=n*(not y and predicted and not parent)
                added32+=n*(not y and fp32 and not predicted)
                if model in CAND:
                    adjusted+=n*(cols["raw_"+model][context]!=v)
            num+=subtotal
            bill+=charge
            factor=scale//sum(repo.values())
            scores.append(factor*subtotal)
            fees[model]+=factor*charge
        if model in CAND:
            ensure(not flipped,"event alarm mismatch")
        tp,tn=confusion[True,0],confusion[False,1]
        fp,fn=confusion[True,1],confusion[False,0]
        ensure(total==tp+tn+fp+fn and bill==fp+cost*fn,"counts")
        brier[model]=scores
        report[model]=dict(tp=tp,tn=tn,fp=fp,fn=fn,alarm_flips=flipped,new_misses=lost,rescued=gained,
            cross_new_misses=added32,fnr=fn/(fn+tp) if fn+tp else None,fpr=fp/(fp+tn) if fp+tn else None,
            fee=fees[model]/wden,fee_micro=bill/total,
            projections=adjusted if model in CAND else None,
            brier=sum(scores)/(wden*SQUARE) if learned else None,brier_micro=num/(total*SQUARE) if learned else None)
    return report,brier,fees


def contrasts(candidate,rivals,denominator,charge):
    diffs=[r-a for r,a in zip(rivals,candidate,strict=True)]
    diff=sum(diffs)
    pop=len(diffs)
    wins=sum(v>0 for v in diffs)
    losses=sum(v<0 for v in diffs)
    test=upper_tail(wins,losses)
    loo=None
    stable=False
    if pop>1:
        # Enumerate every omission separately.
        reduced=[sum(diffs[:i]+diffs[i+1:]) for i in range(pop)]
        stable=all(v>0 for v in reduced)
        loo=[x/((pop-1)*denominator*SQUARE) for x in (min(reduced),max(reduced))]
    den=pop*denominator*SQUARE
    return dict(delta=diff/den,delta_exact=ratio(diff,den),wins=wins,losses=losses,
                ties=diffs.count(0),loo=loo,loo_positive=stable,p=test/SIGN,p_exact=ratio(test,SIGN),
                fee_delta=charge/(denominator*pop),fee_no_worse=charge>=0),test,diff


def outcomes(cohort,book,enough):
    if not cohort:
        empty={size+"_"+arm:dict(historical=None,margin=None,transfer="insufficient")
               for size in SIZES for arm in CAND}
        return {},empty
    denominator=lcm(*(sum(x.values()) for x in cohort))
    den=len(cohort)*denominator*SQUARE
    evidence=defaultdict(list)
    files={}
    for (size,kind,cost),cols in book.items():
        data,sq,bill=metrics(cohort,denominator,cols,book[size,"fp32",cost]["parent"],cost)
        pairs={}
        for arm in CAND:
            pairs[arm]={}
            for control in CONTROLS:
                item,test,gap=contrasts(sq[arm],sq[control],denominator,bill[control]-bill[arm])
                pairs[arm][control]=item
                evidence[size+"_"+arm].append((control,test,gap,item["loo_positive"],item["fee_no_worse"],
                    data[arm]["cross_new_misses"],bill[arm]<=min(bill["always"],bill["never"])))
        files[f"CELL_{size}_{cost}_{kind}.json"]=dict(metrics=data,comparisons=pairs)
    family={k:max(r[1] for r in rows) for k,rows in evidence.items()}
    ensure(len(family)==6,"Holm family")
    holm=corrected(family)
    decisions={}
    def verdict(ok):
        return ("pass" if ok else "fail") if enough else "insufficient"
    for key,entries in evidence.items():
        ensure(len(entries)==32,"intersection terms")
        parent=[e[2] for e in entries if e[0]=="parent"]
        protection=[e[2] for e in entries if e[0]=="guard"]
        nominal=min(parent)>0
        large=min(parent)*100>den
        better=min(e[2] for e in entries)>0
        stable=all(e[3] for e in entries)
        safe=all(e[5]==0 for e in entries)
        fee=all(e[4] for e in entries)
        static=all(e[6] for e in entries)
        significant=20*holm[key]<=SIGN
        decisions[key]=dict(historical=nominal,formal_history=verdict(nominal),margin=large,
            formal_margin=verdict(large),guard=min(protection)>0,cross_safe=safe,
            every_brier=better,every_loo=stable,both_costs=fee,static_costs=static,
            intersection_p=family[key]/SIGN,holm_p=holm[key]/SIGN,holm_exact=ratio(holm[key],SIGN),
            holm_pass=significant,coverage_pass=enough,transfer=verdict(better and stable and safe and fee and significant))
    return files,decisions


def reconstruct(raw,table):
    roster,book=table
    cohort,index,info=preprocess(document(raw),roster)
    files,decisions=outcomes(cohort,book,info["coverage"]["sufficient"])
    files["INDEX.json"]=index
    files["SUMMARY.json"]=dict(**info,input_sha256=digest(raw),screened_input=True,
                forecasts=LOCK,authority="DENY_ALL",summaries=decisions)
    return {name:canonical(value)+b"\n" for name,value in files.items()}


def verify(raw,input_pin,result_root,results_pin,table):
    ensure(digest(raw)==input_pin,"input identity")
    actual=commitments(result_root,"RESULTS.sha256",results_pin)
    expected=reconstruct(raw,table)
    ensure(set(expected)==set(actual),"file set")
    for name,blob in expected.items():
        ensure(actual[name]==blob,"mismatched independently reconstructed "+name)
    summary=document(expected["SUMMARY.json"])
    denom=summary["coverage"]
    return dict(input_sha256=input_pin,results_sha256=results_pin,forecasts_sha256=LOCK,
                coverage=denom,targets=denom["targets"],paired_probes=24*denom["targets"],
                files={name:digest(b) for name,b in expected.items()},
                exact_bytes=sum(map(len,expected.values())),cells=len(expected)-2,
                sign_tests=192 if denom["targets"] else 0,
                decisions=summary["summaries"],all_reports_byte_identical=True,
                authority="DENY_ALL",network_requests=0,upstream_selection_rechecked=False)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    p.add_argument("results",type=Path)
    p.add_argument("--input-pin",required=True)
    p.add_argument("--results-pin",required=True)
    p.add_argument("--new",type=Path,required=True)
    a=p.parse_args()
    detail=verify(a.input.read_bytes(),a.input_pin,a.results,a.results_pin,frozen())
    data=canonical(detail)+b"\n"
    with a.new.open("xb") as f:
        f.write(data)
    print("identical",len(detail["files"]),"files",detail["exact_bytes"],"bytes",
          detail["targets"],"targets","sha256",digest(data))


if __name__=="__main__":
    main()
