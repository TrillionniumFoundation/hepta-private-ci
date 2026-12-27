"""Artificial random matrices and synthetic teacher histories. Test the whole execution path."""
from hashlib import sha256
import asyncio
import sys
import numpy as np

from last_device import Last
from last_trial import Trial,train,evaluate
from open_decoder import Shape,body,mock,require
from open_tasks import LETTERS,examples
from open_teacher import import_fixture,report


class Fixture:
    def __init__(self):
        rng = np.random.default_rng(662)
        self.key = "q"
        self.shape = Shape(67,4,2,16,129,2,True,1e-6,1000000)
        self.params = mock(self.shape,rng)
        self.output = rng.normal(0,.09,(256,self.shape.d)).astype(np.float32)
        self.letters = self.output[:5]

    def encode(self,s):
        # Random lookup keys are not intended to represent the semantics of these strings.
        return list(sha256(s.encode()).digest()[:9])

    def embeds(self,ids):
        return self.output[ids]

    def unpack(self,z):
        return z

    def __call__(self,k):
        return self.params[k]


def mock_traces(items):
    traces = {}
    for mode,period in (("free",3),("once",5)):
        d = {}
        for j,key in enumerate(("s","q")):
            rows = []
            for i,(split,_,goal) in enumerate(items):
                ok = (i+j)%period!=0
                history = (goal[::-1] if j else goal) if ok else ""
                steps = [[history[:k],[int(a==b) for b in LETTERS]]
                         for k,a in enumerate(history+"E")]
                rows.append([history,"finish",ok,steps])
            report({mode:rows})
            d[key] = rows
        traces[mode] = d
    return traces


def control(lib):
    f = import_fixture()
    items = list(examples())
    traces = mock_traces(items)
    bank = Fixture()
    with Last(lib,bank.shape,bank) as gpu:
        trial = Trial(bank,gpu,items)
        params,study = train(trial,traces)
        results,checks = asyncio.run(evaluate(trial,traces,f,params,lambda tag:None))
    outcomes = {}
    for k,v in results.items():
        require(v["verify"]["changes"]==0 and v["controls"]["changes"]==0,"numeric platform")
        outcomes[k] = [v["decisions"][0],*v["change"]]
    return dict(runs=78*len(outcomes),observed=checks[0],outcomes=outcomes,
                source={k:v["source"] for k,v in study["details"].items()},
                error=max(v["verify"]["logit"] for v in results.values()),
                anchor=max(v["vocabulary"]["anchor"]["peak"] for k,v in results.items()
                           if k.endswith("guarded")))


if __name__=="__main__":
    print(body(control(sys.argv[1])).decode())
