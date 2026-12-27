"""Factor teacher support, representation, available outcomes and solver."""
from pathlib import Path
from hashlib import sha1
import json
import os
import sys
import numpy as np
import menu as m

SOURCES = ("m","s","ms","q","mq","sq","msq")


def inputs(base,supplement):
    data = m.documents(base)
    table = json.loads((m.HOME/"menu_extra.json").read_bytes())
    for name,h in table["files"]:
        m.check(Path(name).name==name and name[:-5] not in data)
        raw = (supplement/name).read_bytes()
        m.check(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==h)
        data[name[:-5]] = json.loads(raw)
    m.check(len(data)==50)
    return data


def fit(x,y,cat,first,second,method):
    fit_fn = m.nonlinear if method=="adam" else lambda a,b,c,k:a@m.coefficients(a,b,c,k)
    action = fit_fn(x,y,60,second)
    outcomes = {"flat":m.top(action)}
    for name,selection in [("whole",second),("step",first)]:
        route = fit_fn(x,cat[y],18,selection)
        outcomes[name] = m.compose(route,action,cat)
    return {k:v[m.DEV:] for k,v in outcomes.items()}


def train(data):
    doc = data["massive_panel"]
    ids,langs,y = m.layout(doc)
    cat = np.array(doc["owners"])
    options = [np.flatnonzero(cat==j) for j in range(18)]
    full = {}
    part = {}
    for k in "msq":
        x,model = m.teacher(data,k,options)
        if k=="m":
            primary = x
        full[k] = model[1][:m.N]==y[:m.N]
        part[k] = cat[model[1][:m.N]]==cat[y[:m.N]]
    m.check(data["massive_m"]["panel"]==data["massive_e"]["panel"])
    e = m.unpack(data,"e","features")
    m.check(abs(e.astype(int)).max()<=124)
    alt = np.column_stack((e.astype(float)/31,np.ones(m.SIZE)))
    support = {}
    result = {}
    for name in (*SOURCES,"labels","labels_ms","labels_msq"):
        sources = name.split("_")[-1] if name!="labels" else ""
        a = np.zeros(m.DEV,dtype=bool)
        b = np.zeros_like(a)
        for k in sources:
            a[:m.N] |= part[k]
            b[:m.N] |= full[k]
        if name.startswith("labels"):
            a[m.N:] = True
            b[m.N:] = True
        i,j = np.flatnonzero(a),np.flatnonzero(b)
        support[name] = [len(i),len(j),len(set(cat[y[i]])),len(set(y[j]))]
        result[name] = {enc:{method:fit(x,y[:m.DEV],cat,i,j,method) for method in ["direct","adam"]}
                          for enc,x in (("m",primary),("e",alt))}
    return support,result,y[m.DEV:],langs[m.DEV:]


def report(base,supplement,seal=None):
    support,raw,y,lang = train(inputs(base,supplement))
    actions = {"/".join([name,f,kind,form]):v.tolist() for name,r in raw.items() for f,solvers in r.items()
                         for kind,routes in solvers.items() for form,v in routes.items()}
    digest = m.digest(actions)
    if seal:
        with seal.open("xb") as out:
            out.write(m.encode(actions))
            out.flush()
            os.fsync(out.fileno())
    results = {}
    new = lang>=4
    for name,r in raw.items():
        results[name] = {}
        for enc,solvers in r.items():
            scores = {}
            for kind,routes in solvers.items():
                for form,actions in routes.items():
                    ok = actions==y
                    scores[kind+"_"+form] = [int(ok[lang==j].sum()) for j in range(10)]
            pairs = {}
            for form in ("flat","whole","step"):
                a = solvers["direct"][form][new]==y[new]
                b = solvers["adam"][form][new]==y[new]
                pairs[form] = [int((a&~b).sum()),int((b&~a).sum()),int((a&b).sum())]
            d = np.asarray(scores["direct_step"][4:])-scores["direct_whole"][4:]
            results[name][enc] = dict(scores=scores,paired=pairs,improvement=d.tolist(),
                                      stable=bool(min(d)>=0 and sum(d)>0))
    return dict(support=support,results=results,digest=digest,production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
