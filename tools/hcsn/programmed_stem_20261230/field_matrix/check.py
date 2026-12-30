"""Process the pinned, already published aggregate trial. Never write questions, graph or predictions."""
from pathlib import Path
import hashlib,sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from matrix import *
CINEMA=D.parent/'cinema'
sys.path.insert(0,str(CINEMA))
from scene import pack,load,NAMES,Graph,Vocab
from head import Head
sys.path.insert(0,str(CINEMA))
from replay import rotate,WORLDS
PIN=json.loads((CINEMA/'PREDICTIONS.json').read_bytes())
def check_stream(path):
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==PIN['log']
def knowledge(folder):
    names=['kb.txt']+['kb_'+w+'.txt' for w in WORLDS[1:]]
    labels={s for key in names for a,r,b in load(folder,key) for s in (a,b)}
    lex=['']+sorted(labels)
    ids={s:i for i,s in enumerate(lex) if i}
    assert sha(pack(lex))==PIN['vocab'] and len(ids)==PIN['entities']
    def coordinates(name):return [(ids[a],r,ids[b]) for a,r,b in load(folder,name)]
    parent=coordinates(names[0])
    matrix=Matrix.compile(len(ids),parent)
    assert matrix.fingerprint==Matrix.compile(len(ids),reversed(sorted(set(parent)))).fingerprint
    assert matrix.audit()['coordinates']==PIN['parent']
    versions=[matrix]
    report=dict(parent=dict(raw=len(parent),**matrix.audit()))
    affected={}
    store=Stack(matrix)
    before=set(parent)
    for name,tag in zip(names[1:],WORLDS[1:]):
        after=set(coordinates(name))
        remove,add=before-after,after-before
        version=store.active
        updated,changed=store.edit(version,remove,add)
        child=updated.matrix
        affected[tag]=changed
        reference=Matrix.compile(len(ids),after)
        assert reference.fingerprint==child.compact().fingerprint
        info=child.audit()
        old=PIN['edits'][tag]
        assert info['coordinates']==old['after'] and info['rows']==old['rows']
        assert (len(remove),len(add))==(old['deleted'],old['added'])
        assert store.edit(updated,remove,add)==(updated,frozenset())
        inverse,_=child.patch(add,remove)
        assert inverse.compact().fingerprint==matrix.fingerprint
        restored=store.undo(updated)
        assert restored.matrix is matrix and restored.serial==version.serial+2
        assert all(matrix.columns(a).get(p)!=child.columns(a).get(p) for a,p in changed)
        versions.append(child)
        report[tag]=dict(**info,removed=len(remove),added=len(add),affected_rows=len(changed),
           affected_vertices=len({a for a,p in changed}),appended_row_and_arc_bytes=child.payload-matrix.payload,
           compact_bytes=reference.payload,undo=restored.serial)
    return lex,versions,report,affected

def run(deps,folder,stream):
    check_stream(stream)
    fn,build_info=build(deps)
    labels,versions,updates,affected=knowledge(folder)
    models=[Session(fn,m) for m in versions]
    head=Head()
    assert sha(head.w.tobytes())==PIN['weights']
    h=hashlib.sha256()
    totals=Counter()
    by_world={k:Counter() for k in WORLDS}
    controls=[Counter() for j in range(4)]
    # All reads below consume only the frozen root and two-event address.
    with stream.open('rb') as fp:
        for i,line in enumerate(fp):
            old=json.loads(line)
            reconstructed=[]
            for k,(world,session) in enumerate(zip(WORLDS,models,strict=True)):
                group=[]
                for mode,data in enumerate(old[k]):
                    root,address=data[:2]
                    plan,reset=head.predict(tuple(address) if address else None)
                    out=[root,address,plan]
                    for j,program in enumerate((plan,reset,rotate(plan),plan[:1])):
                        numbers=session.lookup(root,program)
                        values=[labels[x] for x in numbers]
                        assert values==data[3+j]
                        out.append(values)
                        totals['native_calls']+=1
                        if program:totals['nonempty_programs']+=1
                        totals['returned_nodes']+=len(numbers)
                        controls[j][str(len(program))]+=1
                        if j==0:
                            ns,edges,inputs=session.trace()
                            w=by_world[world]
                            w['probes']+=1
                            w['visited_sources']+=sum(inputs)
                            w['arcs_read']+=sum(edges)
                            w['duplicates_or_root']+=sum(edges)-sum(ns)
                            w['retained_per_layer']+=sum(ns)
                            w['multivalued']+=int(len(numbers)>1)
                            w['max_active']=max(w['max_active'],max(ns))
                            w['no_program']+=int(not program)
                            w['empty_terminal']+=int(not numbers)
                    group.append(out)
                reconstructed.append(group)
            buf=pack(reconstructed)+b'\n'
            assert buf==line
            h.update(buf)
            totals['lines']+=1
    assert h.hexdigest()==PIN['log'] and totals['lines']==PIN['count'] and len(head.cache)==PIN['events']
    print(pack(dict(totals=totals,head_addresses=len(head.cache),weights=PIN['weights'],recomputed=h.hexdigest(),
             block=build_info,controls=controls,versions=updates,main=by_world,scratch_bytes=OUT*8)).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(lambda x:Path(x).resolve(),sys.argv[1:]))
