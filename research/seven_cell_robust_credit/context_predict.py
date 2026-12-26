"""Cold prediction process. X contains no labels, domain, tools, prompt, IDs, or group IDs."""
import json
from pathlib import Path
import sys
from context_fit import BASE,Context,PLAN,foundation
from context_cases import MODEL
from gepa_search import call
from sense_prepare import HERE,check,digest,dump,pin,put

METHODS = ("local","shared","pooled","full","gepa","initial","nearest","empty","top","count")


def load():
    record = json.loads((HERE/"context_fit.json").read_bytes())
    check(digest(HERE/"context_fit.json")==MODEL and record["code"]==foundation() and
          record["plan"]==PLAN,"frozen model")
    gate = record["decisions"]
    check(gate["mask"]==sum(1<<i for i,r in enumerate(gate["local"]) if r["accept"]),"mask")
    rule = record["training"]["shared"]["rule"] if gate["parent"]["accept"] else BASE
    check(gate["heads"]==[rule]+[x["rule"] for x in record["training"]["local"]],"install")
    rows = json.loads((HERE/"repair_B.json").read_bytes())["groups"]["bfcl"]["methods"]["current_best"]
    controls = [bytes.fromhex(t["installed"]) for t in rows]
    check(len(controls)==16,"GEPA")
    return gate,controls


def predict(api,params,pair):
    votes,near = pair
    n = sum(v>=0 for v in votes)
    check(0<=near<1<<n,"nearest ranks")
    if not n:
        return {k:[0]*(16 if k=="gepa" else 1) for k in METHODS}
    gate,controls = params
    heads = gate["heads"]
    masks = dict(local=gate["mask"],shared=0,pooled=15*int(gate["pooled"]["accept"]),full=15)
    results = {k:[api.predict(heads,b,votes)] for k,b in masks.items()}
    results.update(gepa=[call(votes,z) for z in controls],initial=[call(votes,BASE)],
                   nearest=[near],empty=[0],top=[1],count=[int(n>=2)])
    check(tuple(results)==METHODS and all(0<=v<1<<n for r in results.values() for v in r),"actions")
    return results


def run(image,packet,output):
    note = json.loads((HERE/"context_inputs.json").read_bytes())
    check(digest(packet)==note["packet"] and note["model"]==MODEL,"numeric data")
    data = json.loads(packet.read_bytes())
    check(len(data)==note["lengths"]["X"],"expected population")
    api = Context(image)
    try:
        params = load()
        actions = [predict(api,params,p) for p in data]
        raw = dump(actions)
        put(output,raw)
        return dict(code=digest(HERE/"context_predict.py"),model=MODEL,receipt=digest(HERE/"context_inputs.json"),
            n=len(actions),calls=api.work,output=pin(raw),methods={k:pin(dump([line[k] for line in actions]))
            for k in METHODS})
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
