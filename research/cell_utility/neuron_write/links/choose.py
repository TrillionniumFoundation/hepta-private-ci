"""Keep self links. Charge each local bound to the caller who must meet it."""
from itertools import product


def solve(matrix,cap,symmetric):
    n = len(matrix)
    if min(n,cap)<0 or not n or any(len(r)!=n or any(type(x) is not int or x<0 for x in r) for r in matrix):
        raise ValueError("matrix")
    if any(matrix[i][i]>cap for i in range(n)):
        raise ValueError("own bank above budget")
    needs = {i for i in range(n) if sum(matrix[i])>cap}
    shared = [(i,j) for i in sorted(needs) for j in sorted(needs) if symmetric and i<j and
              matrix[i][j] and matrix[j][i]]
    if len(shared)>20:
        raise ValueError("exact enumeration budget")
    def edge(i,j):
        return (min(i,j),max(i,j)) if symmetric else (i,j)
    both = set(shared)
    order = {i:sorted((j for j in range(n) if j!=i and matrix[i][j] and edge(i,j) not in both),
                      key=lambda j:(-matrix[i][j],j)) for i in needs}
    best = None
    for assignment in product((False,True),repeat=len(shared)):
        removed = {k for k,b in zip(shared,assignment,strict=True) if b}
        for i in sorted(needs):
            load = sum(v for j,v in enumerate(matrix[i]) if edge(i,j) not in removed)
            for j in order[i]:
                if load<=cap:
                    break
                load -= matrix[i][j]
                removed.add(edge(i,j))
            if load>cap:
                break
        else:
            item = len(removed),sorted(removed)
            if best is None or item<best:
                best = item
    if best is None:
        raise ValueError("infeasible")
    count,cut = best
    after = [sum(v for j,v in enumerate(row) if edge(i,j) not in cut) for i,row in enumerate(matrix)]
    if max(after)>cap:
        raise ArithmeticError("bad solution")
    return dict(count=count,cut=[list(k) for k in cut],shared=len(shared),cases=1<<len(shared),after=after)
