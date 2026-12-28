"""Per-key finite readouts. Do not persist a dictionary, individual feature or argument."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from scipy.sparse import csr_matrix


from ...recursive.fit import quant,require
from ..context.inputs import normalized,keys,signed
from .copying import HERE,events,learn,norm,walk

DIM = 449


def vector(context,service,method):
    text = context.visible
    require(text and text[-1][0]=="USER","missing message")
    latest = next((i for i in range(len(text)-2,-1,-1) if text[i][0]=="SYSTEM"),None)
    x = np.zeros(DIM)
    def write(message,base,factor):
        for j,v in normalized(keys(norm(message)[:64]),128,base):
            x[j] += v*factor
    write(text[-1][1],0,1.)
    if latest is not None:
        write(text[latest][1],128,1.)
    rest = [v for i,(_,v) in enumerate(text[:-1]) if i!=latest]
    for age,v in enumerate(rest[::-1][:4]):
        write(v,256,.7**age)
    for j,v in normalized({"service "+service,"method "+method},64,384):
        x[j] = v
    x[-1] = 1.
    return x


def train(repo):
    known,mapping,prior = learn(repo)
    expected = json.loads((HERE/"results.json").read_bytes())["training"]
    require(prior==expected and set(mapping)==known,"map changed")
    names = {k:sorted(v) for k,v in mapping.items()}
    index = {k:{v:i for i,v in enumerate(vs)} for k,vs in names.items()}
    h = {k:np.zeros((DIM,DIM)) for k in known}
    b = {k:np.zeros((DIM,len(vs)+1)) for k,vs in names.items()}
    files = {}
    n = other = 0
    for filename,sha,items in events.data(repo,"train"):
        rows = []
        labels = defaultdict(list)
        for item in items:
            for context,(service,method,fields) in walk(item,Counter()):
                j = len(rows)
                rows.append(vector(context,service,method))
                for key,value in fields:
                    code = index[key].get(norm(value),len(names[key]))
                    labels[key].append((j,code))
                    n += 1
                    other += int(code==len(names[key]))
        files[filename] = sha
        x = csr_matrix(np.stack(rows))
        for k,obs in labels.items():
            pos,y = zip(*obs)
            z = x[list(pos)]
            h[k] += (z.T@z).toarray()
            rhs = csr_matrix((np.ones(len(y)),(np.arange(len(y)),y)),
                             shape=(len(y),b[k].shape[1]))
            b[k] += (z.T@rhs).toarray()
    signed.cache_clear()
    lock = json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    require(n==prior["fields"] and files==lock["files"],"training inputs")
    matrices = {}
    worst,largest,weights = 0.,0,0
    for key in sorted(known):
        a = h.pop(key)
        r = b.pop(key)
        require(a[-1,-1]==r[-1].sum(),"intercept invariant")
        a.flat[::DIM+1] += 4.
        w = np.linalg.solve(a,r)
        worst = max(worst,float(np.linalg.norm(a@w-r)))
        matrices[key] = quant(w)
        largest = max(largest,int(np.abs(matrices[key]).max()))
        weights += w.size
    require(worst<1e-7,"residual")
    return (mapping,names,matrices),dict(prior=prior,other=other,parameters=weights,
        worst_residual=worst,largest_weight_ticks=largest,width=DIM-1)


def literal(text,choices):
    for row in text:
        # Exact contiguous token membership. Scan only spans up to the longest retained value.
        for n in range(min(len(row),max(map(len,choices),default=0)),0,-1):
            matches = {row[j:j+n] for j in range(len(row)-n+1) if row[j:j+n] in choices}
            if matches:
                return min(matches)
    return None


def predict(context,service,method,field_names,model):
    mapping,names,matrices = model
    previous = {}
    for old,_,fields in context.prior:
        if old==service:
            for k,v in fields:
                previous[k] = norm(v)
    now = [norm(v) for _,v in reversed(context.visible)]
    x = vector(context,service,method)
    result = {}
    for key in field_names:
        carry = previous.get(key) or None
        choices = mapping.get(key,{})
        mode = min(choices,key=lambda v:(-choices[v],v)) if choices else None
        rank = None
        if key in matrices:
            scores = x@matrices[key]
            j = int(scores.argmax())
            if j<len(names[key]) and (scores==scores[j]).sum()==1:
                rank = names[key][j]
        first = literal(now[:1],choices)
        earlier = literal(now[1:],choices)
        result[key] = dict(backoff=carry or mode,ridge=rank,
            literal=first or earlier or carry or mode,carry_ridge=carry or rank,
            primary=first or carry or rank or earlier)
    return result


if __name__=="__main__":
    print(json.dumps(train(Path(sys.argv[1]))[1],indent=2,sort_keys=True,allow_nan=False))
