"""Direct comparison for well-formed synthetic inputs. No controller, HCSN weights, or v9 code."""
from fractions import Fraction as F

def amount(s):
    return F(*map(int,s.split("/"))) if "/" in s else F(s)

def op(kind,a,b):
    x,u=a
    y,v=b
    if kind<2:
        if u!=v:raise ValueError("unit_mismatch")
        return (x+y if kind==0 else x-y),u
    if kind==2:return x*y,tuple(i+j for i,j in zip(u,v))
    return x/y,tuple(i-j for i,j in zip(u,v))

def closure(values,facts,output,dimensions=None,forward=False):
    """Independent serial scan, checked against forward and inverse synthetically known witnesses."""
    t={k:(amount(s),tuple(d)) for k,(s,d) in values.items()}
    touched=True
    while touched:
        touched=False
        for r,i,j,k in facts:
            fn=r%4
            have={(h in t) for h in (i,j,k)}
            if have=={True}:
                if fn==3 and not t[j][0]:return None,"undefined"
                if op(fn,t[i],t[j])!=t[k]:return None,"conflict"
                continue
            if i in t and j in t:
                if fn==3 and not t[j][0]:continue
                t[k]=op(fn,t[i],t[j])
            elif forward:continue
            elif k in t and i in t:
                if fn==0:out=op(1,t[k],t[i])
                elif fn==1:out=op(1,t[i],t[k])
                elif fn==2:
                    if not t[i][0]:continue
                    out=op(3,t[k],t[i])
                else:
                    if not t[i][0] or not t[k][0]:continue
                    out=op(3,t[i],t[k])
                t[j]=out
            elif k in t and j in t:
                if fn>=2 and not t[j][0]:continue
                t[i]=op(fn^1,t[k],t[j])
            else:continue
            touched=True
    if not all(i in t for f in facts for i in f[1:]):return None,"undefined"
    if dimensions and any(t[i][1]!=u for i,u in dimensions.items()):return None,"unit_mismatch"
    num,d=t[output]
    return (str(num),d),"ok"

def coupled(values,facts,output):
    """Independent stronger baseline for the all-scalar additive examples."""
    if any(any(u) for _,u in values.values()) or any(f[0]%4>1 for f in facts):
        raise ValueError("only homogeneous dimensionless additive systems")
    names=sorted(set(i for f in facts for i in f[1:])-values.keys())
    rows=[]
    for rel,x,y,z in facts:
        row=[F(0) for _ in range(len(names)+1)]
        for i,coef in [(x,1),(y,-1 if rel%4 else 1),(z,-1)]:
            if i in names:row[names.index(i)]+=coef
            else:row[-1]-=coef*amount(values[i][0])
        rows.append(row)
    for c in range(len(names)):
        i=next((i for i in range(c,len(rows)) if rows[i][c]),None)
        if i is None:return None
        rows[i],rows[c]=rows[c],rows[i]
        rows[c]=[a/rows[c][c] for a in rows[c]]
        for j,r in enumerate(rows):
            if j!=c:rows[j]=[a-r[c]*b for a,b in zip(r,rows[c])]
    if any(r[-1] for r in rows[len(names):]):return None
    return str(rows[names.index(output)][-1])
