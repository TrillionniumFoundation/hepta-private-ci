"""Four update policies versus a separate, stateless truth computation."""
from pathlib import Path
from collections import Counter
import sys,json,hashlib
from online import Cell,Rejected,POLICIES
from oracle import active,table
from workload import finite,focus,random_stream,long_trace,stamp,timed

HERE=Path(__file__).resolve().parent


def check(ok):
    if not ok:raise AssertionError('qualification')


def verify():
    data=(HERE/'LOCK.json').read_bytes()
    for name,digest in json.loads(data)['hashes'].items():
        check(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==digest)
    return hashlib.sha256(data).hexdigest()


def run(n,events,mode):
    history=[]
    clock=0
    cells=[Cell(n,p) for p in POLICIES]
    stats=Counter()
    ops=Counter()
    samples=[]
    h=hashlib.sha256()
    observations=0
    for step,e in enumerate(events,1):
        ops[e[0]]+=1
        if e[0]=='tick':clock=e[1]
        elif e[0]=='undo':history.pop()
        else:history.append(e)
        truth=active(history,clock)
        counts=Counter(x[0] for x in truth.values())
        for c in cells:
            check(c.submit(step-1,e)==step)
            check(c.clock==clock and c.support==counts)
            check({k:v[:2] for k,v in c.active.items()}==truth)
        if mode=='long' and step<127 and step not in (1,2,4,8,16,32,64):
            continue
        observations+=1
        expect=table(n,truth)
        h.update(json.dumps(list(expect.values()),separators=(',',':')).encode())
        for pair,out in expect.items():
            stats[out[0]]+=1
            for c in cells:
                check(c.read(*pair)==out)
        if mode=='long':
            a=expect[0,127]
            samples.append([step,a[0],a[1],a[2]])
        if mode=='focus':
            samples.append([step,clock,*(expect[p][0] for p in ((0,3),(4,5),(6,7)))])
    return dict(n=n,events=len(events),operations=ops,input=stamp(events),states=observations,
        queries=sum(stats.values()),status=stats,digest=h.hexdigest(),samples=samples,
        metrics={c.policy:c.metrics for c in cells})


def invalid():
    cell=Cell(4,depth=2)
    def snapshot():
        return (cell.epoch,cell.clock,cell.active.copy(),list(cell.expirations),cell.support.copy(),
         [v.copy() for v in cell.adj],list(cell.owner),tuple(cell.stack),cell.metrics.copy(),
         [cell.read(i,j) for i in range(4) for j in range(4)])
    def reject(stamp,event):
        before=snapshot()
        try:cell.submit(stamp,event)
        except Rejected as e:
            stats[str(e)]+=1
            check(snapshot()==before)
            return
        raise AssertionError('accepted invalid event')
    stats=Counter()
    reject(0,('undo',))
    cell.submit(0,('put',1,0,1,1,6))
    cell.submit(1,('tick',3))
    for e in [('tick',3),('tick',2),('tick',True),('put',1,1,0,2,None),('drop',70),
        ('put',4,0,1,1,3),('fix',1,2,0,2,None),('fix',1,0,4,1,None),('fix',1,0,3,-1,None),
        ('put',True,0,1,2,None),('put',4,0,False,1,None),('other',),('undo',1),
        ('drop',),[],()]:
        reject(2,e)
    reject(1,('drop',1))
    reject(True,('drop',1))
    cell.submit(2,('fix',1,0,1,2,5))
    cell.submit(3,('put',2,2,1,3,None))
    cell.submit(4,('undo',))
    cell.submit(5,('undo',))
    reject(6,('undo',))
    reject(2,('drop',1))
    check(cell.active[1][:2]==((0,1,1),6))
    # Force lazy timer compaction and test source reuse across old deadlines.
    for i in range(200):cell.submit(cell.epoch,('fix',1,0,1,1,10+i))
    cell.submit(cell.epoch,('tick',208))
    check(1 in cell.active and cell.metrics['heap_rebuilds']>0)
    cell.submit(cell.epoch,('tick',209))
    check(not cell.active)
    return dict(refused=stats,compactions=cell.metrics['heap_rebuilds'])


def controls():
    c=Cell(6)
    def apply(e):
        c.submit(c.epoch,e)
        return c.read(0,3)
    for evt in [('put',0,0,1,1,None),('put',1,1,0,3,None),('put',2,3,3,2,None)]:
        apply(evt)
    old=c.read(0,3)
    rows=[old,apply(('put',3,0,0,2,None)),apply(('drop',0)),apply(('undo',)),apply(('undo',))]
    check([x[3] for x in rows]==['en',None,'ne',None,'en'])
    check(rows[0]==rows[-1] and len({x[1] for x in rows})==1)
    apply(('put',4,4,0,5,None))
    untouched=c.owner[4]
    check(apply(('put',5,0,0,1,7))[0]=='conflict')
    check(c.read(3,2)[0]=='conflict' and c.read(4,5)[0]=='unique')
    check(apply(('tick',7))==old and c.owner[4] is untouched)
    apply(('put',5,0,0,1,12))
    check(apply(('fix',5,0,1,1,15))==old)
    check(apply(('tick',14))==old)
    check(apply(('undo',))==old and 5 not in c.active)
    # Expiry of a replacement never reveals its previous value by itself.
    apply(('fix',0,0,1,1,20))
    check(apply(('tick',20))[0]=='disconnected' and 0 not in c.active)
    check(apply(('undo',))==old)
    return dict(square=rows,component_isolation=True,no_implicit_fallback=True)


def suite():
    result=dict(lock=verify(),failures=invalid(),controls=controls())
    for name,n,events in [('square',6,finite()),('focus',8,focus()),('random',12,random_stream()),
                            ('long',129,long_trace())]:
        result[name]=run(n,events,name)
        print(name,result[name]['queries'],result[name]['status'],flush=True)
    for name in ('rows','spine','duplicates'):
        setup,commands,reads=timed(name)
        cells=[Cell(64,p) for p in POLICIES]
        for step,e in enumerate(setup+commands):
            for c in cells:c.submit(step,e)
            if step>=len(setup):
                for i in range(64):
                    for j in range(64):
                        want=cells[0].read(i,j)
                        for c in cells[1:]:
                            check(c.read(i,j)==want)
        result[name]=dict(input=stamp([setup,commands,reads]),comparisons=64*64*len(commands))
    return result


if __name__=='__main__':
    record=suite()
    with Path(sys.argv[1]).open('x') as f:
        f.write(json.dumps(record,sort_keys=True,indent=1)+'\n')
