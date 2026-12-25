"""Fit continuous controls on the training law, retaining both scoring criteria."""
from fluid import (np, torch, time, DESIGN, Law, Book, Portfolio, read, require, dump, solve, inverse, BASE,
                   check_sources, initialize, digest, codebook, Path, DEN)


def performance(p,amt):
    b = p.book
    require(amt.min()>=-2.e-9 and all(np.max(abs(amt.sum(t)-p.old.sum(t)))<2.e-7 for t in (1,2)),
            "margins")
    y,r,fees,q=b.rewards(amt[None])
    return dict(constant=p.l.price(y[0],False),recursive=p.l.price(y[0],True),mean=float(y.mean()),
                fee=float(fees.mean()),costs=r.mean((0,1,2)).tolist(),instruments=q.sum(2).mean((0,1)).tolist())


def experiment(p,old):
    a = np.zeros(p.n)
    outcomes = {"on": performance(p,p.real(a+1.)), "off":performance(p,p.real(a))}
    result = {}
    for label in ("constant","recursive"):
        q = np.concatenate(old[label]["choices"])/4.
        z,grid = p.settle(q,4)
        require(np.array_equal(z,4*q),"quarter lattice")
        outcomes[label+"_grid"] = performance(p,grid)
        require(abs(outcomes[label+"_grid"][label]-old[label]["value"])<2.e-12,"old benchmark")
        obj = p.objective(label=="recursive")
        x,proof,history = solve(obj,q)
        key,amt = p.settle(x)
        nominal = (x*DEN).astype(np.int64)
        offered = p.real(x)
        outcomes[label] = s = performance(p,offered)
        outcomes[label+"_integer"] = t = performance(p,amt)
        require(abs(proof["value"]-s[label])<2.e-12 and
                proof["bound"]>=max(outcomes[k][label] for k in ("on","off",label))-2.e-12,
                "real price")
        result[label] = dict(x=x.tolist(),settled=key.tolist(),repairs=int((key!=nominal).sum()),
                             largest=float(np.max(abs(amt-offered))),history=history,proof=proof,
                             difference=t[label]-s[label])
    for label in ("constant","recursive"):
        require(max(outcomes[k][label] for k in ("constant","recursive"))<=
                result[label]["proof"]["bound"]+2.e-12,"cross comparison")
    return dict(controls=result,scores=outcomes,edges=len(p.edges),dimension=p.n)


@torch.no_grad()
def train(path):
    clock=time.monotonic()
    require(not path.exists(),"fresh")
    net,panel,ref=initialize(False)
    law=Law(panel.tree)
    old=read("tree-policy-plans.json")
    check_sources(old)
    codes=codebook(panel)
    require(codes==old["codes"],"same histories")
    book=Book(net,panel,law)
    results=[]
    for i in range(len(DESIGN)):
        p=Portfolio(book,i)
        v=experiment(p,old["plans"][i])
        results.append(v)
        print(i,v["edges"],*(v["controls"][k]["proof"]["gap"] for k in ("constant","recursive")),
              round(time.monotonic()-clock,2),flush=True)
    files=("FLUID.md","fluid.py","fluid_fit.py","tree-cpu.json","tree-policy-plans.json",
           "tree_policy.py","tree_risk.py")
    dump(path,dict(reports=results,denominator=DEN,n=law.n,dates=law.tree.width,codes=codes,
                   sources={k:digest(k) for k in files},seconds=time.monotonic()-clock))


if __name__=="__main__":
    train(Path("fluid-training.json"))
