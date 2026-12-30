"""Finite score-domain check, a nonzero certified addition, and path loss examples."""
from pathlib import Path
import json
import sys
import numpy as np
from gate import require,fuse,abstaining_pen
from inference import load


def neighbors(mask):
    # For each interior point, does a point in its closed sup-norm one box satisfy mask?
    out = mask
    for axis in range(mask.ndim):
        rotated = np.moveaxis(out,axis,0)
        out = np.moveaxis(rotated[2:]|rotated[1:-1]|rotated[:-2],0,axis)
    return out


def vector(d,offset=0):
    return np.stack([np.maximum(0,d),np.maximum(0,-d)],axis=1).astype('i8')+offset


def enumerate_pairs():
    shape = (9,)*6
    grid = np.indices(shape,dtype='i2').reshape(6,-1)-4
    p = [vector(z) for z in grid[:3]]
    q = [vector(z,4) for z in grid[3:]]
    require(all(np.all(w>=s) for s,w in zip(p,q)),'max extension')
    out = fuse(p,q,[1,1,1])
    old,new,strict,raw = (out[k].reshape(shape) for k in ('parent','selective','double','plain'))
    # Separate expression for binary classes, derived directly from signed differences.
    check = np.full(len(p[0]),-1,dtype=int)
    for d,sign in [(0,1),(1,-1)]:
        accepted = (grid[:3]*sign>0).all(0)
        added = (grid[3:]*sign>1).all(0)&(grid[:3]*sign>1).any(0)
        check[accepted|added] = d
    require(np.array_equal(new,check.reshape(shape)),'binary truth table')
    require(np.all((old<0)|(new==old)),'old changed')
    center = (slice(1,-1),)*6
    additions = (old[center]<0)&(new[center]>=0)
    twice = (old[center]<0)&(strict[center]>=0)
    for d in (0,1):
        wrong = neighbors(new==1-d)
        require(not np.any(wrong&additions&(new[center]==d)),'opposite vote')
    missing = neighbors(new<0)
    require(not np.any(twice&missing),'uncertified double')
    require((additions&missing).any() and twice.any(),'non-vacuous')
    return dict(configurations=int(old.size),interior=int(additions.size),
                legal_shift_pairs=int(additions.size*3**6),
                parent_accepted=int((old>=0).sum()),
                changed_old=int(((old>=0)&(old!=new)).sum()),
                plain_flips=int(((old>=0)&(raw>=0)&(old!=raw)).sum()),
                interior_additions=int(additions.sum()),opposite_neighbors=0,
                additions_can_abstain=int((additions&missing).sum()),
                double_interior_additions=int(twice.sum()),double_can_abstain=0)


def single():
    d,e = np.indices((9,9),dtype='i8').reshape(2,-1)-4
    p,q = vector(d),vector(e,4)
    a = fuse([p],[q],[1])
    b = abstaining_pen(p,q,1)
    require(np.array_equal(a['selective'],a['parent']),'single degeneration')
    old,new = b['parent'],b['selective']
    require(np.all((old<0)|(new==old)),'selective pen preservation')
    return dict(configurations=len(d),raw_added=0,
                abstaining_added=int(((old<0)&(new>=0)).sum()))


def template_test(root):
    from design import build,MODES
    from knowledge_distill.compress import compress
    from gate import scores
    actual = load(root)
    full,_,_,_ = compress(root)
    weights,info = build(root)
    records = []
    labels = [full[m][1] for m in MODES]
    for d in range(10):
        ids = [np.flatnonzero(y==d) for y in labels]
        for i in range(max(map(len,ids))):
            records.append([int(rows[i%len(rows)]) for rows in ids])
    vectors = [full[m][0][np.asarray(records)[:,i]] for i,m in enumerate(MODES)]
    out = actual(*vectors)
    p,q = [[scores(x,*weights[m][i]) for m,x in zip(MODES,vectors)] for i in (0,1)]
    tau = [info['modes'][m]['threshold'] for m in MODES]
    check = fuse(p,q,tau)
    require(np.array_equal(out,check['selective']),'inference')
    rejected = 0
    huge = vectors[0].copy()
    huge[0,0] = (1<<24)+1
    for x in [np.zeros((0,384),dtype='i8'),vectors[0][:-1],vectors[0].astype(float),
              huge,vectors[0][:,:-1]]:
        try:
            actual(x,*vectors[1:])
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('invalid input')
    return dict(rows=len(records),malformed_rejected=rejected,
                accepted={name:int((values>=0).sum()) for name,values in check.items()})


if __name__=='__main__':
    print(json.dumps(dict(binary=enumerate_pairs(),single=single(),synthetic=template_test(
          Path(sys.argv[1])),external_actions=0),indent=1,sort_keys=True))
