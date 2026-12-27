"""Public, simulator-only first instruction comparison. Never emit texts or identifiers."""
from collections import Counter,defaultdict
from dataclasses import dataclass
from hashlib import sha1
import json
from pathlib import Path
import re
import sys

import order_pair as pair
from order_repeat import NAMES,check,ask,fit,generate
from order_public import classify
import order_telecom as tc
import teachers as t

HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Record:
    number: int
    group: str
    owner: int
    cues: int
    words: frozenset
    target: tuple
    previous: tuple


def local(example,group,source,cues):
    first = None
    current = 0
    actions,features = [],[]
    for msg in example["messages"]:
        if msg["role"]=="user":
            names = set() if msg.get("tool_calls") else set(re.findall("[a-z]+",(msg.get("content") or "").lower()))
            current = sum(1<<i for i,c in enumerate(cues) if c in names)
            if first is None and not actions:
                first = current,frozenset(w for w in names if 2<=len(w)<=24)
        elif msg["role"]=="assistant":
            for call in msg.get("tool_calls") or []:
                actions.append(call["name"])
                features.append(current)
    if first is None:
        first = 0,frozenset()
    return Record(example["trial"],group,source,*first,tuple(actions),tuple(features))


def recordset(archive,tele):
    for domain in ("airline","retail"):
        study = t.prepare(archive,domain)
        rows = []
        for i,name in enumerate(NAMES):
            for ep in t.load(archive,domain,name)[1]:
                if ep["reward_info"]["reward"]==1 and classify(ep)[0] in ("repeated","eligible"):
                    rows.append(local(ep,t.prefix.task_root(domain,ep["task_id"]),i,t.prefix.CUES))
        yield domain,rows,study.blocks
    specs = json.loads((HERE/"tele_sources.json").read_bytes())["objects"]
    mapping,rows = {},[]
    for i,entry in enumerate(specs):
        raw = (tele/entry["name"]).read_bytes()
        check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==entry["git_blob"])
        data = json.loads(raw)
        for task in data["tasks"]:
            mapping[tc.td.key(task["id"])] = tc.td.combo(task["id"])
        for ep in data["simulations"]:
            if ep["reward_info"]["reward"]==1 and classify(ep)[0] in ("repeated","eligible"):
                rows.append(local(ep,tc.td.key(ep["task_id"]),i,tc.td.CUES))
    for tag in tc.td.TOPICS:
        yield tag,rows,tc.td.partition((mapping,None,None,None),tag).blocks


def most(votes):
    return min(votes,key=lambda a:(-votes[a],a)) if votes else ()


def empirical(pairs):
    table = defaultdict(Counter)
    for x,y in pairs:
        table[x][y] += 1
    return sum(max(v.values()) for v in table.values())


def nearest(d,table):
    num,den = -1,1
    freq = Counter()
    for x,votes in table.items():
        a,b = len(x&d),len(x|d)
        if b==0:
            a = b = 1
        if a*den>num*b:
            num,den = a,b
            freq.clear()
        if a*den==num*b:
            freq.update(votes)
    return most(freq)


def stream(bank):
    overall,combined = Counter(),Counter()
    before = [0]*3
    sources = defaultdict(Counter)
    grouped = defaultdict(Counter)
    for r in sorted(bank,key=lambda e:(e.number,e.group,e.owner)):
        freq = grouped[r.cues]
        answer = most(freq or overall)
        before[0] += 1
        before[1] += int(answer==r.target)
        before[2] += int(bool(answer) and answer[0]==r.target[0])
        sources[r.owner][r.cues,r.target] += 1
        combined[r.cues,r.target] += 1
        freq[r.target] += 1
        overall[r.target] += 1
    check(len(sources)==3 and combined==sum(sources.values(),Counter()))
    for tag,part in sources.items():
        rest = combined.copy()
        rest.subtract(part)
        check(min(rest.values(),default=0)>=0)
        check(+rest==Counter((r.cues,r.target) for r in bank if r.owner!=tag))
    return overall,grouped,before


def hits(y,z):
    length = next((i for i,(a,b) in enumerate(zip(y,z)) if a!=b),min(len(y),len(z)))
    return [1,int(z==y),int(ask(z)==ask(y)),int(length>0),length,len(y),len(z),int(len(y)==len(z))]


def one(bank,test):
    overall,cue_model,pre = stream(bank)
    mode = most(overall)
    counts = Counter(w for r in bank for w in r.words)
    vocab = frozenset(k for k,v in counts.items() if v>=3)
    neighbors = defaultdict(Counter)
    for row in bank:
        neighbors[row.words&vocab][row.target] += 1
    seen = {ask(r.target) for r in bank}
    c = fit([r.target for r in bank],("transition",))
    pred,_ = pair.behavior(pair.bank([r.target for r in bank]))
    keys = ("mode","cue","nearest","transition","pair","given_transition","given_pair")
    out = {k:[0]*8 for k in keys}
    missing = len([1 for r in test if ask(r.target) not in seen])
    for r in test:
        y = r.target
        q = ask(y)
        z = nearest(r.words&vocab,neighbors)
        bag = ask(z)
        check(bag in seen)
        chosen = [mode,most(cue_model.get(r.cues) or overall),z,generate(bag,c,"transition"),
                  pair.rollout(pred,bag,pair.FIXED)[0],generate(q,c,"transition"),
                  pair.rollout(pred,q,pair.FIXED)[0]]
        for k,v in zip(keys,chosen,strict=True):
            out[k] = tc.reduce_rows((out[k],hits(y,v)))
    ceiling = [empirical((k(r),r.target) for r in test)
               for k in (lambda r:r.cues,lambda r:r.words&vocab,lambda r:ask(r.target))]
    for k in keys[:5]:
        check(out[k][1]<=out[k][2]<=len(test)-missing)
    check(out["cue"][1]<=ceiling[0] and out["nearest"][1]<=ceiling[1])
    check(out["given_pair"][1]<=ceiling[2])
    step = [empirical(((r.target[:i],r.previous[i]),y) for r in test for i,y in enumerate(r.target)),
            sum(len(r.target) for r in test)]
    return dict(scores=out,ceiling=ceiling,prefix=step,unseen=missing,pre=pre,
                empty=[sum(r.cues==0 for r in test),sum(not r.words&vocab for r in test)],vocab=len(vocab))


def aggregate(rows):
    results = {}
    for label in ("airline","retail",*tc.td.TOPICS,"combined"):
        take = [r for key,r in rows.items() if label=="combined" or key.split("/")[0]==label]
        basic = {k:tc.reduce_rows(r[k] for r in take) for k in ("ceiling","prefix","pre","empty")}
        basic["scores"] = {k:tc.reduce_rows(r["scores"][k] for r in take) for k in take[0]["scores"]}
        basic["unseen"] = sum(r["unseen"] for r in take)
        results[label] = basic
    return results


def report(archive,tele):
    out = {}
    frozen = json.loads((HERE/"order_pair.json").read_bytes())["folds"]
    for domain,rows,splits in recordset(archive,tele):
        train,test = set(splits[0]),set(splits[2])
        check(train.isdisjoint(test))
        for h,tag in enumerate(NAMES):
            name = domain+"/"+tag
            v = one([r for r in rows if r.owner!=h and r.group in train],
                    [r for r in rows if r.owner==h and r.group in test])
            for ref,model in (("4/0","given_transition"),("0/2","given_pair")):
                r = v["scores"][model]
                check([r[i] for i in (0,1,3,4,5)]==frozen[name]["results"][ref][:5])
            out[name] = v
    return dict(folds=out,summary=aggregate(out),live=False)


if __name__=="__main__":
    print(tc.wire(report(*map(Path,sys.argv[1:]))),end="")
