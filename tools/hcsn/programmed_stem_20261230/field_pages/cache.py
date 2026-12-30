"""Strong alternative: share the first contiguous image with subsequent independent sessions."""
from pathlib import Path
import sys,time,gc
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trial import watch,pair,build_local,Book,Kernel,knowledge,load,pack,WORLDS,Shelf
from rows import _Reader
class Shared:
    def __init__(self,book,t):
        if type(book)!=Shelf:raise ValueError('verified contiguous shelf required')
        with book._lock:
            state=book._get(t)
            self._fn=book._native
        self._matrix=state.flatten()
    def flatten(self):return self._matrix
    def bind(self):return _Reader(self._fn,self)
def run(deps,folder):
    p=Kernel(deps)
    fn,stamp=build_local(deps)
    names,graphs,_,_=knowledge(folder)
    ids={s:j for j,s in enumerate(names) if j}
    def source(name):return {(ids[a],p,ids[b]) for a,p,b in load(folder,name)}
    base=source('kb.txt')
    old,new=Shelf(fn,graphs[0]),Book(p,graphs[0])
    result={}
    for k,tag in enumerate(WORLDS):
        left,right=old.current(),new.current()
        if k:
            target=source('kb_'+tag+'.txt')
            drop,put=tuple(sorted(base-target)),tuple(sorted(target-base))
            left,_=old.commit(left,drop,put,old.propose(left,drop,put))
            right,_=new.commit(right,drop,put,new.propose(right,drop,put))
        shared=Shared(old,left)
        reader=shared.bind()
        delta=new.bind(right)
        assert shared.flatten().compact()==new.materialize(right)
        extra=shared.bind()
        assert reader.matrix is extra.matrix and reader.work is not extra.work
        if k:
            old.undo(left)
            new.undo(right)
        scans=0
        for u in range(1,graphs[0].n+1,401):
            for plan in ((1,),(1,11),(11,1,3),(4,)):
                assert reader.lookup(u,plan)==extra.lookup(u,plan)==delta.lookup(u,plan)
                scans+=1
        gc.collect()
        gc.disable()
        try:
            warm=pair(shared.bind,lambda:new.bind(right),101,1000)
            cold=pair(lambda:Shared(old,left).bind(),lambda:new.bind(right),101,1000)
        finally:gc.enable()
        result[tag]=dict(first_us=cold,additional_us=warm,reads_per_arm=scans,
            contiguous_payload=shared.flatten().payload,shared_segments=list(map(len,delta.matrix.parts)))
    return dict(worlds=result,paged=p.receipt,control=stamp)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(pack(run(*(Path(x).resolve() for x in sys.argv[1:]))).decode())
