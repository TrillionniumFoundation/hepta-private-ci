"""Frozen GSM8K students, one external file, two input views. No adaptation on the target."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha1,sha256
from itertools import combinations
from pathlib import Path
import json
import os
import sys
import numpy as np

import calc_edit as e

p,s,check = e.p,e.s,e.check
TARGET = "aad093525105c6331581d7082250b9c22578271e"
NAMES = (*e.METHODS,"human","shared","vote")
NEW_OWNER = 4


def freeze(root):
    source = p.data(root)
    questions = s.queries(source["test"])
    prior_text = set(questions) | {json.loads(r)["question"] for r in source["train"]}
    features = list(map(p.features,questions))
    receipt = json.loads((p.HERE/"calc_edit.json").read_bytes())
    manual,_ = s.public_training(source["train"])
    peers = [s.Cell(i) for i in range(4)]
    models = {(g,k):e.Learner(k) for g in e.FEEDBACK for k in e.METHODS}
    for b in range(8):
        ids = [j for j in range(s.N) if 8*j//s.N==b]
        x,spans,items = e.candidates(ids,features,manual,peers)
        decisions = {key:e.choose(model,x,spans) for key,model in models.items()}
        digest = p.digest([[a,k,decisions[a,k]] for a in e.FEEDBACK for k in e.METHODS])
        check(digest==receipt["sealed"][b],"source policy")
        if b==7:
            break
        truths = [str(p.final(json.loads(source["test"][j+1])["answer"])) for j in ids]
        for key,m in models.items():
            if key[1]!="nearest":
                idx,y,_ = e.execute(ids,features,spans,items,decisions[key],truths,key[0]=="all")
                m.update(x[idx],y)
        for j,truth in zip(ids,truths,strict=True):
            d = json.loads(source["example_model_solutions"][j+1])[p.TEACHERS[j%4]]
            plan,_ = p.lesson(features[j],d["solution"],F(truth),model=True)
            if plan:
                peers[j%4].add(s.unit(j,j%4,features[j],plan))
    check(len(manual.by_id)==5248 and sum(len(m.by_id) for m in peers)==396)
    return [manual,*peers],{k:models["selected",k] for k in e.METHODS},prior_text


def rank(cells,f):
    all_rows = []
    winners = []
    width = len(f.values)
    for cell in cells:
        eligible = Counter()
        for word in f.terms:
            eligible.update(cell.postings.get((width,word),()))
        offers = []
        for idx,n in eligible.items():
            r = cell.by_id[idx]
            offers.append((n,len(f.terms)+len(r.words)-n,r))
        if offers:
            winners.append(min(offers,key=order))
            all_rows.extend(offers)
    return sorted(winners,key=order),sorted(all_rows,key=order)[:16]


def order(offer):
    a,b,r = offer
    return (-F(a,b),r.index)


def vote(top):
    support = defaultdict(F)
    for a,b,record in top:
        support[record.plan] += F(a,b)**2
    if not top:
        return None
    return max(top,key=lambda t:support[t[2].plan])[2].index


def predict(cells,models,text):
    f = p.features(text)
    bids,top = rank(cells,f)
    x = np.asarray([e.describe(candidate,f,bids,NEW_OWNER) for candidate in bids]).reshape(-1,e.DIM)
    picks = []
    for name in e.METHODS:
        answer = e.choose(models[name],x,[(0,len(bids))])[0]
        picks.append(bids[answer][2].index if answer>=0 else None)
    main = [r.index for _,_,r in bids]
    picks += [next((k for k in main if k<0),None),next((k for k in main if k>=0),None),vote(top)]
    broad = list(dict.fromkeys(main+[r.index for _,_,r in top]))
    check(not broad or picks[0]==broad[0])
    check(all(v is None or v in broad for v in picks))
    return [picks,main,broad]


def input_rows(raw):
    # Project only the two text fields. The benchmark ID is not a cell ID.
    return [(r["Body"],r["Question"]) for r in json.loads(raw)]


def assess(forecasts,texts,truths,families,book):
    scores = {k:[0]*len(texts) for k in (*NAMES,"oracle5","oracle_union")}
    attempts = Counter()
    calls = Counter()
    unique = []
    for j,(picks,main,broad) in enumerate(forecasts):
        values = p.features(texts[j]).values
        cache,hit = {},{}
        for i in broad:
            record = book[i]
            if record.plan not in cache:
                offer = s.predict(record,values)
                cache[record.plan] = (int(offer[-1]==truths[j]),offer[3])
            hit[i] = cache[record.plan]
        unique.append(len(cache))
        for key,i in zip(NAMES,picks,strict=True):
            if i is not None:
                scores[key][j] = hit[i][0]
                attempts[key] += 1
                calls[key] += hit[i][1]
        scores["oracle5"][j] = int(any(hit[i][0] for i in main))
        scores["oracle_union"][j] = int(any(hit[i][0] for i in broad))
    out = {}
    for key,rows in scores.items():
        delta = [x-y for x,y in zip(rows,scores["nearest"],strict=True)]
        out[key] = dict(correct=sum(rows),new=delta.count(1),lost=delta.count(-1),
                        pairs=sum(rows[a]*rows[b] for a,b in families))
        if key in NAMES:
            out[key].update(attempts=attempts[key],calls=calls[key])
    return dict(methods=out,unique_programs=sum(unique),peak=max(unique))


def report(root,path,folder=None):
    cells,models,seen = freeze(root)
    book = {j:r for cell in cells for j,r in cell.by_id.items()}
    raw = path.read_bytes()
    check(len(raw)==339970 and sha1(b"blob 339970\0"+raw).hexdigest()==TARGET)
    rows = input_rows(raw)
    check(len(rows)==1000)
    views = {"full":[a+" "+b for a,b in rows],"body":[a for a,b in rows]}
    if folder is not None:
        folder.mkdir(exist_ok=False,mode=0o700)
    plans,seals = {},{}
    for mode,items in views.items():
        results = [predict(cells,models,item) for item in items]
        if folder is not None:
            with (folder/(mode+".json")).open("xb") as f:
                f.write(p.canonical(results).encode())
                f.flush()
                os.fsync(f.fileno())
        seals[mode] = p.digest(results)
        plans[mode] = results
    # Only now parse the answer field. No target question contributes to another.
    truths = [str(F(r["Answer"])) for r in json.loads(raw,parse_float=str)]
    groups = defaultdict(list)
    for j,text in enumerate(views["body"]):
        groups[text].append(j)
    families = [(a,b) for ids in groups.values() for a,b in combinations(ids,2) if truths[a]!=truths[b]]
    for ids in groups.values():
        check(len({p.digest(plans["body"][i]) for i in ids})==1)
    result = {k:assess(plans[k],texts,truths,families,book) for k,texts in views.items()}
    check(all(p.digest(plans[k])==v for k,v in seals.items()))
    check(all(r["pairs"]==0 for r in result["body"]["methods"].values() if "attempts" in r))
    full = {k:r["correct"] for k,r in result["full"]["methods"].items()}
    main = (full["write"]>max(full["human"],full["nearest"]) and
            full["write"]>=max(full["linear"],full["residual"]) and
            full["write"]>result["body"]["methods"]["write"]["correct"])
    more = (full["oracle_union"]>full["oracle5"] and full["vote"]>max(full["write"],full["nearest"]))
    return result|dict(sealed=seals,identical=sum(q in seen for q in views["full"]),questions=len(rows),
         bodies=len(groups),multi=sum(len({truths[j] for j in v})>1 for v in groups.values()),pairs=len(families),
         source=TARGET,transfer=main,expansion=more,production=False)


if __name__=="__main__":
    print(p.canonical(report(*map(Path,sys.argv[1:]))))
