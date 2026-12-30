"""Sealed, independent synthetic contrast. 30 English last-turn requests, no real users."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hashlib import sha256

PIN="5cc5a7c3e76108cc3efd5f71d4ad01f92e089a88692cf8e0ebfb49edbffd759e"


def check(ok,key):
    if not ok:
        raise ValueError(key)


def prepare(answer):
    raw=answer.read_bytes()
    check(len(raw)==8071 and sha256(raw).hexdigest()==PIN,"probe identity")
    rows=[json.loads(line) for line in raw.splitlines()]
    check(len(rows)==30,"probe count")
    return rows


def topics(rows):
    return [[r["history"],r["utterance"]] for r in rows]


def predict(items):
    import turn_policy as model
    check(len(items)==30 and all(len(t)==2 for t in items),"inputs")
    out={}
    for arm in ("theta","single","recent","current","last","never"):
        values=[]
        for old,text in items:
            hist=[] if arm=="current" else old[-1:] if arm=="last" else old
            mode=arm if arm in ("recent","single","never") else "theta"
            values.append(model.evaluate(hist,text,"alarm",mode))
        out[arm]=values
    return out


def report(rows,predictions):
    out={}
    for k,guesses in predictions.items():
        y=[q["expected"] for q in rows]
        check(len(y)==len(guesses)==30,"probe size")
        check(sum(x["commit"] for x in y)==10 and sum(x["correct"] for x in y)==6,"groups")
        out[k]=dict(exact=sum(x==q for x,q in zip(y,guesses)),
            fields={key:sum(x[key]==q[key] for x,q in zip(y,guesses)) for key in y[0]},
            commit_exact=sum(x["commit"] and x==q for x,q in zip(y,guesses)),
            miss=sum(x["commit"] and not q["commit"] for x,q in zip(y,guesses)),
            wrong_time=sum(x["commit"] and q["commit"] and x["time"]!=q["time"] for x,q in zip(y,guesses)),
            extra=sum(not x["commit"] and q["commit"] for x,q in zip(y,guesses)),
            corrected=sum(x["correct"] and x==q for x,q in zip(y,guesses)),
            failures=[i for i,(x,q) in enumerate(zip(y,guesses)) if x!=q])
    return out


if __name__=="__main__":
    action=sys.argv[1]
    if action=="predict":
        o=predict(json.loads(Path(sys.argv[2]).read_bytes()))
    elif action=="extract":
        o=topics(prepare(Path(sys.argv[2])))
    elif action=="score":
        pred=Path(sys.argv[3]).read_bytes()
        check(sha256(pred).hexdigest()==sys.argv[4],"prediction seal")
        o=report(prepare(Path(sys.argv[2])),json.loads(pred))
    else:
        raise ValueError("phase")
    print(json.dumps(o,sort_keys=True))
