"""Reproduce the telecom ordering test with only declared assistant calls and vocabulary."""
from hashlib import sha1
import json
from pathlib import Path
import sys
from collections import Counter

import order_telecom as a
from order_public import classify
import order_backprop as bp
from order_repeat import NAMES,check,evaluate


def review(folder):
    records = json.loads(Path(__file__).with_name("tele_sources.json").read_bytes())["objects"]
    split,meta = a.groups(folder)
    vocab = set(a.td.ACTIONS[1:])
    seen = set(vocab)
    counts = {}
    for label,entry in zip(NAMES,records,strict=True):
        b = (folder/entry["name"]).read_bytes()
        check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==entry["git_blob"])
        unknown = Counter()
        for e in json.loads(b)["simulations"]:
            actions = [v["name"] for m in e["messages"] if m["role"]=="assistant"
                       for v in m.get("tool_calls") or []]
            seen.update(actions)
            extra = [x for x in actions if x not in vocab]
            if extra:
                unknown["calls"] += len(extra)
                unknown["episodes"] += 1
                if e["reward_info"]["reward"]==1:
                    unknown["successful"] += 1
                    if classify(e)[0] in ("repeated","eligible"):
                        unknown["panel"] += 1
        counts[label] = [unknown[k] for k in ("calls","episodes","successful","panel")]
    check(len(seen)==meta["alphabet"] and sum(u[0] for u in counts.values())==meta["outside_calls"])
    mapping = {i:sorted(vocab).index(s) for i,s in enumerate(sorted(seen)) if s in vocab}
    def keep(rows):
        return [tuple(mapping[q] for q in s) for s in rows if all(q in mapping for q in s)]
    folds = {}
    for key,(train,h,y) in split.items():
        test = keep(y)
        banks = [keep(v) for j,v in enumerate(train) if j!=h]
        m,_ = evaluate(banks,test)
        result = {k:v["all"] for k,v in m.items()}
        for seed in bp.SEEDS:
            rows,_ = bp.train([s for z in banks for s in z],test,len(vocab),seed)
            for epoch in ("8","32"):
                result[f"bp_{seed}_{epoch}"] = rows[epoch]["all"]
        folds[key] = result
    total = {k:a.reduce_rows(t[k] for t in folds.values()) for k in next(iter(folds.values()))}
    check(total["transition"][0]+sum(u[3] for u in counts.values())==sum(len(y) for _,_,y in split.values()))
    return dict(outside=counts,folds=folds,total=total)


if __name__=="__main__":
    print(a.wire(review(Path(sys.argv[1]))),end="")
