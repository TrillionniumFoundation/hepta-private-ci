"""Find nearest prior snapshot by leaf differences and count distinct inherited blobs."""
from functools import cache
from pathlib import Path
from hashlib import sha256
import json
import sys
from .census import all_heads,entries,digest
from .branches import describe
from .verify import require


def compare(old,new,branch):
    heads,roots,trees = all_heads(old)
    current,now,added = all_heads(new)
    require(branch in current and branch not in heads,"new branch required")
    inherited = {k for body in trees.values() for m,_,k in entries(body)
                 if m in (b'100644',b'100755')}
    trees.update(added)
    @cache
    def cost(x,y):
        if x==y:
            return 0
        def view(root):
            return {n:(m,k) for m,n,k in entries(trees[root])} if root else {}
        a,b = view(x),view(y)
        total = 0
        for name in a.keys()|b.keys():
            m,i = a.get(name,(None,None))
            n,j = b.get(name,(None,None))
            if (m,i)==(n,j):
                continue
            if m==n==b'40000':
                total += cost(i,j)
            elif m==b'40000':
                total += cost(i,None)+int(j is not None)
            elif n==b'40000':
                total += cost(None,j)+int(i is not None)
            else:
                total += 1
        return total
    target = now[branch]
    dist = sorted((cost(x,target),key,heads[key]) for key,x in roots.items())
    regular = set()
    seen = set()
    def visit(node):
        if node not in seen:
            seen.add(node)
            for m,_,k in entries(trees[node]):
                if m==b'40000':
                    visit(k)
                elif m in (b'100644',b'100755'):
                    regular.add(k)
    visit(target)
    novel = regular-inherited
    return dict(before=describe(heads),after=describe(current),branch=branch,tip=current[branch],
                nearest=dist[:5],ties=sum(x[0]==dist[0][0] for x in dist),
                regular=len(regular),novel=len(novel),novel_sha256=digest(novel),
                distances=sha256(json.dumps(dist,separators=(',',':')).encode()).hexdigest())


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),indent=2,sort_keys=True))
