"""Independent exact solver for the small, typed, finite-difference comparison families only."""
from fractions import Fraction as F

def scalar(values,facts,output,dimensions=None):
    known={k:F(v[0]) for k,v in values.items()}
    ids=sorted({v for f in facts for v in f[1:]}-known.keys())
    def residual(vec):
        env={**known,**dict(zip(ids,vec))}
        result=[]
        for rel,i,j,k in facts:
            x,y,z=env[i],env[j],env[k]
            result.append((x+y-z,x-y-z,x*y-z,y*z-x)[rel%4])
        return result
    zero=[F(0)]*len(ids)
    c=residual(zero)
    rows=[[a] for a in c]
    for j in range(len(ids)):
        probe=zero.copy()
        probe[j]=F(1)
        r=residual(probe)
        for i,y in enumerate(r):rows[i].append(y-c[i])
    # Check the affine assumption at an additional point.
    w=list(range(2,2+len(ids)))
    assert residual(w)==[sum(a*b for a,b in zip(r,[1]+w)) for r in rows]
    pivot={}
    for col,name in enumerate(ids,1):
        candidate=next((i for i,r in enumerate(rows) if r[col] and i not in pivot.values()),None)
        if candidate is None:continue
        pivot[name]=candidate
        row=rows[candidate]
        rows[candidate]=[a/row[col] for a in row]
        for i,r in enumerate(rows):
            if i!=candidate:rows[i]=[a-r[col]*b for a,b in zip(r,rows[candidate])]
    if any(r[0] and not any(r[1:]) for r in rows):return None,"inconsistent"
    if len(pivot)!=len(ids):return None,"rank_deficient"
    point={**known,**{k:-rows[i][0] for k,i in pivot.items()}}
    if any(rel%4==3 and not point[j] for rel,_,j,_ in facts):return None,"undefined"
    assert not any(residual([point[k] for k in ids]))
    return str(point[output]),"ok"
