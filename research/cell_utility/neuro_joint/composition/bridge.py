"""Terminal-only inverse problem with supplied semantic token groups."""
import numpy as np

from .infer import Model
from .simulator import K, ROLES, check


def identify(roles,records):
    slots = ROLES*K
    parent = list(range(slots))

    def find(x):
        while parent[x]!=x:
            x = parent[x]
        return x

    for a,b,x,y in records:
        u,v = int(roles[a]),int(roles[b])
        check(0<=u<2<=v<ROLES and 0<=x<K and 0<=y<K,"terminal type or key")
        left,right = find(K*u+x),find(K*v+y)
        if left!=right:
            parent[max(left,right)] = min(left,right)
    groups = {}
    for i in range(slots):
        groups.setdefault(find(i),[]).append(i)
    parts = tuple(groups.values())
    for part in parts:
        check(len(set(int(i//K) for i in part))==len(part),"inconsistent equality")
    return parts


def colors(parts):
    # Each first-group input is assigned its own index as latent color.
    # The four rows must each use every color once. Exact backtracking
    # enforces inequality constraints between all components sharing a row.
    used = [0]*ROLES
    labels = [-1]*len(parts)
    rows = [tuple(i//K for i in part) for part in parts]
    branches = 0
    for i,part in enumerate(parts):
        if part[0]<K:
            labels[i] = part[0]
            for r in rows[i]:
                used[r] |= 1<<labels[i]

    def search():
        nonlocal branches
        choice,mask,width = None,None,K+1
        for i,blocks in enumerate(rows):
            if labels[i]>=0:
                continue
            options = (1<<K)-1
            for r in blocks:
                options &= ~used[r]
            size = options.bit_count()
            if size==0:
                return False
            if size<width:
                choice,mask,width = i,options,size
        if choice is None:
            return True
        while mask:
            bit = mask & -mask
            mask -= bit
            labels[choice] = bit.bit_length()-1
            branches += 1
            for r in rows[choice]:
                used[r] |= bit
            if search():
                return True
            for r in rows[choice]:
                used[r] ^= bit
            labels[choice] = -1
        return False
    check(search(),"infeasible terminal constraints")
    out = np.full(ROLES*K,-1)
    for part,c in zip(parts,labels,strict=True):
        out[part] = c
    return out.reshape(ROLES,K),branches


def solve(roles,records):
    parts = identify(roles,records)
    maps,visits = colors(parts)
    maps[2:] = np.argsort(maps[2:],axis=1)
    model = Model(roles.copy(),maps)
    table = model.table()
    check(all(table[b,table[a,x]]==y for a,b,x,y in records),"terminal inconsistency")
    return model,dict(equalities=len(records),components=len(parts),branches=visits)


def align(model,anchors):
    # The alignment solver sees only public token, input key and disclosed key.
    perm = np.full(K,-1,dtype=int)
    table = model.table()
    for token,x,z in anchors:
        check(0<=model.index[token]<2 and 0<=x<K and 0<=z<K,"anchor type or key")
        i = table[token,x]
        check(perm[i]<0 and z not in perm,"duplicate or incompatible anchor")
        perm[i] = z
    perm[perm<0] = np.setdiff1d(np.arange(K),perm)
    out = model.maps.copy()
    out[:2] = perm[out[:2]]
    out[2:] = out[2:,np.argsort(perm)]
    return Model(model.index.copy(),out)
