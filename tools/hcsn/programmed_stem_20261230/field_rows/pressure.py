"""Exercise real edit/undo chains at the fixed v9 segment limit."""
from pathlib import Path
import sys,struct,json,time
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from native_row import build_local
from rows import _Image,_Column,Matrix,Shelf,PAGE,U64
from check import knowledge,load,pack

def relocate(image):
    # Trusted copy of live relations. Maintain canonical ordering without decoding each endpoint.
    source=image.flatten()
    targets=bytearray(2)
    relations=bytearray(8)
    directory=bytearray(len(source.directory))
    for i,(desc,) in enumerate(struct.iter_unpack('<Q',source.directory)):
        first,end=desc&0xffffffff,desc>>32
        if first==end:continue
        start=len(relations)//8
        for k in range(first,end):
            h=U64.unpack_from(source.rows,8*k)[0]
            a,b=h&0xffffff,(h>>24)&0xffffff
            left=len(targets)//2
            targets.extend(source.targets[2*a:2*b])
            relations.extend(U64.pack(((h>>48)<<48)|((left+b-a)<<24)|left))
        U64.pack_into(directory,i*8,((len(relations)//8)<<32)|start)
    compact=Matrix(bytes(directory),bytes(relations),bytes(targets)+bytes(6))
    return _Image(compact.n,tuple(compact.directory[j:j+8*PAGE] for j in range(0,len(directory),8*PAGE)),
                  _Column.initial(8,compact.rows),_Column.initial(2,bytes(targets)))

class Retention(Shelf):
    def renew(self,t,*,full=False):
        with self._lock:
            if self._current is not t:raise ValueError('stale physical compaction')
            old=self._get(t)
            image=_Image.admitted(old.flatten().compact()) if full else relocate(old)
            # Physical normalization does not introduce a separate logical undo operation.
            return self._publish(image)

def refuse(f,*a):
    try:f(*a)
    except ValueError:return
    raise AssertionError('stale operation accepted')

def stress(fn,parent,commands,expected,label,steps):
    m=Retention(fn,parent)
    t=m.current()
    old=m.bind(t)
    report=[]
    receipts=[]
    for step in range(steps):
        drop,add=commands[step%2]
        status='ok'
        budget={'edit':0,'repair':0,'retry':0}
        def measured(k,f):
            start=time.thread_time_ns()
            try:return f()
            finally:budget[k]+=time.thread_time_ns()-start
        def apply_changes():
            v,info=m.commit(t,drop,add,m.propose(t,drop,add))
            s=m.bind(v)
            return v,s
        previous=t
        try:t,reader=measured('edit',apply_changes)
        except ValueError as exc:
            assert str(exc) in ('compact target segments first','compact relation segments first')
            status=str(exc)
            assert m.current() is previous and m.materialize(t).compact()==expected[step%2]
            t=measured('repair',lambda:m.renew(previous))
            refuse(m.renew,previous)
            refuse(m.commit,previous,drop,add,())
            assert m.materialize(t)==expected[step%2]
            assert m.materialize(t).audit()==expected[step%2].audit()
            t,reader=measured('retry',apply_changes)
        # The checks below have no part in the speed comparison.
        assert reader.matrix.compact()==expected[(step+1)%2]
        report.append(dict(step=step+1,physical=list(map(len,reader.matrix.buffers)),result=status,
                            cpu_ms={k:round(v/1e6,5) for k,v in budget.items()}))
        receipts.append((t,reader))
    for j in reversed(range(steps)):
        t=m.undo(t)
        assert m.materialize(t).compact()==expected[j%2]
    refuse(m.undo,t)
    assert m.materialize(t).compact()==parent.compact() and old.matrix==parent
    for i,(issued,session) in enumerate(receipts):
        assert m.materialize(issued)==session.matrix
        refuse(m.commit,issued,(),(),())
    return dict(world=label,series=report,undo_steps=steps,retained=len(receipts),physical_root_equal=m.materialize(t)==parent,
                spent_cpu_ms=round(sum(sum(h['cpu_ms'].values()) for h in report),5))

def benchmark(deps,folder):
    fn,rc=build_local(deps)
    names,graphs,_,_=knowledge(folder)
    vocab={s:i for i,s in enumerate(names) if i}
    def coords(file):
        return {(vocab[a],p,vocab[b]) for a,p,b in load(folder,file)}
    root=coords('kb.txt')
    target=coords('kb_swapped.txt')
    drop,put=tuple(sorted(root-target)),tuple(sorted(target-root))
    exact=(graphs[0],graphs[1].compact())
    result=stress(fn,graphs[0],((drop,put),(put,drop)),exact,'swapped',10)
    # Target extent rather than descriptor extent. One reverse-free row repeatedly grows by 4096.
    base=Matrix.compile(4097,())
    add=tuple((1,4,v) for v in range(2,4098))
    desired=(base,Matrix.compile(4097,add))
    # Reach a near-full target segment with valid but unreachable surplus, then test the same edit.
    padding=bytes(1048576-len(base.targets))
    near=Matrix(base.directory,base.rows,base.targets[:-6]+padding+bytes(6))
    small=stress(fn,near,(((),add),(add,())),desired,'target-boundary',2)
    return dict(real=result,boundary=small,native=rc)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(pack(benchmark(*[Path(v).resolve() for v in sys.argv[1:]])).decode())
