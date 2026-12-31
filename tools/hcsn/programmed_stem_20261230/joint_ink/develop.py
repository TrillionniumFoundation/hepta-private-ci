"""Calculate the formal assignment on training only and record all development comparisons."""
import sys,json
from pathlib import Path
from matrix import matrix,fit,controls,read,moments,tables,write,change,PAGE
from source import HERE,collect,digest,need
from portable import pagefile
from summary import overview,trio,decisions
import numpy as np


def diagnostics(r,a,b,q,g,y):
    # Development only. q consists of the six reserved development groups in their original order.
    d=g<24
    x=tables(r)['sensor']
    p=tables(q)['sensor']
    full=moments(x[d],y[d],11)
    frag=np.vstack([tables(a)['sensor'][d],tables(b)['sensor'][d]])
    aug=moments(frag,np.full(len(frag),10),11)
    record=[]
    for c in (0,.0625,.125,.25,.5,1):
        w=write(*change(full,aug,c))
        counts=[trio(decisions('guard',read(z,w)),y[~d]) for z in (x[~d],p)]
        record.append(dict(weight=c,complete=counts[0],partial=counts[1]))
    return record


def training(page,archive):
    paths,g,y,info=collect(archive,'tra')
    r=matrix(page,paths)
    a=matrix(page,paths,1/2)
    b=matrix(page,paths,3/4)
    q=matrix(page,[v for v,d in zip(paths,g) if d>=24],2/3)
    return r,g,y,a,b,q,info


def run(page,archive):
    r,g,y,a,b,q,info=training(page,archive)
    wd,full,audit=fit(r,y,g,[a,b])
    html=pagefile(page,full['guard'])
    dev=g<24
    z=controls(r[~dev],wd,r[dev],y[dev])
    zp=controls(q,wd,r[dev],y[dev])
    report=dict(page=PAGE,source=info,html=digest(html.encode()),matrix=digest(r.tobytes()),
                weights=audit,partials=diagnostics(r,a,b,q,g,y),
                full=overview(z,y[~dev],g[~dev]),prefix=overview(zp,y[~dev],g[~dev]))
    return html,report


if __name__=='__main__':
    page,archive=map(Path,sys.argv[1:3])
    html,report=run(page,archive)
    print(json.dumps(report,indent=1,sort_keys=True))
    need((HERE/'ink.html').read_text()==html)
