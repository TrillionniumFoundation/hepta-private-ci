"""A matched one-step hard-selection comparison, including conversion and replays."""
from hashlib import sha256
import os
import numpy as np
from ..gradient.run import ORDERS,total,warm,read,require,f,parse,save,timed,HERE,inputs,incremental,apply,models


def support(m,r,c,full):
    # Threshold eta = -r[j]. The hinge vanishes at j, so inclusive sums are valid.
    prefix = m.cumsum(dim=1)
    moment = (m*r).cumsum(dim=1)
    base = moment[:,-1]-c/100
    if full:
        return base[:,None]+.25*r-5*(r*prefix-moment)
    j = (prefix>=.05).to(dtype=prefix.dtype).argmax(dim=1,keepdim=True)
    q = r[j[:,0]]
    return (base+.25*q-5*(q*prefix.gather(1,j)[:,0]-moment.gather(1,j)[:,0]))[:,None]


def choice(t,scores,bp):
    flat = scores.reshape(-1)
    if bp:
        z = t.zeros_like(flat,requires_grad=True)
        (t.softmax(z,dim=0)@flat).backward()
        with t.no_grad():
            z.add_(z.grad,alpha=z.numel())
        chosen = int(z.argmax())
    else:
        chosen = int(flat.argmax())
    return divmod(chosen,scores.shape[1])


def startup():
    t = warm()
    sample = (t.eye(4,dtype=t.float64),t.arange(4,dtype=t.float64),t.ones(4,dtype=t.float64))
    for full in (False,True):
        for bp in (False,True):
            choice(t,support(*sample,full),bp)
    return t


def run(a,t,assets,reverse):
    batches,common = timed(lambda:inputs(a,assets))
    keys = list(batches)
    old = read(HERE,"training.json")
    reference = old["controls"]["free"]
    oracle,verify = timed(lambda:incremental(batches,assets[7].w.summary)[0])
    truth = np.array([float(box["J"][0]) for box in oracle.values()])
    need = {k:old["archive"][str(reference)][k] for k in ("archive","trace")}
    records,blocks = {},[]
    orders = [s[::-1] for s in reversed(ORDERS)] if reverse else ORDERS
    for order in orders:
        clocks = {}
        for m in order:
            full,bp = m in "AB",m in "BD"
            data,prep = timed(lambda:f.tensor(f.dense(batches)))
            planes,scoring = timed(lambda:support(*data,full))
            (i,j),selection = timed(lambda:choice(t,planes,bp))
            model,write = timed(lambda:apply(a,assets,{"x":keys[i]})["x"])
            err = float(np.max(np.abs(planes.numpy().max(axis=1)-truth)))
            record = dict(word=keys[i],row=i,col=j,model=model,matched=model==need and keys[i]==reference,
                          entries=planes.numel(),full=full,bp=bp,maximum_error=err,
                          planes=sha256(planes.numpy().astype("<f8").tobytes()).hexdigest())
            require(err<1e-11 and records.setdefault(m,record)==record,"oracle and repeat")
            clocks[m] = dict(convert=prep,score=scoring,select=selection,save=write,
                             compute=total(prep,scoring,selection),total=total(common,prep,scoring,selection,write))
            print(order,m,record["matched"],i,j,clocks[m]["total"],flush=True)
        blocks.append(dict(order=order,clocks=clocks))
    return dict(records=records,threads=t.get_num_threads(),torch=str(t.__version__),
                worlds=len(batches[0]),unseen=0),dict(inputs=common,verification=verify,blocks=blocks,reverse=reverse)


if __name__=="__main__":
    a = parse()
    t,setup = timed(startup)
    with models(a) as (assets,_):
        r,c = run(a,t,assets,os.environ["ORDER"]=="reverse")
        save(a.out,"results.json",r)
        save(a.out,"times.json",dict(c,warm=setup))
