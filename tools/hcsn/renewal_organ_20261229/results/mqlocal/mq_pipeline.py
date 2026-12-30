"""One fresh English process per mode. Uniform parent and child acceptance checks.
All timings inside this program cover preparation through final rollback.
"""
from pathlib import Path
import sys,os,time,json,tempfile
from collections import Counter
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from mq_flat import base,check,reader,number,direct,payload,commit,flatten,flat_repair,cold_rebuild,MAIN,RECEIPT
MODES=('full','local','rebuild','closed')

def run(mode,scripts,source,folder,elf):
    t0=time.perf_counter_ns();cpu=time.process_time_ns()
    check(base.file(ROOT/'mq_local.py')==MAIN and mode in MODES,'identity')
    raw=(ROOT/'mq_local_receipt.json').read_bytes()
    check(base.sha(raw)==RECEIPT,'receipt')
    old=json.loads(raw)
    seal,graph,names,cases=base.prepare(scripts,source,folder,elf)
    mem=base.mem
    engine=base.hia.CarryNative(elf)
    parent=mem.Parent(graph,engine)
    check(engine.backend=='hia-direct-native-linux-x86_64' and parent.start==seal['parent'],'parent')
    prior={}
    for (s,p),ys in graph.items():
        y=parent.get((s,p))
        check(y==mem.single(ys) and y is not None,'prior')
        prior[p,number(s)]=number(y)
    slots=0
    for (p,b),page in parent.pages.items():
        for j in range(10):
            if (p,b*10+j) not in prior:
                check(page[2*j:2*j+2]==(0,0),'unclaimed')
                slots+=1
    check(mem.ZERO==(0,)*20 and slots==33526 and engine.calls==len(graph),'sparse')
    prep=time.perf_counter_ns()-t0
    summary=Counter()
    dig=sha256();evidence=sha256()
    rp=reader(parent)
    def lookup(p,x):return prior.get((p,x))
    for en,ctrl,edits,literals,finger,labels in cases:
        q={i:t for i,t in en.items() if t is not None}
        c=mem.Cell(parent);sib=mem.Cell(parent)
        for k,v in edits.items():c.assign(k,v)
        delta={(p,number(s)):number(y) for (s,p),y in edits.items()}
        check(all(prior.get(k)!=v for k,v in delta.items()),'no-op')
        before=engine.calls
        neighbors=c.verify()
        check(engine.calls-before==len(delta) and c.fingerprint()==finger,'write lock')
        base.runner.verify_order(parent,edits,c)
        start=engine.calls
        rc=reader(c)
        if mode=='full':
            tr=direct(q,rp)
            parent_index=flatten(q,tr,{(p,x):y for t in tr.values() for p,x,y in t})
        elif mode=='closed':
            parent_index=base.Paths.capture(q,lookup)
        else:
            parent_index=base.Paths.capture(q,rp)
        midpoint=engine.calls
        if mode=='full':
            tr=direct(q,rc)
            d=dict(parent_index.known);d.update(delta)
            d.update({(p,x):y for t in tr.values() for p,x,y in t})
            child_index=flatten(q,tr,d)
        elif mode=='local':
            child_index=flat_repair(parent_index,delta,rc)
        else:
            child_index=cold_rebuild(parent_index,delta,lookup if mode=='closed' else rc)
        end=engine.calls
        for i,task in en.items():
            if task is None:
                commit(dig,None)
                check(labels[0][i][0]==labels[0][i][2]==[None,None,'parse'],'skip')
                continue
            old_t=parent_index.trace(i);new_t=child_index.trace(i)
            check(base.render(task,old_t,0,names,literals)==labels[0][i][0] and
                  base.render(task,new_t,2,names,literals)==labels[0][i][2],'frozen output')
            commit(dig,payload(task,new_t,c))
            commit(evidence,payload(task,old_t,parent))
        for obj in (parent_index,child_index):
            # A single irreversible aggregate per whole population, no record files.
            for k,d in sorted(obj.watch.items()):commit(evidence,(k,sorted(d.items())))
            commit(evidence,sorted(obj.known.items()))
            commit(evidence,None)
        check(all(sib.get(k)==mem.single(graph.get(k,())) for k in edits),'isolation')
        c.close();sib.close()
        for retired in (c,sib):
            try:retired.get(next(iter(edits)))
            except ValueError:pass
            else:raise ValueError('revocation')
        check(all(parent.get(k)==mem.single(graph.get(k,())) for k in edits),'restore')
        check(engine.calls-end==2*len(edits),'readback')
        summary.update(worlds=1,parent_path=midpoint-start,child_path=end-midpoint,writes=len(edits),
                      neighbors=neighbors,sibling=len(edits),restore=len(edits),revoked=2)
    check(parent.fingerprint()==parent.start and dig.hexdigest()==old['evidence']['english'][0],'final')
    check(engine.calls==len(graph)+sum(summary[k] for k in ('parent_path','child_path','writes','sibling','restore')),'calls')
    return dict(mode=mode,main_receipt=RECEIPT,engine_calls=engine.calls,base=len(graph),empty=slots,
                counts=dict(summary),ordered_sha256=dig.hexdigest(),indices_sha256=evidence.hexdigest(),
                wall_ns=time.perf_counter_ns()-t0,cpu_ns=time.process_time_ns()-cpu,preflight_ns=prep)

if __name__=='__main__':
    os.environ['TMPDIR']=str(ROOT);tempfile.tempdir=str(ROOT)
    try:
        with redirect_stdout(StringIO()):result=run(sys.argv[1],*map(Path,sys.argv[2:]))
    except Exception as exc:
        trace=exc.__traceback__;lines=[]
        while trace:
            lines.append((Path(trace.tb_frame.f_code.co_filename).name,trace.tb_lineno))
            trace=trace.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=lines)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(result,sort_keys=True,indent=1))
