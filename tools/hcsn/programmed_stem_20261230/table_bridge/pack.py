"""Translate a frozen table_reason proposal to a strictly integer-only HTRBR001 frame."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
from base64 import b64encode
import sys,tempfile,json
from wire import (MODEL,NO_FILTER,NONE,Session,build,parse,require,solve,validate)

HERE=Path(__file__).resolve().parent
REASON=HERE.parent/'table_reason'
require(sha256((REASON/'FROZEN.json').read_bytes()).digest()==MODEL)
sys.path.insert(0,str(REASON))
from core import Engine,Grid,Request,compute,RANK,terms
tempfile.tempdir=str(HERE)

OPS=('max','min','first','last','next','previous','difference')
ARMS=('clock','direct','static','no_theta','inverted')
SCHEMA=['Name','Team','Score','Year']


def vocab(spec):
    names=dict(enumerate(spec['names'],101))
    teams=dict(enumerate(spec['teams'],11))
    require(len(names)==8 and len(teams)==3)
    labels={terms(v):k for k,v in (names|teams).items()}
    require(len(labels)==11 and all(len(t)==1 for t in labels))
    rows=[[names[a],teams[b],str(c),str(d)] for a,b,c,d in spec['facts']]
    return labels,rows


def atom(x,labels):
    k=terms(str(x))
    if k in labels:return labels[k]
    i=int(x)
    require(str(i)==str(x))
    return i


def project(task,record,arm,labels,guard):
    (role,at),_,reason=record
    if role not in OPS or reason not in (None,'edge','rank','empty_filter','missing_anchor'):
        return NONE,reason or 'unsupported'
    where=task.filter_terms(role,arm)
    if len(where)>1 or (where and where[0][0]==0):return NONE,'unsupported_filter'
    filt=NO_FILTER
    if where:
        c,d,v=where[0]
        filt=c,d,atom(v,labels)
    # A named group cannot silently disappear from the proposed predicate.
    if guard:
        named={labels[(u,)] for u in task.q if (u,) in labels and labels[(u,)]<100}
        if named and (len(named)!=1 or filt!=(1,0,next(iter(named)))):
            return NONE,'unbound_group'
    op=OPS.index(role)
    direct=arm=='direct'
    out=task.projection(role,at,direct)
    key=task.sortkey(role,at,out,direct) if op in (0,1,6) else -1
    if op==6:out=-1
    rank=next((RANK[t] for t in task.q if t in RANK),1) if op<=3 else 1
    a=b=0
    if op>=4:
        names=[labels.get(t,0) for _,_,t in task.anchors]
        if len(names)!=(2 if op==6 else 1) or any(x<101 for x in names):
            return NONE,'missing_name'
        a=names[0]
        if op==6:b=names[1]
    p=(op,out,key,*filt,rank,a,b)
    validate(p)
    return p,reason or 'compiled'


def candidates(engine,q,grid,labels):
    proposals,events=engine.predict(q,grid)
    previous=compute(engine.joint,q,grid.h,grid.types,grid.index)[0]['edit']
    request=Request(q,grid,previous)
    arms={}
    for arm in ARMS:
        arms[arm]=project(request,events[arm],arm,labels,True)
    unguarded=project(request,events['clock'],'clock',labels,False)
    return arms,unguarded,proposals,events


def prepare(spec):
    labels,text=vocab(spec)
    g=Grid(SCHEMA,text)
    engine=Engine()
    rows=spec['facts']
    tasks=[]
    traces=[]
    for qid,q in spec['queries']:
        arms,unguarded,proposals,events=candidates(engine,q,g,labels)
        p=arms['clock'][0]
        d=arms['direct'][0]
        tasks.append((qid,p,d))
        for k,(prog,reason) in arms.items():
            if prog==NONE:continue
            status,value=solve(rows,prog,prog)
            if status==0:
                require(events[k][-1] is None and len(proposals[k])==1)
                require(atom(proposals[k][0],labels)==value)
            elif status==4:
                require(len(proposals[k])>1)
            else:require(status==3 and events[k][-1] is not None)
        traces.append((arms,unguarded))
    return tasks,traces,engine.identity()


def compile_frame():
    spec=json.loads((HERE/'FIXTURE.json').read_bytes())
    tasks,trace,identity=prepare(spec)
    raw=build(spec['facts'],tasks)
    return raw,trace,identity


if __name__=='__main__':
    packet,_,_=compile_frame()
    print(b64encode(packet).decode('ascii'))
