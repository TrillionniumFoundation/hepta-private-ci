"""All-context exact certificates on a single slot of a 3x3 relation product."""
from edit import neural,direct,np
def rectangle(x,y):
    return sum(1<<(3*i+j) for i in range(3) for j in range(3) if (x>>i)&1 and (y>>j)&1)
def check():
    # One observed upstream row and one observed downstream column range over all subsets.
    v=np.arange(512,dtype='i2')
    masks=[rectangle(x,y) for x in range(8) for y in range(8)]
    old=v[:,None]
    new=v[None,:]
    # Nonempty old support has an exact protected positive if any old path survives
    # OR a new witness exists in that same rectangle. Removal = old & ~new.
    total=0
    good=0
    preservable=0
    for m in masks:
        original=old&m
        survivors=(old&new)&m
        added=(new&~old)&m
        actually=(new&m)!=0
        same=((original!=0)==actually)
        cert=np.where(original!=0,(survivors!=0)|(added!=0),added==0)
        assert np.array_equal(cert,same)
        total+=same.size
        good+=int(same.sum())
        preservable+=int(((old!=new)&same).sum())
    # Synchronized stale checks can admit two edits whose cross term was never checked.
    r=s=1
    r2=r|(1<<1)
    s2=s|(1<<5)
    vals=[neural(a,b) for a,b in [(r,s),(r2,s),(r,s2),(r2,s2)]]
    assert vals==[1,1,1,5] and neural(r2,s2)==direct(r2,s2)
    # A local edge can be immaterial in one composition and decisive in another.
    assert neural(r2,s)==neural(r,s) and neural(r2,273)!=neural(r,273)
    # A self-supported cycle cannot serve as an independent root after withdrawal.
    from edit import closure
    old_graph={0:{1},1:{0,2},2:{1}}
    after={1:{2},2:{1}}
    assert closure(old_graph,{0})=={0,1,2} and closure(after,{0})=={0}
    return dict(rectangles=len(masks),contexts=total,preserved=good,changed_but_invisible=preservable,
        simultaneous=vals,cycle_before=3,cycle_after=1)
