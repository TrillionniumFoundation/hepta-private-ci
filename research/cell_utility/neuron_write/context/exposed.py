"""Exploratory, labels used only for stratification after computing the same lexical route."""
from collections import Counter
from ..compact.train import HERE,OLD,FIRST,args,fresh_third,read
from ..replay import save
from ..scope.evaluate import held,examples
from ..solve import need
from ..source import load
from .boundary import Clause


def report(folder,model,repo):
    _,tok,*_ = load(model,repo)
    latest = read(HERE/"sealed.json")
    blocks,history,patterns,table,info = fresh_third(folder,tok,latest["seed"])
    need(info==latest["pool"])
    ext,sig = held(folder)
    need(sig==read(HERE/"results.json")["examples"])
    out = []
    for group,seed in [*history,(blocks,latest["seed"])]:
        totals = {}
        for b in group:
            gate = Clause(b,table)
            for kind,rows in examples(b,ext,patterns,table,seed).items():
                q = totals.setdefault(kind,Counter())
                for text,t in rows:
                    j,v = gate.classify(text)
                    q[v] += 1
                    if j>=0 and kind in ("registered","rewrite"):
                        q["correct" if t==j else "wrong"] += 1
        out.append(totals)
    return out


if __name__=="__main__":
    f,m,r,o = args()
    out = report(f,m,r)
    save(o/"exposed.json",out)
    for item in out:
        print(item["rewrite"],item["near"])
