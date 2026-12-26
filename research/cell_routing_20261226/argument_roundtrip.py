"""Independent JSON request replay. No request body or value leaves the process."""
import json
from pathlib import Path
import sys

import numpy as np

from argument_eval import read as read_test
from argument_fit import recover
from argument_lex import parse
from argument_model import decode
from argument_stage import raw_catalog,emit
from dialogue_data import jobs,read
from method_data import NONE
from method_stage import sources
from prefix import require,HERE

EVAL = ("argument_eval1.json","argument_eval2.json")


def canonical(service,method,parameters):
    obj = dict(service=service,method=method,parameters=parameters)
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=False).encode()


def pack(pair,rows,indices):
    params = {}
    valid = True
    for (f,values,*_),i in zip(rows,indices,strict=True):
        require(0<=i<len(values),"read beyond candidate")
        if i:
            params[f.name] = values[i]
        elif not f.optional:
            valid = False
    raw = canonical(*pair,params)
    require(json.loads(raw)==dict(service=pair[0],method=pair[1],parameters=params),"JSON round trip")
    return raw,valid,len(params)==0


def run(root,path,work):
    d,pred,r = read_test(path,work)
    models = recover(work/"argument_fit1.json")
    indices = {k:decode(d,p)[0]-d.bound[:-1] for k,p in models.items()}
    names,templates = raw_catalog(root,"test")
    reports = [json.loads((HERE/k).read_text()) for k in EVAL]
    for x in reports:
        x.pop("ns")
    require(reports[0]==reports[1],"reported repeat")
    stats = {k:dict(issued=0,exact=0,nonempty=0,perfect=0,invalid=0,empty=0,valid_wrong=0,
                    unnecessary=0,incorrect_tool=0,incorrect_fields=0,missing=0) for k in models}
    i,g = 0,0
    for spec in jobs("test"):
        if spec[0].endswith("/schema.json"):
            continue
        for dialog in read(root,spec):
            ok = dict.fromkeys(models,True)
            history = []
            for row in dialog["turns"]:
                if row["speaker"]=="SYSTEM":
                    y = [canonical(f["service"],**f["service_call"]) for f in row["frames"] if f.get("service_call")]
                    require(len(y)<=1 and d.group[i]==g,"turn")
                    a = pred[i]
                    if a==NONE:
                        if y:
                            for k,s in stats.items():
                                ok[k] = False
                                s["missing"] += 1
                    else:
                        rows = emit(history,templates[a])
                        lo,hi = np.searchsorted(d.call,[i,i+1])
                        j, = [j for j in range(lo,hi) if d.chosen[j]==a]
                        for k,s in stats.items():
                            raw,valid,empty = pack(names[a],rows,indices[k][d.field_end[j]:d.field_end[j+1]])
                            s["issued"] += 1
                            s["invalid"] += int(not valid)
                            s["empty"] += int(empty)
                            if [raw]==y:
                                s["exact"] += 1
                                s["nonempty"] += int(not empty)
                            else:
                                s["valid_wrong"] += int(valid)
                                ok[k] = False
                                if not y:
                                    s["unnecessary"] += 1
                                elif (json.loads(y[0])["service"],json.loads(y[0])["method"])!=names[a]:
                                    s["incorrect_tool"] += 1
                                else:
                                    s["incorrect_fields"] += 1
                    i += 1
                history.append(parse(row["utterance"]))
            for k,s in stats.items():
                s["perfect"] += int(ok[k])
            g += 1
    require(i==len(pred) and g==4201,"end")
    for k,s in stats.items():
        u = reports[0]["models"][k]
        require(all(s[j]==u["emissions"][j] for j in ("empty","invalid","issued")) and
                all(s[j]==u["scores"]["routed"][j] for j in ("exact","perfect")) and
                s["nonempty"]==u["requests"]["routed"]["exact_nonempty"] and
                s["unnecessary"]+s["incorrect_tool"]==u["emissions"]["wrong_method_or_extra"] and
                s["missing"]+s["incorrect_tool"]+s["incorrect_fields"]+s["exact"]==13239,"reconciliation")
    return dict(stats=stats,code=sources((*EVAL,"argument_roundtrip.py","argument_eval.py")),responses=i,groups=g)


if __name__=="__main__":
    print(json.dumps(run(*(Path(p) for p in sys.argv[1:])),indent=2,sort_keys=True))
