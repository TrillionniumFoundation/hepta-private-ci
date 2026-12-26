"""Run all B policies at frozen A and compare aggregate paired scores in HIA."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from dialogue_credit import apply_tree
from sense_prepare import HERE,check,digest,dump,pin,put
from stack_live import Stack
from trace_state import Tree
from year_data import PLAN,STACK
from year_fit import MODELS,PARENTS,features,records

TRAIN = "32401516315cfd913bbe05a468728de6764d7060fa06cc591d95cbafd0114e40"
NAMES = ("skip","all")+MODELS


class Model:
    def __init__(self,api,path,name):
        ticket = HERE/("year_fit_"+name+".json")
        self.ticket = digest(ticket)
        report = json.loads(ticket.read_bytes())
        check(report["model"]==name and report["basis"]==TRAIN,"training")
        check(all(digest(HERE/f)==v for f,v in report["code"].items()),"training implementation")
        check(digest(path/name)==report["checkpoint"],"A checkpoint")
        obj = json.loads((path/name).read_bytes())
        self.raw = obj["raw"]
        self.k = name
        self.tree = None
        if name!="wide":
            self.tree = Tree(api,obj["packed"])
            self.factor = report["pack"]["factor"]
            check(pin(self.tree.data)==report["pack"]["code"],"HIA image")
        self.disagreements = 0
        self.error = 0.0
        self.calls = 0

    def run(self,points):
        x = features(points,self.k)
        raw = apply_tree(self.raw,x)
        self.calls+=len(raw)
        check(np.all(np.isfinite(raw)),"host prediction")
        if self.tree is None:
            return (raw>0).astype(np.uint8)
        outputs = np.zeros(len(x),dtype=np.uint8)
        for i,item in enumerate(x):
            q,bit = self.tree.evaluate(item.tolist())
            err = abs(q*self.factor/(1<<64)-float(raw[i]))
            self.error = max(self.error,err)
            self.disagreements += int(bit!=int(raw[i]>0))
            outputs[i] = bit
        check(self.error<1e-11,"tree precision")
        self.tree.verify()
        return outputs

    def report(self):
        return dict(n=self.calls,ticket=self.ticket,hia=self.tree is not None,
                    sign_errors=self.disagreements,max_abs=self.error)


def layer(data):
    return (data[:,3]>=20).astype(np.int8)+(data[:,3]>=40).astype(np.int8)


def decide(api,data,actions):
    parts = []
    for j in range(3):
        take = layer(data)==j
        n = int(np.count_nonzero(take))
        check(n and n%4==0,"B layer")
        gain = data[take,2].astype(np.int64)
        scores = {k:int(actions[k][take]@gain) for k in NAMES}
        buys = {k:int(actions[k][take].sum()) for k in NAMES}
        def better(old,new):
            x,y = (n*1024-scores[k] for k in (old,new))
            vote = api.f["lineage_pick"](x,0,y,0,0)
            check(vote==int(scores[new]>scores[old]),"adoption")
            return vote==1
        parent = PARENTS[0]
        for k in PARENTS[1:]:
            if better(parent,k):
                parent = k
        diff = int(np.count_nonzero(actions[parent][take]!=actions["dual"][take]))
        selected = "dual" if better(parent,"dual") and diff else parent
        parts.append(dict(n=n,group=j,buys=buys,scores=scores,parent=parent,changed=diff,
                          margin=scores["dual"]-scores[parent],selected=selected))
    return parts


def run(stack,table,out):
    check(digest(HERE/"year_data.json")==TRAIN and digest(HERE/"YEAR_PLAN.md")==PLAN,"protocol")
    check(json.loads((HERE/"year_clock.json").read_bytes())["data"]==TRAIN,"second clock")
    data = records(table/"B",json.loads((HERE/"year_data.json").read_bytes()))
    api = Stack(stack)
    try:
        check(api.lock==STACK,"HIA")
        predictions = {"skip":np.zeros(len(data),dtype=np.uint8),"all":np.ones(len(data),dtype=np.uint8)}
        fits = {}
        for k in MODELS:
            model = Model(api,table/"fit",k)
            predictions[k] = model.run(data)
            fits[k] = model.report()
        choices = decide(api,data,predictions)
        image = np.column_stack([predictions[k] for k in NAMES])
        put(out,image.tobytes())
        return dict(plan=PLAN,data=TRAIN,clock=digest(HERE/"year_clock.json"),code=digest(Path(__file__)),
                    decisions=choices,report=fits,order=NAMES,actions=digest(out),stack=api.lock)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
