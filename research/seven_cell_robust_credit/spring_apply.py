"""Compute C outputs with frozen choices before consulting each scored label."""
from itertools import chain
from pathlib import Path
import sys

from spring_choose import CONFIG, NAMES, S, SITES, START, check, fingerprint, fit
from spring_choose import period, predict, read, visible, wire


def blend(p,q,u):
    return [(16-u)*x+u*y for x,y in zip(p,q,strict=True)]


def plan(record):
    choices={n:(n,n,0) for n in NAMES}
    for start in START:
        r=record["starts"][start]
        e=r["H"]["E"]
        choices["E_"+start]=(e,e,0)
        choices["R_"+start]=(r["H"]["R"],r["H"]["R"],0)
        choices["H_"+start]=(e,*r["H"]["pair"])
        choices["J_"+start]=(e,*r["J"])
    return choices


def use(prior,visible_c,layout):
    cache={}
    def get(n):
        if n not in cache:
            cache[n]=list(chain.from_iterable(predict(prior,visible_c,CONFIG[NAMES.index(n)])))
        return cache[n]
    return {method:blend(get(left),get(right),weight) for method,(left,right,weight) in layout.items()}


def setup(training,pre,test):
    lock=read("spring_lock.json")
    check(fingerprint(lock)=="14f463444094fbe84033e4debb257f54bfc5a3bf961cd3719eb1f1472ed01627")
    for site in SITES:
        saved=lock["sites"][site]
        a,ma=period(site,"train",training)
        b,mb=period(site,"pre",pre)
        c,mc=period(site,"test",test)
        check(ma==saved["a"] and mb==saved["b"])
        if not saved["eligible"] or not mc["complete"]:
            yield site,mc,None
            continue
        table=fit(a+b)
        check(fingerprint([fit(a),table])==saved["fit"])
        yield site,mc,(table,visible(c),plan(saved),c)


def score(training,pre,test):
    rows={}
    for site,meta,material in setup(training,pre,test):
        item=rows[site]=dict(c=meta,eligible=material is not None)
        if material is None:
            continue
        table,xs,layout,raw=material
        predicted=use(table,xs,layout)
        y=[int(abs(x-y)>20)*16*S for _,pairs,ys in raw for (_,_,x),y in zip(pairs,ys,strict=True)]
        check(len(y)==meta["pairs"])
        item["scores"]={method:dict(loss=sum((q-z)**2 for q,z in zip(p,y,strict=True)),
                                    hash=fingerprint(p)) for method,p in predicted.items()}
    return dict(sites=rows,unit=(16*S)**2,lock=fingerprint(read("spring_lock.json")),
                input=fingerprint(read("spring_test.json")))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(score(*map(Path,sys.argv[1:]))))
