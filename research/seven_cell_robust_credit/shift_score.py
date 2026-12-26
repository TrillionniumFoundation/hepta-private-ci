"""Independent accounting and reconstruction of state, switch decisions and protected outputs."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import sys

from sense_prepare import HERE, check, digest
from shift_gate import NAMES
from trace_source import rows

SPEC = "75b442211d2c224dbee798bbd1a1e338a2ab9e66a4f7bbe7691ca9f73ea9ca09"
CASES = {"ATIS":"ffffba6b21da89bb3bbe9b67758f2d7076170cef7f276c4315a992bf5b675e17",
         "SNIPS":"0e1b82e71f6a34df4c771636de3dd9ba59a22b0ea99316ed5e45da5b89b5b498"}
FIXED = ("base","pair","exact","top")
ALL = FIXED+("one",)+NAMES


def outcomes(records):
    complete = {"n":len(records)}
    for k in ALL:
        total = Counter(dict(hits=0,extra_booking=0,gained=0,lost=0,different=0,many_hits=0))
        for a,y in records:
            hit = a[k]==y
            total["hits"] += hit
            total["extra_booking"] += "BookRestaurant" in a[k]-y
            total["gained"] += hit and a["pair"]!=y
            total["lost"] += not hit and a["pair"]==y
            total["different"] += a[k]!=a["pair"]
            total["many_hits"] += hit and len(y)>1
        complete[k] = dict(total)
    for k in ALL:
        z = complete[k]
        check(z["hits"]-complete["pair"]["hits"]==z["gained"]-z["lost"],"correction balance")
    return complete


def panel(folder,key,definition,edge,tables,names):
    path = folder/key
    check(digest(path)==definition["file"],"E submission")
    block = definition["block"]
    if block:
        width = min(len(tables[name]) for name in names)
        check(block==min(128,width),"block length")
        order = names if key=="single_first" else names[::-1]
        wanted = [(name,r) for p in range(width//block) for name in order for r in range(p*block,(p+1)*block)]
    else:
        name = names[int(key=="mixed")]
        wanted = [(name,i) for i in range(len(tables[name]))]
    marks = []
    history = []
    data = []
    seen = set()
    turns = {k:dict(switches=0,top_rows=0,delays=[],never=0) for k in NAMES}
    for record,identity in zip(rows(path),wanted,strict=True):
        j,name,i,reply,chosen = record
        check((name,i)==identity and identity not in seen,"order")
        seen.add(identity)
        a = {k:frozenset(v) for k,v in reply.items()}
        check(set(a)==set(ALL) and all(len(a[k])==len(reply[k]) for k in a),"actions")
        original = a["base"]
        for k in (*FIXED,*NAMES):
            check(len(original)<=1 or a[k]==original,"protected set")
            check("BookRestaurant" not in a[k]-original,"booking")
        valid = len(original)<2 and "BookRestaurant" not in a["one"]-original
        check(len(a["one"])==1 and a["top"]==(a["one"] if valid else original),"top")
        window = history[-64:]
        n = len(window)
        rates = (Fraction(*edge)-Fraction(1,8),Fraction(*edge),Fraction(1,2))
        for pos,k in enumerate(NAMES):
            use = n>=16 and Fraction(sum(window),n)<rates[pos]
            check(chosen[pos]==use and a[k]==(a["top"] if use else a["pair"]),"causality")
            turns[k]["top_rows"] += use
            turns[k]["switches"] += bool(marks and marks[-1][pos]!=use)
        history.append(int(len(original)>1))
        marks.append(chosen)
        y,group = tables[name][i]
        data.append((a,y,group))
    check(len(data)==definition["count"],"length")
    if block:
        # Delay to first decision matching the side-specific stationary choice. Initial block excluded.
        for start in range(block,len(data),block):
            target = int(wanted[start][0]==names[0])
            for pos,k in enumerate(NAMES):
                delay = next((t for t,m in enumerate(marks[start:start+block]) if m[pos]==target),None)
                turns[k]["delays"].append(delay)
                turns[k]["never"] += delay is None
    metrics = {k:outcomes([(a,y) for a,y,g in data if g>=t]) for t,k in enumerate(("all","unseen","strict"))}
    main = metrics["all"]
    win = all(main["shift"]["hits"]>main[k]["hits"] for k in FIXED)
    control = all(main["shift"]["hits"]>=main[k]["hits"] for k in ("plain","half"))
    return dict(metrics=metrics,decisions=turns,win=win,controls=control,many=sum(history),block=block)


def score(folder):
    check(digest(HERE/"shift_source.json")==SPEC,"E data")
    inputs = json.loads((HERE/"shift_source.json").read_bytes())["domains"]
    tables = {}
    for name,ref in inputs.items():
        files = [folder/name/k/"items" for k in ("judge","group")]
        check([digest(f) for f in files]==[ref[k] for k in ("judge","group")],"E annotations")
        tables[name] = [(frozenset(y),g) for (_,y),(_,g) in zip(*map(rows,files),strict=True)]
        check(len(tables[name])==ref["n"],"group")
    result = {}
    for label,expected in CASES.items():
        file = HERE/("shift_"+label+"_orders.json")
        check(digest(file)==expected,"E prediction")
        spec = json.loads(file.read_bytes())
        check(spec["source"]==SPEC and spec["domain"]=="Mix"+label,"E linkage")
        dest = folder/("orders_"+label)
        names = [label,"Mix"+label]
        result[label] = {k:panel(dest,k,v,spec["edge"],tables,names) for k,v in spec["streams"].items()}
        check(set(result[label])=={"single","mixed","mixed_first","single_first"},"streams")
    passed = all(r["win"] and r["controls"] for q in result.values() for r in q.values() if r["block"])
    return dict(code=digest(Path(__file__)),inputs=SPEC,orders=CASES,passed=passed,violations=0,domains=result)


if __name__=="__main__":
    print(json.dumps(score(Path(sys.argv[1])),sort_keys=True,indent=2))
