"""Single policy process. Only lagged public values enter state. No gold or catalogue file path."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

import numpy as np
from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin
from stack_live import Stack
from year_clock import read_past
from year_data import History,LOCK,STACK,TOTAL,price
from year_fit import MODELS,records
from year_validate import Model,NAMES,TRAIN,layer

OUTPUTS = NAMES+("misbound","parent","issued")


class Annual:
    def __init__(self,api,kernel,train,validation,owned):
        check(api.lock==STACK,"stack")
        check(digest(HERE/"year_data.json")==TRAIN,"train")
        spec = json.loads((HERE/"year_data.json").read_bytes())
        check(digest(train/"past")==spec["files"]["past"],"archives")
        self.fn = mapped(kernel,LOCK,"year",owned)["year_credit"]
        self.source = list(read_past(train/"past"))
        self.basis = validation
        self.models = {k:Model(api,train/"fit",k) for k in MODELS}
        check(all(m.ticket==validation["report"][k]["ticket"] for k,m in self.models.items()),"frozen")
        self.tails = []
        self.history = []
        self.where = 0
        self.calls = Counter()
        last = records(train/"B",spec)[3::4]
        for (i,x,s),info in zip(self.source,last,strict=True):
            n = len(x)
            check(info[0]==i and info[1]==n-2 and info[3]==n,"checkpoint")
            h = History(s,api.f["temporal_q24"])
            h.credit = info[19:23].tolist()
            h.state = info[23:31].tolist()
            h.visible = n-7
            # The gap decision and the first C decision consume only public, settled observations.
            for j in (n-3,n-2):
                h.update(price(*x[j-1:j+2],s,self.fn),j)
            self.tails.append(list(x))
            self.history.append(h)

    def act(self,prior):
        k = self.where
        check(k<5 and len(prior)==(0 if not k else TOTAL),"causal channel")
        data = np.zeros((TOTAL,31),dtype=np.int16)
        for j,((i,x,s),values,h) in enumerate(zip(self.source,self.tails,self.history,strict=True)):
            if k:
                v = int(prior[j])
                check(abs(v)<=1<<50,"observation")
                values.append(v)
                h.update(price(*values[-3:],s,self.fn),len(values)-2)
            check(len(values)==len(x)+k,"visible prefix")
            data[j] = (i,len(values),0,len(x),*h.snapshot(values))
        decisions = {"skip":np.zeros(TOTAL,dtype=np.uint8),"all":np.ones(TOTAL,dtype=np.uint8)}
        for name,model in self.models.items():
            decisions[name] = model.run(data)
        permuted = data.copy()
        permuted[:,23:] = np.roll(data[:,23:],-1,axis=0)
        decisions["misbound"] = self.models["dual"].run(permuted)
        strata = layer(data)
        for name,field in (("parent","parent"),("issued","selected")):
            v = np.full(TOTAL,255,dtype=np.uint8)
            for g,choice in enumerate(self.basis["decisions"]):
                active = strata==g
                v[active] = decisions[choice[field]][active]
            decisions[name] = v
        matrix = np.column_stack([decisions[name] for name in OUTPUTS])
        check(np.max(matrix)<=1,"action")
        self.where+=1
        self.calls["prices"]+=TOTAL*(2 if not k else 1)
        self.calls["updates"]+=8*TOTAL*(2 if not k else 1)
        return matrix.tobytes(),pin(data.astype("<i2").tobytes())


def online(stack,kernel,train,ticket):
    file = HERE/"year_validate.json"
    check(digest(file)==ticket,"B receipt")
    validation = json.loads(file.read_bytes())
    check(validation["code"]==digest(HERE/"year_validate.py") and validation["data"]==TRAIN,"B code")
    api = Stack(stack)
    owned = []
    try:
        process = Annual(api,kernel,train,validation,owned)
        frames = []
        for i in range(5):
            raw = sys.stdin.buffer.read(8*TOTAL if i else 0)
            payload,trace = process.act(np.frombuffer(raw,dtype="<i8"))
            frames.append(dict(t=i,visible=pin(raw),actions=pin(payload),state=trace))
            sys.stdout.buffer.write(payload)
            sys.stdout.buffer.flush()
        check(not sys.stdin.buffer.read(1),"extra input")
        note = dict(code=digest(Path(__file__)),ticket=ticket,order=OUTPUTS,frames=frames,counts=dict(process.calls),
                    heads={k:m.report() for k,m in process.models.items()})
        sys.stdout.buffer.write(dump(note))
    finally:
        api.close()
        for fd in owned:
            os.close(fd)


if __name__=="__main__":
    online(*map(Path,sys.argv[1:4]),sys.argv[4])
