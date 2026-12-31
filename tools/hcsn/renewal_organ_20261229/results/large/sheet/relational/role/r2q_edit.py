"""Disable rows of author-written weights. Only development examples are admitted."""
from collections import Counter
import json,numpy as np
from rq_frame import frame,parse
from rq_slots import columns,prepared,compile_query
from rq_policy import guards
from rq_clock import ClockHead,Bank,reopen
from rq_control import restore
from rq_judge import exact
from sheet_split import sha,check,write,canonical
import r2q_rank as rr
import r2q_vote as rv
def table(base,old):
    t,q,fr,m=frame(base,'dev')
    _,_,ref=parse(base,'dev',True)
    rec=json.loads((old/'rq_child.json').read_bytes())
    bank=Bank(reopen(rec['clock']));ctrl=ClockHead(restore(rec['packets']),bank)
    tab={};bits=[];fold=[];out=[];safety=[];baseline=[]
    for (k,text),a,(cluster,clean)in zip(q,ref,fr,strict=True):
        if not clean:continue
        if k not in tab:tab[k]=columns(t[k])
        schema=tab[k];data=prepared(schema,text)
        prev,reason=compile_query(data,'main','clock',ctrl)
        safe=guards(data,prev,reason,schema[0])['text_tight']
        now=rr.locate_slots(rr.parse(schema,text),bank,'clock')
        agg,op=ctrl.run(now[2],'clock')
        attrs=rv.attributes(now,schema,agg)
        check(len(set(attrs))==len(attrs),'repeated attribute')
        goal=exact([a['sel'],a['agg'],a['conds']])
        problem=[]
        for j in range(6):
            candidate=compile_query(now,'main','clock',rv.Proxy(j,op))[0]
            problem.append(int(exact(prev if safe else candidate)==goal))
        out.append(problem)
        baseline.append(int(exact(prev)==goal))
        safety.append(int(safe))
        bits.append([int(name in attrs)for name in rv.CLASSES])
        fold.append(int(sha(cluster.encode()),16)%3)
    arrays=tuple(np.array(x,dtype='i4')for x in [out,bits,fold,baseline,safety])
    return arrays,m
def train(base,old):
    (out,x,f,before,protected),meta=table(base,old)
    off=[];schedule=[];w=rv.field();raw=w.tobytes()
    def evaluate(w):
        z=x@w.astype('i4')
        return out[np.arange(len(out)),z.argmax(axis=1)]
    initial=evaluate(w);live=initial.copy()
    def changes(a,b):
        delta=b-a
        check(not np.any(delta*protected),'preserve')
        return dict(win=int((delta>0).sum()),loss=int((delta<0).sum()),
                    margin=[int(delta[f==i].sum())for i in range(3)])
    for ix,name in enumerate(rv.CLASSES[6:],6):
        row=w[ix].copy();old_bytes=w.tobytes()
        w[ix]=0
        trial=evaluate(w)
        info=changes(live,trial)
        accept=min(info['margin'])>=0 and sum(info['margin'])>=3 and info['win']>=4*info['loss']
        if accept:
            off.append(name);live=trial
        else:
            w[ix]=row
            check(w.tobytes()==old_bytes,'decline')
        schedule.append(dict(row=name,accept=bool(accept),after=sha(w.tobytes()),**info))
    child=rv.serialize(off)
    check(w.tobytes()==rv.matrix(off).tobytes()and sha(w.tobytes())==child['digest'],'reapply')
    for name in reversed(off):
        i=rv.CLASSES.index(name)
        w[i]=rv.field()[i]
    check(w.tobytes()==raw and np.array_equal(initial,evaluate(w)),'rollback')
    detail=dict(frame=meta,initial=int(initial.sum()),final=int(live.sum()),parent=int(before.sum()),
       protected=int(protected.sum()),init_delta=changes(before,initial),net_delta=changes(before,live),
       correction=changes(initial,live),rows=off,old=sha(raw),new=child['digest'],
       stages=schedule,rollback=sha(w.tobytes()))
    return child,detail
