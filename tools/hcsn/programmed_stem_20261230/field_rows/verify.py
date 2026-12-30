"""Formal control cases and a checked all-rows comparison outside the incremental fast path."""
from pathlib import Path
import sys,json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from itertools import product
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from native_row import build_local
from rows import Matrix,Shelf,Ticket

def demand_error(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError('unverified state accepted')

def compare_exhaustive(fn):
    z=Counter()
    for mask in range(512):
        parent=Matrix.compile(3,((j//3+1,1,j%3+1) for j in range(9) if mask>>j&1))
        s=Shelf(fn,parent)
        old=s.bind(s.current())
        for bit in range(9):
            t=s.current()
            a,b=bit//3+1,bit%3+1
            tri=((a,1,b),)
            remove,add=(tri,()) if mask>>bit&1 else ((),tri)
            proposed=s.propose(t,remove,add)
            assert len(proposed)==2
            for broken in ((),proposed[:1],proposed[1:],proposed+proposed[:1],proposed+((3,17,b''),)):
                demand_error(s.commit,t,remove,add,broken)
                assert s.current() is t
                z['forbidden']+=1
            child,k=s.commit(t,remove,add,proposed)
            assert k['changed_rows']==2
            new=s.bind(child)
            target=mask^(1<<bit)
            truth=Matrix.compile(3,((j//3+1,1,j%3+1) for j in range(9) if target>>j&1))
            assert new.matrix.compact()==truth
            assert new.matrix.audit()['coords']==target.bit_count()
            for n in (1,2,3):
                for root in range(1,4):
                    for plan in product((1,11),repeat=n):
                        for bank,value in [(new,target),(old,mask)]:
                            active=(root,)
                            for r in plan:
                                active=tuple(v for v in (1,2,3) if v!=root and
                                    any((value>>((u-1)*3+v-1 if r==1 else (v-1)*3+u-1))&1 for u in active))
                            assert bank.lookup(root,plan)==active
                            z['queries']+=1
            assert not s.propose(child,remove,add)
            assert s.commit(child,remove,add,())[0] is child
            assert s.materialize(s.undo(child))==parent
            assert s.bind(child).matrix==new.matrix
            z['versions']+=1
    return dict(z)

def controls(fn):
    g=Matrix.compile(260,[(1,1,3),(2,1,3),(1,4,5),(259,4,7),(259,4,8)])
    shelf=Shelf(fn,g)
    t=shelf.current()
    rem=((1,1,3),)
    add=((1,1,4),)
    update=shelf.propose(t,rem,add)
    assert update==shelf.propose(t,rem*2,add*2)
    demand_error(shelf.propose,t,rem,rem)
    demand_error(shelf.commit,t,rem,rem,())
    demand_error(shelf.bind,Ticket())
    sibling=Shelf(fn,g)
    demand_error(sibling.bind,t)
    broken=(update[0][:2]+(b'\0\0',),*update[1:])
    for bad in (broken,update[1:],update[::-1],update+(update[0],),g,((1,1,bytearray([4,0])),),
            ((1,1,b'\4'),),((1,1,b'\4\0\4\0'),),((1,1,b'\4\0'),(259,4,b'\5\0'))):
        demand_error(shelf.commit,t,rem,add,bad)
    # A structurally consistent but falsely authorized *whole* graph.
    proper,scope=g.patch(rem,add)
    forged,_=proper.patch(((259,4,8),),((259,4,6),))
    assert forged.audit()['coords']==proper.audit()['coords']
    assert all(forged.columns(a).get(p)==proper.columns(a).get(p) for a,p in scope)
    assert forged.columns(259)!=proper.columns(259)
    demand_error(shelf.commit,t,rem,add,forged)
    old=shelf.bind(t)
    barrier=Barrier(2)
    def submit():
        barrier.wait()
        try:return shelf.commit(t,rem,add,update)[0]
        except ValueError:return None
    with ThreadPoolExecutor(2) as pool:
        handles=list(pool.map(lambda _:submit(),range(2)))
    assert sum(v is not None for v in handles)==1
    one=shelf.current()
    demand_error(shelf.commit,t,rem,add,update)
    new=shelf.bind(one)
    assert new.matrix.compact()==proper.compact()
    assert new.lookup(259,(4,))==(7,8)
    assert new.lookup(3,(11,))==(2,) and new.lookup(4,(11,))==(1,)
    change=((259,4,8),)
    two,_=shelf.commit(one,change,(),shelf.propose(one,change,()))
    second=shelf.bind(two)
    assert second.lookup(259,(4,))==(7,)
    assert second.lookup(4,(11,))==(1,)
    first_image=shelf._get(one)
    assert first_image.pages[-1] is shelf._get(t).pages[-1]
    assert first_image.edges.segments[0] is shelf._get(t).edges.segments[0]
    back1=shelf.undo(two)
    back0=shelf.undo(back1)
    assert shelf.materialize(back1)==new.matrix and shelf.materialize(back0)==g
    assert [shelf.generation(v) for v in (t,one,two,back1,back0)]==list(range(5))
    demand_error(shelf.commit,t,rem,add,update)
    demand_error(shelf.undo,back0)
    with ThreadPoolExecutor(3) as pool:
        result=list(pool.map(lambda i:(old,new,second)[i%3].lookup(3,(11,)),range(90)))
    assert result==[(1,2),(2,),(2,)]*30
    # A token can be read after rollback. It cannot overwrite the live root.
    return dict(exclusive_commits=1,simultaneous_reads=len(result),restored=True,retained_old_reader=True,
                forged_full_image_would_pass_touched_and_structural=True,actual_reject=True,reverse_consistent=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    fn,receipt=build_local(sys.argv[1])
    print(json.dumps(dict(control=controls(fn),finite=compare_exhaustive(fn),native=receipt),sort_keys=True,separators=(',',':')))
