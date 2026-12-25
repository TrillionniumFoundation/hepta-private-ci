"""Independent exhaustive policy search on reduced tables."""
from itertools import product
import numpy as np
from offer import act, measure, summary, thresholds, first_bit, RISK, STRATEGY, fit, gross, ce


def fixture(seed,n=5):
    rng=np.random.default_rng(seed)
    return dict(rate=rng.integers(0,5,size=n),signal=rng.integers(0,4,size=(n,18,2)),
                first=rng.random((n,18,2)),last=rng.random((n,18,2,18,2)),
                initial=rng.random((n,5,4)))


def policies(menu,stage):
    books,actions=act(menu)
    for book in books:
        yield dict(book=book,first=-1,second=(-1,-1))
        if stage=="direct":
            continue
        for a,b,c in product(actions,[-1]+actions,[-1]+actions):
            if stage!="fixed" or b==c:
                yield dict(book=book,first=a,second=(b,c))


def exhaustive(table,cut,menu):
    overall=fit(table,cut,menu)
    count=0
    for stage in STRATEGY:
        flags=first_bit(table,cut)
        cells=[~flags,flags] if stage=="both" else [np.ones(len(flags),bool)]
        best=np.full((len(cells),2),-np.inf)
        for p in policies(menu,stage):
            v=measure(table,cut,stage,[p]*len(cells))
            count+=1
            for j,cell in enumerate(cells):
                if not cell.any():
                    continue
                for q,risk in enumerate(RISK):
                    val=ce([v[i][risk] for i in np.where(cell)[0]])
                    best[j,q]=max(best[j,q],val)
        for k,risk in enumerate(RISK):
            law=overall[risk][stage]
            for h,cell in enumerate(cells):
                if cell.any():
                    np.testing.assert_allclose(-np.log(law[h]["loss"]),best[h,k],rtol=0,atol=2.e-14)
                elif law[h]["first"]!=-1:
                    raise ValueError("empty support")
    return count


if __name__=="__main__":
    total=0
    for seed in range(5):
        table=fixture(seed)
        if seed==0:
            table["rate"].fill(0)
            table["signal"].fill(0)
        for menu in ("base","dictionary","raw"):
            total+=exhaustive(table,thresholds(table),menu)
    print(total,"policies checked under both prices")
