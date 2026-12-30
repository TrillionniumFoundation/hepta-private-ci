"""Test exhaustive paths on the new layout and independent dense semantics plus process-local rollback."""
import sys,json,ctypes as C
from pathlib import Path
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pages import Book,Kernel,Matrix,EMPTY,emit,_State,_Snapshot
from rows import Ticket,_pack,EXTENT,OUT

def no(f,*a):
    try:f(*a)
    except ValueError:return
    raise AssertionError('required rejection')
def bound(book,t):
    active=book._get(t)
    # A Python export would be an independent, slow oracle. Binder must not use it.
    old=_State.flatten
    def forbidden(*_):raise AssertionError('hidden full materialization')
    try:
        _State.flatten=forbidden
        out=book.bind(t)
    finally:_State.flatten=old
    assert out.matrix is active
    for i,b in enumerate(active.buffers):
        p=out.arguments[2*i]
        assert out.arguments[2*i+1]==len(b) and p._objects is b
        assert C.cast(p,C.c_void_p).value==C.cast(C.c_char_p(b),C.c_void_p).value
    return out

def small(prog):
    masks=cases=queries=forbidden=0
    def graph(m):return Matrix.compile(3,((1+j//3,1,1+j%3) for j in range(9) if (m>>j)&1))
    for mask in range(512):
        parent=graph(mask)
        book=Book(prog,parent)
        old=bound(book,book.current())
        masks+=1
        for bit in range(9):
            flip=mask^(1<<bit)
            a,b=1+bit//3,1+bit%3
            r=((a,1,b),)
            drop,add=(r,()) if (mask>>bit)&1 else ((),r)
            t=book.current()
            candidate=book.propose(t,drop,add)
            assert len(candidate)==2
            for bad in ((),candidate[:1],candidate[1:],candidate[::-1],candidate+(candidate[1],)):
                no(book.commit,t,drop,add,bad)
                forbidden+=1
            u,info=book.commit(t,drop,add,candidate)
            new=bound(book,u)
            assert book.materialize(u)==graph(flip)
            assert info['override_count']==2 and info['reissued_shards']==len({a,b})
            for v in range(4):
                if v not in (a,b):assert new.matrix.parts[v] is old.matrix.parts[v]
            for size in (1,2,3):
                for q in product((1,11),repeat=size):
                    for start in range(1,4):
                        for session,source in ((old,mask),(new,flip)):
                            active=(start,)
                            for rel in q:
                                active=tuple(w for w in (1,2,3) if w!=start and
                                    any((source>>((i-1)*3+w-1 if rel==1 else (w-1)*3+i-1))&1 for i in active))
                            assert session.lookup(start,q)==active
                            queries+=1
            assert book.commit(u,drop,add,())[0] is u
            v,_=book.commit(u,add,drop,book.propose(u,add,drop))
            assert all(x is EMPTY for x in book._get(v).parts)
            t=book.undo(v)
            assert book._get(t) is new.matrix
            assert book.materialize(book.undo(t))==parent
            cases+=1
    return dict(masks=masks,versions=cases,queries=queries,rejections=forbidden)

def controls(prog):
    g=Matrix.compile(260,[(1,1,2),(2,1,3),(3,1,4),(4,1,5),(5,4,6),(5,4,7)])
    book=Book(prog,g)
    t=book.current()
    old=bound(book,t)
    rem=((4,1,5),(5,4,7))
    put=((4,1,6),(5,4,8))
    plan=book.propose(t,rem,put)
    no(book.bind,Ticket())
    no(Book(prog,g).bind,t)
    no(book.commit,t,rem,put,g)
    no(book.commit,t,rem,rem,())
    no(book.commit,t,rem,put,plan+((259,1,b''),))
    assert book.propose(t,rem*2,put*2)==plan
    b=Barrier(2)
    def submit(_):
        b.wait()
        try:return book.commit(t,rem,put,plan)[0]
        except ValueError:return None
    with ThreadPoolExecutor(2) as pool:
        tickets=list(pool.map(submit,range(2)))
    assert sum(u is not None for u in tickets)==1
    t1=book.current()
    new=bound(book,t1)
    assert old.lookup(2,(1,1,1))==(5,) and new.lookup(2,(1,1,1))==(6,)
    assert new.lookup(5,(11,))==() and new.lookup(6,(11,))==(4,)
    assert new.lookup(5,(4,))==(6,8)
    nxt=((9,4,7),)
    t2,k=book.commit(t1,(),nxt,book.propose(t1,(),nxt))
    current=bound(book,t2)
    assert current.lookup(9,(4,))==(7,) and new.lookup(9,(4,))==()
    assert k['reissued_shards']==1
    assert all(current.matrix.parts[n] is new.matrix.parts[n] for n in (0,2,3))
    assert current.matrix.parts[1] is not new.matrix.parts[1]
    assert book._get(book.undo(t2)) is new.matrix
    restored=book.undo(book.current())
    assert book._get(restored) is old.matrix
    no(book.commit,t,rem,put,plan)
    no(book.commit,t2,(),(),())
    with ThreadPoolExecutor(3) as pool:
        values=list(pool.map(lambda i:(old,new,current)[i%3].lookup(2,(1,1,1)),range(90)))
    assert values==[(5,),(6,),(6,)]*30
    return dict(competing_commits=1,retained_reads=len(values),restored=True,single_shard_reissue=1)

def boundary(prog):
    from rows import U64
    g=Matrix.compile(8,[(1,1,2)])
    bad=0
    def altered(raw):
        return _Snapshot(prog.fn,_State(g,(EMPTY,raw,EMPTY,EMPTY)))
    # Direct ABI tests use real live bytes and a private scratch, never an arbitrary pointer.
    key=(1<<5)|1
    for raw in (b'',bytes(15),U64.pack(1)+bytes(6),
                U64.pack(1)+U64.pack((key<<40)|(7<<20)|6)+bytes(6),
                U64.pack(1)+U64.pack((key<<40)|(8<<20)|9)+bytes(8),
                U64.pack(1)+U64.pack((key<<40)|(10<<20)|8)+bytes(8),
                emit({key:b'\0\0'}),emit({key:b'\t\0'}),bytes(EXTENT+2)):
        no(altered(raw).lookup,1,(1,))
        bad+=1
    # Syntactically valid but unauthorized overlays pass raw numerical checks.
    assert altered(emit({key:b'\x03\0'})).lookup(1,(1,))==(3,)
    store=Book(prog,g)
    no(store.commit,store.current(),(),(),((1,1,b'\x03\0'),))
    wide=Book(prog,Matrix.compile(49151,[(49151,4,i) for i in range(1,49151)]))
    j=wide.current()
    pair=((49151,4,1),)
    h,_=wide.commit(j,pair,(),wide.propose(j,pair,()))
    assert bound(wide,h).lookup(49151,(4,))==tuple(range(2,49151))
    # Valid root near the single-shard ceiling. Each edit adds one new destination to one high-degree row.
    base=Matrix.compile(49151,((1+4*u,4,b) for u in range(11) for b in range(1,45001)))
    huge=Book(prog,base)
    start=huge.current()
    first=tuple((1+4*u,4,45001) for u in range(11))
    one,stats=huge.commit(start,(),first,huge.propose(start,(),first))
    for k in range(6):
        nextrow=tuple((45+4*k,4,b) for b in range(1,4097))
        two,stats=huge.commit(one,(),nextrow,huge.propose(one,(),nextrow))
        one=two
    threshold=stats['borrowed_patch_bytes']
    more=tuple((69,4,b) for b in range(1,4097))
    draft=huge.propose(one,(),more)
    two,_=huge.commit(one,(),more,draft)
    tail=tuple((73,4,b) for b in range(1,4097))
    no(huge.commit,two,(),tail,huge.propose(two,(),tail))
    assert huge.current() is two
    assert bound(huge,two).lookup(69,(4,))==tuple(b for b in range(1,4097) if b!=69)
    assert bound(huge,two).lookup(73,(4,))==()
    return dict(native_refusals=bad,raw_semantic_exposure=True,host_rejected=True,
        maximum_vertex=49151,largest_return=49149,extent_rejected=True,prior_delta_bytes=threshold)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    core=Kernel(sys.argv[1])
    print(json.dumps(dict(control=controls(core),boundary=boundary(core),small=small(core),build=core.receipt),
                     sort_keys=True,separators=(',',':')))
