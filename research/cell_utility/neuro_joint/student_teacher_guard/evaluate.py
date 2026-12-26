"""Verify the training snapshot and evaluate precommitted decisions without sampling the future."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json

from . import train as t,law

m,p,check,panel = t.m,t.p,t.check,t.panel


def validate(lock,seed,mode,k,lookup):
    specs = panel.cohort(seed,mode,k)
    check(p.n.root(specs)==lock["source"])
    first,tail,full = [],[],[]
    for slot in specs:
        # Independent evaluator uses the known synthetic world, never the probe's partial decoder.
        atoms = [lookup[w] for w in panel.sequence(seed,mode,k,slot)]
        check(len(atoms)==p.PREFIX+p.FIT)
        def shift(values):
            return tuple(v+10*len(values) for v in p.n.reference(values)[:p.n.ARMS])
        first.append(shift(atoms[:p.PREFIX]))
        tail.append(shift(atoms[p.PREFIX:]))
        full.append(p.n.reference([first[-1],tail[-1]]))
    check(lock["training"]==p.n.root([first,tail]) and lock["actions"]==p.fit(first,tail))
    hits,reads,bits,paid,reference = lock["bills"]
    check(paid==100*hits-2*reads-bits)
    check(reference==sum(row[0] for row in full)-10*p.SLOTS*(p.PREFIX+p.FIT))
    return specs,{key:(p.assign(first,key),p.assign(full,key)) for key in p.GROUPINGS}


def mean(values):
    return sum(values,F(0))/len(values)


def signed(values):
    return dict(average=str(mean(values)),worst=str(min(values)),best=str(max(values)),
                better=sum(x>0 for x in values),equal=sum(x==0 for x in values),worse=sum(x<0 for x in values))


class Score:
    def __init__(self):
        self.values,self.owners,self.groups = [],[],[]
        self.panels = []
        self.cases = defaultdict(list)
        self.bad_panels = self.switched = self.nonpositive = self.minority = 0

    def update(self,values,gaps,names,groups,actions):
        check(len(values)==len(gaps)==len(names))
        self.values.extend(values)
        self.owners.extend(gaps)
        self.panels.append(mean(gaps))
        bad = False
        for name,value in zip(names,gaps,strict=True):
            self.cases[name].append(value)
        for block in groups:
            action, = {actions[i] for i in block}
            differences = [gaps[i] for i in block]
            delta = mean(differences)
            self.groups.append(delta)
            self.switched += int(action!=0)
            self.minority += int(delta>0 and min(differences)<0)
            if action!=0 and delta<=0:
                self.nonpositive += 1
                bad = True
        self.bad_panels += int(bad)

    def report(self,initial):
        net,gain = mean(self.values),mean(self.owners)
        check(gain==mean(self.panels)==mean(self.groups))
        return dict(net=str(net),owners=signed(self.owners),groups=signed(self.groups),
                    panels=signed(self.panels),false_panels=self.bad_panels,
                    nonpositive_switches=self.nonpositive,switched=self.switched,mixed_harm=self.minority,
                    by_condition={k:str(mean(v)) for k,v in self.cases.items()},
                    vs_always_zero={str(n):str(initial+gain*n) for n in (2048,65536)})


def score(pop,rows,mode,shift):
    comparisons = defaultdict(list)
    stats = defaultdict(Score)
    labels = {spec:k for k,spec in panel.CASES.items()}
    bills = Counter()
    for lock,specs,blocks in rows:
        laws = [pop.table(rate,size,shift) for _,rate,size in specs]
        names = ["varied" if mode==panel.VARIED else labels[rate,size] for _,rate,size in specs]
        base = [v[p.BASE] for v in laws]
        comparisons["base"].extend(base)
        comparisons["fixed_28"].extend(v[p.ALT] for v in laws)
        comparisons["best_fixed"].extend(max(v[p.n.ARMS:]) for v in laws)
        comparisons["best_member"].extend(max(v[:p.n.ARMS]) for v in laws)
        bills.update(dict(zip(("correct","reads","bits","paid","base"),lock["bills"],strict=True)))
        for route,(front,full) in blocks.items():
            for name,hexdata in lock["actions"][route]["actions"].items():
                chosen = bytes.fromhex(hexdata)
                values = [table[a] for table,a in zip(laws,chosen,strict=True)]
                gains = [v-u for v,u in zip(values,base,strict=True)]
                groups = full if name=="all_erm" else front
                stats[f"{route}/{name}"].update(values,gains,names,groups,chosen)
    fees = F(bills["paid"]-bills["base"],100*len(rows)*p.SLOTS)
    methods = {k:v.report(fees) for k,v in stats.items()}
    fixed = {k:str(mean(v)) for k,v in comparisons.items()}
    for method in methods.values():
        check(F(method["net"])==F(fixed["base"])+F(method["owners"]["average"]))
    main = methods["sorted/guard"]
    criteria = dict(over_zero=F(main["net"])>F(fixed["base"]),
                    over_empirical=F(main["net"])>F(methods["sorted/family"]["net"]),
                    no_condition_loss=all(F(v)>=0 for v in main["by_condition"].values()))
    return dict(controls=fixed,methods=methods,conditions=criteria,initial=str(fees),bills=bills)


def run():
    raw = (t.HERE/"selection.json").read_bytes()
    frozen = json.loads(raw)
    check(frozen["files"]==t.identity())
    fresh = (t.HERE/"seed.txt").read_bytes()
    check(sha256(fresh).hexdigest()==frozen["seed"])
    seed = m.t.parse(fresh)
    old,_ = m.prior()
    pop = law.Population()
    verify = pop.verify(json.loads((m.t.HERE/"results.json").read_bytes()))
    result = {}
    for mode,count in panel.COUNTS.items():
        trials = frozen["choices"][mode]
        check(len(trials)==count)
        source = old if mode==panel.EXPOSED else seed
        rows = [(item,*validate(item,source,mode,k,pop.lookup)) for k,item in enumerate(trials)]
        result[mode] = {str(r):score(pop,rows,mode,r) for r in law.RATES}
    a,b = (result[key]["0"]["conditions"] for key in (panel.STANDARD,panel.VARIED))
    passed = a["over_zero"] and a["over_empirical"] and a["no_condition_loss"] and b["over_zero"] and b["over_empirical"]
    check(frozen["files"]==t.identity())
    return dict(training=sha256(raw).hexdigest(),passed=passed,results=result,verification=verify)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
