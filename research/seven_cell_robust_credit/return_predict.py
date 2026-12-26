"""Read the fixed training objects. Forecast all exposed cases without opening scores."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from division_fit import HALF
from division_wide import Choice,N
from gram_forecast import PHASES,infer
from return_fit import NAMES,PLAN,proposer,tables
from return_native import Return
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import inputs
from set_value_math import Q
from set_value_native import Native

FIT = "743e1f6f875136f5c36cbb83dfed48a7ee5909e62e86b21ceadf85636f7eb600"
ARMS = ("pool","GP","G4","D0","D","D1")


def read(file,identity):
    check(digest(file)==identity,"input object")
    return json.loads(file.read_bytes())


def credit_table(forest,targets):
    # Two independent descriptions of every signed leaf total.
    check(len(forest)==HALF and len(targets)==380,"credit head")
    compact = []
    for t,(_,law) in zip(forest,tables(forest,targets),strict=True):
        totals = {}
        for k,items in t["leaves"].items():
            unit,rest = divmod(Q,len(items))
            raw = unit*sum(targets[i] for i in items)+sum(targets[i] for i in items[:rest])
            check(raw==sum(gain*w for gain,w in law[int(k)].items()),"immediate return")
            totals[int(k)] = raw
        compact.append((t["steps"],totals))
    return compact


def credit(model,row,counts):
    leaf = []
    for steps,terms in model:
        i = 0
        for _ in range(10):
            f,cut,left,right = steps[i]
            if f==-2:
                leaf.append(terms[i])
                break
            i = left if row[f]<=cut else right
            counts["branches"] += 1
        else:
            raise ValueError("tree depth")
    counts["queries"] += len(leaf)
    return leaf


def evaluate(part):
    key,fit,packets,original,kernel,out = part
    fit_note = read(HERE/"return_fit.json",FIT)
    check(fit_note["source"]==digest(HERE/"return_fit.py") and
          fit_note["plan"]==PLAN==digest(HERE/"RETURN_PLAN.md"),"fit")
    model = read(fit/key,fit_note["fits"][key]["model"])
    prior = json.loads((HERE/"division_predict.json").read_bytes())
    check(prior["fit"]==digest(HERE/"division_fit.json") and prior["source"]==digest(HERE/"division_predict.py")
          and prior["choices"]==["pool","LM","GM","LP","GP"],"original")
    previous = read(original/"trace"/key,prior["results"][key]["output"])
    old_models = json.loads((HERE/"division_fit.json").read_bytes())
    gate = read(original/"fit"/(key+"_G"),old_models["fits"][key+"_G"]["model"])
    gate_model = tables(gate["forest"],gate["labels"])
    member = [tree for m in model["members"] for tree in tables(m["forest"],m["labels"])]
    heads = {"D0":credit_table(gate["forest"],model["D"]["labels"])}
    for label in ("D","D1"):
        heads[label] = credit_table(model[label]["forest"],model[label]["labels"])
    check(len(member)==len(gate_model)==HALF,"budget")
    api,wide,decision = Native(packets/"kernel"),Choice(original/"hia"),Return(kernel)
    counters = {k:Counter() for k in ["members","G4","D0","D","D1"]}
    runs = {}
    try:
        for stage in PHASES:
            packet,_ = inputs(packets/stage,stage)
            rows = []
            for (x,votes),old in zip(packet["inputs"],previous[stage],strict=True):
                width = sum(v>=0 for v in votes)
                z,v,den = proposer(member,x,width,api,counters["members"])
                law,work = infer(gate_model,x)
                counters["G4"].update(queries=HALF,branches=work)
                blank = law.get(0,0)
                check(blank==old[7] and sum(law.values())==N,"G reproduced")
                g4 = z if wide.choose(v,den,blank) else 0
                row = [old[0],old[4],g4]
                differences = []
                for label,head in heads.items():
                    chosen,difference = decision.use(credit(head,x,counters[label]),z,width)
                    check(chosen in (0,z),"same available proposal")
                    row.append(chosen)
                    differences.append(difference)
                check(all(0<=k<1<<width for k in row),"legal")
                rows.append([row,z,differences])
            runs[stage] = rows
        check(counters["G4"]==counters["D0"],"fixed partition")
        check(all(c["queries"]==HALF*sum(map(len,runs.values())) for c in counters.values()),"visits")
        payload = dump(runs)
        put(out/key,payload)
        return key,dict(output=pin(payload),visits=counters,calls=api.calls,wide=wide.total,
                        credit=decision.calls)
    finally:
        api.close()
        wide.close()
        decision.close()


def run(fit,packets,original,kernel,out):
    out.mkdir(mode=0o700)
    with ProcessPoolExecutor(max_workers=3) as executor:
        jobs = ((k,fit,packets,original,kernel,out) for k in NAMES)
        receipts = dict(executor.map(evaluate,jobs))
    work = {}
    for k in next(iter(receipts.values()))["visits"]:
        counter = Counter()
        for v in receipts.values():
            counter.update(v["visits"][k])
        work[k] = counter
    return dict(fit=FIT,arms=ARMS,source=digest(Path(__file__)),old=digest(HERE/"division_predict.json"),
                kernel=digest(HERE/"return_kernel.json"),helper=digest(HERE/"return_native.py"),
                credit=sum((v["credit"] for v in receipts.values()),Counter()),
                calls=sum((v["calls"] for v in receipts.values()),Counter()),
                wide=sum(v["wide"] for v in receipts.values()),work=work,outputs=receipts)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
