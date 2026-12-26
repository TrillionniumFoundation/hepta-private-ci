"""Resolve reference sets only for the held component slice and audit all predicted function masks."""
from collections import Counter,defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys
from context_cases import LIVE,MODEL,assign,encode,mask,old,records,reference,tasks
from context_fit import BASE,Context,read
from context_predict import METHODS,load,predict
from sense_prepare import HERE,check,digest,dump,pin

RECORD = "edac4f00d3eaf17c66f3ccdba6599b6560c378926ebbeaa89655180eeecf7fc9"


def goals(root,selected,raw,names):
    out = {}
    for tag in LIVE:
        refs = records(root,tag,True) if tag!="irrelevance" else None
        keys = {k for k in names if names[k]==tag}
        check(refs is None or keys==refs.keys(),"all paired by id")
        for k in keys&set(selected):
            target = set()
            if refs is not None:
                labels = refs[k]["ground_truth"]
                check(labels and all(isinstance(z,dict) and len(z)==1 for z in labels),"target structure")
                target = {t for item in labels for t in item}
            out[k] = mask(raw[k][1],target)
    check(set(out)==set(selected),"missing target")
    return out


def recover(root,packet,actions):
    note = json.loads((HERE/"context_inputs.json").read_bytes())
    result = json.loads((HERE/"context_predict.json").read_bytes())
    check(result["model"]==note["model"]==MODEL and result["receipt"]==digest(HERE/"context_inputs.json"),
          "provenance")
    check(digest(HERE/"context_cases.py")==note["code"] and
          digest(HERE/"context_predict.py")==result["code"],"predictor")
    check(digest(actions)==result["output"]==RECORD and digest(packet)==note["packet"],"sealed predictions")
    raw,names = tasks(root)
    before,ids,source = old(root)
    refs = reference(root,before,ids,source)
    groups,parts = assign(before,raw)
    check(pin(dump(parts))==note["split"] and pin(dump(groups))==note["components"],"split")
    keys = parts["X"]
    inputs = json.loads(packet.read_bytes())
    check(inputs==[encode(raw[k],refs) for k in keys],"identity")
    gold = goals(root,keys,raw,names)
    saved = json.loads(actions.read_bytes())
    check(len(saved)==len(keys) and all(pin(dump([x[m] for x in saved]))==result["methods"][m]
          for m in METHODS),"action order")
    return keys,groups,inputs,[gold[k] for k in keys],saved


def check_output(m,controls,row,observed):
    v,near = row
    width = sum(x!=-1 for x in v)
    if width==0:
        check(all(not any(seq) for seq in observed.values()),"empty tools")
        return
    bucket = min(width,4)
    def decide(rule):
        return sum(2**i for i in range(width) if v[i]>=rule[i])
    def route(admit):
        return [decide(m["heads"][bucket if admit else 0])]
    expected = dict(local=route(m["local"][bucket-1]["accept"]),shared=route(False),
        pooled=route(m["pooled"]["accept"]),full=route(True),gepa=list(map(decide,controls)),
        initial=[decide(BASE)],nearest=[near],empty=[0],top=[1],count=[int(width>1)])
    check(observed==expected,"independent action replay")


def grade(z,y):
    distance = (z^y).bit_count()
    n = z.bit_count()+y.bit_count()
    points = 10000 if n==0 else 10000*(n-distance)//n
    check((points==10000)==(z==y),"normalization")
    return (points,int(z==y),(z&~y).bit_count(),(y&~z).bit_count())


def report(which,group,goal,actions):
    by = defaultdict(list)
    for i in which:
        by[group[i]].append(i)
    check(by,"empty stratum")
    methods = {}
    vectors = {}
    for name in METHODS:
        rows = {}
        for i in which:
            seq = actions[i][name]
            trial = [grade(x,goal[i]) for x in seq]
            rows[i] = [sum(c)*(16//len(seq)) for c in zip(*trial,strict=True)]
        def macro(j):
            amount = sum(Fraction(sum(rows[i][j] for i in v),len(v)) for v in by.values())
            return str(amount/(len(by)*16*(10000 if j==0 else 1)))
        vectors[name] = rows
        sums = [sum(c) for c in zip(*rows.values(),strict=True)]
        methods[name] = dict(f1_16=sums[0],hits_16=sums[1],extra_16=sums[2],miss_16=sums[3],
                mean=round(sums[0]/(16*len(which)*10000),9),group_mean=macro(0),group_hit=macro(1))
    pairs = {}
    for name,rows in vectors.items():
        if name=="local":
            continue
        delta = {i:vectors["local"][i][0]-rows[i][0] for i in which}
        agreed = sum(sum(delta[i] for i in v)>0 for v in by.values())
        behind = sum(sum(delta[i] for i in v)<0 for v in by.values())
        total = sum(delta.values())
        hits = methods["local"]["hits_16"]-methods[name]["hits_16"]
        win,lose = sum(x>0 for x in delta.values()),sum(x<0 for x in delta.values())
        pairs[name] = dict(total_16=total,hits_16=hits,win=win,lose=lose,gwin=agreed,glose=behind,
                  pass_all=total>len(which)*1600 and hits>=0 and win>lose)
    return dict(n=len(which),components=len(by),largest=max(map(len,by.values())),scores=methods,pairs=pairs)


def full(keys,groups,inputs,goal,saved):
    unit = [groups[k] for k in keys]
    m,controls = load()
    tags = defaultdict(list)
    for i,((v,near),y,entry) in enumerate(zip(inputs,goal,saved,strict=True)):
        check_output(m,controls,[v,near],entry)
        size = sum(x>=0 for x in v)
        tag = "one" if size==1 else "many" if size>1 else "none"
        tags[tag+("_target" if y else "_empty")].append(i)
    total = report(list(range(len(keys))),unit,goal,saved)
    strata = {k:report(which,unit,goal,saved) for k,which in tags.items()}
    ok = all(total["pairs"][k]["pass_all"] for k in ("shared","pooled","gepa"))
    required = ["one_empty","one_target","many_empty","many_target"]
    supported = all(k in strata and strata[k]["pairs"]["shared"]["total_16"]>=0 and
                    strata[k]["pairs"]["shared"]["hits_16"]>=0 for k in required)
    return dict(all=total,groups=strata,passed=ok and supported,covered=supported,
        unavailable=sum(y>>12!=0 for y in goal),distribution=Counter(y.bit_count() for y in goal),
        reference=pin(dump(goal)),aligned=pin(dump(saved)))


def evaluate(root,packet,actions,base,image):
    live = full(*recover(root,packet,actions))
    raw,train,names = old(root)
    from repair_cases import group_ids,partition
    groups = group_ids(raw)
    old_ids = partition(groups)[0]["C"]
    old_rows = read(base,"C")
    data = [[v,q] for v,y,q in old_rows]
    old_goals = [y for v,y,q in old_rows]
    api = Context(image)
    try:
        params = load()
        prior = [predict(api,params,row) for row in data]
        previous = report(list(range(len(data))),[groups[k] for k in old_ids],old_goals,prior)
        reference = json.loads((HERE/"repair_C.json").read_bytes())["groups"]["bfcl"]["full"]["totals"]
        for k,target in (("gepa","current_best"),("initial","initial"),("shared","preserve")):
            check(previous["scores"][k]["f1_16"]==reference[target]["sum"] and
                  previous["scores"][k]["hits_16"]==reference[target]["exact"],"old paired comparison")
    finally:
        api.close()
    return dict(code={k:digest(HERE/k) for k in ("context_score.py","context_inputs.json",
              "context_predict.json","context_fit.json","repair_C.json")},transfer=live,prior=previous)


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
