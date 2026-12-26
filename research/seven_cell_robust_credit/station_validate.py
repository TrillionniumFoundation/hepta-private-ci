"""Station specialists, frozen B parent election and full first-station action verification."""
import json
from pathlib import Path
import sys
import numpy as np
from dialogue_credit import apply_tree
from sense_prepare import HERE,check,digest,pin,put
from stack_live import Stack
from trace_state import Tree
from station_data import PLAN,STACK
from station_fit import ARMS,TRAIN,MODELS,features,records

NAMES = ARMS+("wide",)


class Model:
    def __init__(self,api,path,name):
        ticket = HERE/("station_fit_"+name+".json")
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


def run(stack,folder):
    check(digest(HERE/"station_data.json")==TRAIN and digest(HERE/"STATION_PLAN.md")==PLAN,"plan")
    terms = json.loads((HERE/"station_data.json").read_bytes())
    data = records(folder/"B",terms)
    api = Stack(stack)
    try:
        check(api.lock==STACK,"HIA")
        actions = {"skip":np.zeros(len(data),dtype=np.uint8),"all":np.ones(len(data),dtype=np.uint8)}
        reference = {}
        for name in MODELS:
            model = Model(api,folder/"fit",name)
            actions[name] = model.run(data)
            reference[name] = model.report()
            check(model.disagreements==0,"B conversion")
        combined = np.column_stack([actions[k] for k in NAMES])
        selected = []
        for j in range(7):
            gain = data[j::7,2].astype(np.int64)
            scores = {k:int(actions[k][j::7]@gain) for k in NAMES}
            expected = max(ARMS,key=scores.__getitem__)
            choice = ARMS[0]
            for k in ARMS[1:]:
                a,b = [len(gain)*1024-scores[v] for v in (choice,k)]
                pick = api.f["lineage_pick"](a,0,b,0,0)
                check(pick==int(scores[k]>scores[choice]),"comparison")
                if pick:
                    choice = k
            check(expected==choice,"selection")
            selected.append(dict(index=j,parent=choice,n=len(gain),scores=scores))
        put(folder/"orders",combined.tobytes())
        return dict(code=digest(Path(__file__)),stack=STACK,plan=PLAN,data=TRAIN,order=NAMES,
                    actions=digest(folder/"orders"),decisions=selected,report=reference)
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
