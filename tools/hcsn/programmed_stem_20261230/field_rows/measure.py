"""Fresh host control, accepted-row timing, frozen native output replay. No new text or answers."""
from pathlib import Path
from collections import Counter,defaultdict
import json,sys,gc,time,statistics
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from native_row import build_local
from rows import Matrix,Shelf,Session,PAGE
from check import load,knowledge,check_stream,PIN,WORLDS,pack
def stats(a):
    return dict(min=min(a),median=statistics.median(a),max=max(a),samples=a)
def run(deps,folder,stream):
    check_stream(stream)
    fn,native=build_local(deps)
    labels,graphs,meta,affected=knowledge(folder)
    ids={v:i for i,v in enumerate(labels) if i}
    def active(name):return {(ids[a],p,ids[b]) for a,p,b in load(folder,name)}
    initial=active('kb.txt')
    parent=graphs[0]
    compiled=parent.audit()
    def measured(name,op):
        a=time.perf_counter_ns()
        b=time.thread_time_ns()
        out=op()
        c=time.thread_time_ns()
        d=time.perf_counter_ns()
        elapsed[name].append(round((d-a)/1e6,5))
        cpu[name].append(round((c-b)/1e6,5))
        return out
    elapsed,cpu=defaultdict(list),defaultdict(list)
    shelf=measured('admit_root',lambda:Shelf(fn,parent))
    base=measured('bind_root',lambda:shelf.bind(shelf.current()))
    sessions=[base]
    info={'first':dict(cpu_ms=dict(cpu),wall_ms=dict(elapsed))}
    changed=[]
    for tag,reference in zip(WORLDS[1:],graphs[1:],strict=True):
        target=active('kb_'+tag+'.txt')
        gone=tuple(sorted(initial-target))
        new=tuple(sorted(target-initial))
        def warm():
            saved=shelf.current()
            plan=shelf.propose(saved,gone,new)
            edited,_=shelf.commit(saved,gone,new,plan)
            a=shelf.bind(edited)
            assert a.matrix.compact()==reference.compact()
            shelf.undo(edited)
        warm()
        expected=reference.audit()
        elapsed,cpu=defaultdict(list),defaultdict(list)
        for cycle in range(7):
            gc.collect()
            gc.disable()
            start=shelf.current()
            def original():
                result,actual=measured('old_patch',lambda:parent.patch(gone,new))
                assert actual==affected[tag]
                return measured('old_bind_all',lambda:Session(fn,result))
            if cycle%2==0:old=original()
            proposal=measured('construct',lambda:shelf.propose(start,gone,new))
            now,log=measured('verify_write',lambda:shelf.commit(start,gone,new,proposal))
            child=measured('bind',lambda:shelf.bind(now))
            restored=measured('undo',lambda:shelf.undo(now))
            if cycle%2:old=original()
            gc.enable()
            assert old.admission==expected
            assert log['changed_rows']==len(affected[tag])
            assert {(a,p) for a,p,body in proposal}==affected[tag]
            assert shelf.materialize(restored)==parent
            verify=child.matrix.audit()
            assert verify['coordinates']==expected['coordinates']
            assert verify['rows']==expected['rows'] and verify['arcs']==expected['arcs']
            assert child.matrix.compact()==reference.compact()
            before,after=shelf._get(start),shelf._get(now)
            untouched=sum(1 for a,b in zip(before.pages,after.pages) if a is b)
            assert untouched+log['directory_pages']==len(before.pages)
            assert before.edges.segments[0] is after.edges.segments[0] and before.rows.segments[0] is after.rows.segments[0]
        # Bind also after undo, preserving the older snapshot, with no access to live-state mutable pointers.
        sessions.append(shelf.bind(now))
        changed.append(child)
        total={}
        for name,m in (('cpu_ms',cpu),('wall_ms',elapsed)):
            def add(keys):
                return [round(sum(r),5) for r in zip(*(m[k] for k in keys))]
            m['old_end_to_end']=add(('old_patch','old_bind_all'))
            m['new_end_to_end']=add(('construct','verify_write','bind'))
            total[name]={k:stats(t) for k,t in m.items()}
        info[tag]=dict(**total,**log,pages=len(before.pages),page_nodes=PAGE,shared_pages=untouched,
            bytes_compiled=child.matrix.payload,added=len(new),deleted=len(gone),
            fraction_inspected=log['inspected_rows']/compiled['rows'],
            fraction_existing_arcs=log['old_arcs']/compiled['arcs'],
            speedup=round(statistics.median(cpu['old_end_to_end'])/statistics.median(cpu['new_end_to_end']),3),
            coordinates=verify['coordinates'])
    coverage=Counter()
    with stream.open('rb') as f:
        for line in f:
            row=json.loads(line)
            for j,(name,s) in enumerate(zip(WORLDS,sessions)):
                for r in row[j]:
                    a,_,plan,answer=r[:4]
                    val=s.lookup(a,plan)
                    assert [labels[i] for i in val]==answer
                    if j:
                        assert changed[j-1].lookup(a,plan)==val
                        coverage['sibling_rechecks']+=1
                    coverage['matched']+=1
                    coverage['members']+=len(val)
                    coverage['nonempty_plan']+=bool(plan)
    assert coverage['matched']==PIN['count']*8
    assert shelf.materialize(shelf.current())==parent
    return dict(reference=PIN['log'],native=native,counts=coverage,measurement=info,root=compiled)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(pack(run(*map(lambda v:Path(v).resolve(),sys.argv[1:]))).decode())
