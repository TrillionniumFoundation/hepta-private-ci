"""Post-commit aggregate diagnostics. Reads original source keys and frozen predictions only."""
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction as F
import hashlib
from itertools import combinations, product
import json
from pathlib import Path
import re
import sys
import unicodedata

D=Path(__file__).resolve().parent
PRED="6221b53ea71cf4c134f369464435be535c917577fb114b5738d4f02eba7c0e75"
LOCK="e0df9a39c5db8abd790f837fe7f685b4920b64e28f71e70bef137222572713fb"
MODEL="d8f20dbb15177c0acc3f74ad391ac62031a3e4b82c7d1d65fa36e6f4ddc88751"
PRIMARY="T10_primary"
OLD="T10_previous"


def need(ok):
    if not ok:
        raise ValueError("frozen diagnostic mismatch")


def read(path,sha):
    data=path.read_bytes()
    need(hashlib.sha256(data).hexdigest()==sha)
    return data


def scalar(s):
    if s is None:
        return None
    if "/" in s:
        a,b=s.split("/")
        return F(int(a),int(b))
    return F(Decimal(s))


def option(s):
    t=unicodedata.normalize("NFKC",s).casefold().replace(",","").replace("−","-")
    ans=re.split(r"[:.)]", t, maxsplit=1)[1].strip()
    ans=re.sub(r"^(rs\.?|[$£₹])\s*", "", ans)
    ans=re.sub(r"\s*[a-z/]+$", "", ans)
    return scalar(ans)


def retrieve(folder, lock):
    raw={k:[json.loads(line) for line in read(folder/k, v["sha256"]).splitlines()]
         for k,v in lock["traces"].items()}
    questions=json.loads(read(folder/"questions.json", lock["projection"]["questions.json"]))
    labels=json.loads(read(folder/"labels.json", lock["projection"]["labels.json"]))
    result=[]
    unique=set()
    for q,x in zip(questions,labels,strict=True):
        source=x["source"]
        key=(source,x["index"])
        need(key not in unique)
        unique.add(key)
        r=raw[source][x["index"]]
        if source.startswith("aqua"):
            need(q==r["question"] and x["lang"]=="en")
            opt=[option(item) for item in r["options"]]
            correct=opt["ABCDE".index(r["correct"])]
            need(len(set(opt))==5)
        else:
            need(q==r["input"] and x["lang"]=="zh")
            opt=None
            correct=scalar(r["golden"])
        target=scalar(x["target"])
        need(correct.numerator*target.denominator==target.numerator*correct.denominator)
        result.append(dict(text=q,lang=x["lang"],source=source,opts=opt,grade=r.get("grade"),
                           steps=r.get("reasoning_step"),gold=correct))
    need(len(result)==lock["rows"])
    return result


def state(y,z):
    if z is None:
        return "skip"
    return "right" if y.numerator*z.denominator==y.denominator*z.numerator else "wrong"


def counts(seq):
    c=Counter(seq)
    r,w=c["right"],c["wrong"]
    return dict(n=len(seq),right=r,wrong=w,net=r-4*w,issued=r+w,abstentions=c["skip"])


def verify(s):
    r=counts(s)
    n=r["n"]
    enough=n>=30
    coverage=r["issued"]>=(3*n+19)//20
    positive=r["net"]>0
    return dict(r, enough=enough,coverage_ok=coverage,positive=positive,passed=enough and coverage and positive)


def subset(seq,idx):
    return [seq[i] for i in idx]


def groups(rows,field):
    d=defaultdict(list)
    for i,r in enumerate(rows):
        if r[field] is not None:
            d[str(r[field])].append(i)
    return dict(d)


def paired(a,b,x,y,idx):
    changes=Counter(a[i]+"_to_"+b[i] for i in idx)
    gain=counts(subset(b,idx))["net"]-counts(subset(a,idx))["net"]
    delta=(changes["skip_to_right"]-4*changes["skip_to_wrong"]-changes["right_to_skip"]
           -5*changes["right_to_wrong"]+4*changes["wrong_to_skip"]+5*changes["wrong_to_right"])
    need(gain==delta)
    return dict(counts=dict(changes),net_delta=gain,changed=sum(x[i]!=y[i] for i in idx))


def numbers(q):
    # Surface signatures, no unit conversion, no semantics, no claim about a solver's reasons.
    s=unicodedata.normalize("NFKC",q)
    s=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",s)
    return [F(Decimal(n)) for n in re.findall(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+",s)]


def category(v, nums):
    if not nums:
        return "no_digit"
    if v in nums:
        return "matches_input"
    if v==sum(nums):
        return "sum_all"
    if any(v==a+b or v==abs(a-b) for a,b in combinations(nums,2)):
        return "pair_sum_or_difference"
    if 3<=len(nums)<=8 and any(v==sum(a*b for a,b in zip(nums,signs))
                                for signs in product([-1,1],repeat=len(nums))):
        return "signed_all"
    if any(v==a*b or (b and v==a/b) or (a and v==b/a) for a,b in combinations(nums,2)):
        return "pair_product_or_ratio"
    return "other"


def failures(rows,pred,states):
    out={}
    for lang,idx in groups(rows,"lang").items():
        bad=[i for i in idx if states[i]=="wrong"]
        signature=Counter()
        target=Counter()
        arrows=Counter()
        for i in bad:
            a=numbers(rows[i]["text"])
            p=category(pred[i],a)
            q=category(rows[i]["gold"],a)
            signature[p]+=1
            target[q]+=1
            arrows[p+"_to_"+q]+=1
        need(sum(signature.values())==len(bad))
        data=dict(wrong=len(bad),prediction_signatures=dict(signature),target_signatures=dict(target),
                  signature_pairs=dict(arrows))
        if lang=="en":
            inc=sum(pred[i] in rows[i]["opts"] for i in bad)
            data["wrong_matching_distractor"]=inc
            data["wrong_outside_options"]=len(bad)-inc
        out[lang]=data
    return out


def oracle(rows,states):
    # Truth-aware upper bounds for selectors which cannot invent a new answer.
    out={}
    for kind,group in (("language","lang"),("source","source")):
        for key,idx in groups(rows,group).items():
            by_item=[{s[i] for s in states.values()} for i in idx]
            c=sum("right" in u for u in by_item)
            a=sum(u!={"skip"} for u in by_item)
            guaranteed=set(i for i in idx if states[OLD][i]=="right")
            newly_correct=sum(states[OLD][i]!="right" and
                              any(s[i]=="right" for s in states.values()) for i in idx)
            need(len(guaranteed)+newly_correct==c)
            record=dict(n=len(idx),any_numeric=a,any_correct=c,unanswerable_by_all=len(idx)-a,
                        numeric_without_correct=a-c,correct_not_in_previous=newly_correct)
            if kind=="language":
                minimum=(3*len(idx)+19)//20
                bound=None if a<minimum else c-4*max(0,minimum-c)
                exact=max((5*min(k,c)-4*k for k in range(minimum,a+1)),default=None)
                need(bound==exact)
                required=4*minimum//5+1
                record.update(minimum=minimum,max_net_at_required_coverage=bound,
                              positive_requires_correct=required,
                              missing_correct_for_any_pass=max(0,required-c),
                              pass_impossible=bound is None or bound<=0)
            out[key]=record
    return out


def run(folder,predictions):
    registered=json.loads(read(D/"SUBMITTED.json",PRED))
    lock=json.loads(read(D/"LOCK.json",LOCK))
    need(registered["model"]==MODEL and registered["panel_lock"]==LOCK and registered["primary"]==PRIMARY)
    guesses={}
    for k,v in registered["runs"].items():
        z=json.loads(read(predictions/(k+".json"),v["answer"]))
        need(len(z)==lock["rows"] and sum(x is not None for x in z)==v["issued"])
        guesses[k]=[scalar(x) for x in z]
    need(sorted(guesses)==sorted(registered["arms"]) and len(guesses)==10)
    rows=retrieve(folder,lock)
    states={k:[state(r["gold"],g) for r,g in zip(rows,x,strict=True)] for k,x in guesses.items()}
    sources=groups(rows,"source")
    langs=groups(rows,"lang")
    strata={name:groups(rows,name) for name in ("grade","steps")}
    frozen=json.loads((D/"RESULTS.json").read_bytes())
    need(frozen["predictions"]==PRED and frozen["model"]==MODEL and frozen["panel_lock"]==LOCK)
    need(frozen["primary"]==PRIMARY and set(frozen["scores"])==set(guesses))
    by_source={}
    paired_main={}
    conditional={}
    review={}
    for k,s in states.items():
        official=frozen["scores"][k]
        by_source[k]={name:counts(subset(s,ii)) for name,ii in sources.items()}
        total=verify(s)
        total.pop("passed")
        need(total==official["total"])
        lang={name:verify(subset(s,ii)) for name,ii in langs.items()}
        need(lang==official["languages"] and all(x["passed"] for x in lang.values())==official["both_passed"])
        paired_main[k]={name:paired(s,states[PRIMARY],guesses[k],guesses[PRIMARY],ii)
                        for name,ii in {**langs,"all":range(len(rows))}.items()}
        if k in (PRIMARY,OLD):
            conditional[k]={field:{name:counts(subset(s,ii)) for name,ii in group.items()}
                            for field,group in strata.items()}
            review[k]=failures(rows,guesses[k],s)
    need(frozen["joint_pass"]==frozen["scores"][PRIMARY]["both_passed"])
    same=[k for k in guesses if registered["runs"][k]["answer"]==registered["runs"][PRIMARY]["answer"]]
    return dict(verified_all_language_source_references=True, exact_bytes_as_primary=sorted(same),
                descriptive_only=True, oracle_no_new_values=oracle(rows,states), source=by_source, cmath=conditional,
                transitions_to_primary=paired_main, wrong_surface=review,
                fixed_prediction_manifest=PRED, model=MODEL, panel_lock=LOCK)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
