"""Independent complete-tree enumeration on small markets, including compulsory refreshes."""
from itertools import product
import numpy as np
from oracle_offers import envelope,certainty
from offer import act,MODES,PRICE,RISK,MENUS
from test_offer import fixture


def score(q):
    return float(sum(q)/8+min(q)/2)


def brute(table,menu,paid=False,force=None):
    books,actions=act(menu)
    n=len(table["rate"])
    out={k:[] for k in (*RISK,"future")}
    count=0
    for i in range(n):
        best={k:-np.inf for k in RISK}
        relaxed=np.full((2,2),-np.inf)
        for book in books:
            if force is not None and book[force]==4:
                continue
            start=table["initial"][i,book,np.arange(4)]
            if not paid:
                direct=score(start)-33./256.
                for k in RISK:
                    best[k]=max(best[k],direct)
                relaxed=np.maximum(relaxed,direct)
            for a in actions:
                m=MODES[a]
                choices=[b for b in [-1]+actions if (not paid or a<16 or 0<=b<16)]
                # Evaluate every function of the observed first sign.
                options=[]
                for j in range(2):
                    nxt=start.copy()
                    nxt[m]=table["first"][i,a,j]
                    rows=[]
                    for b in choices:
                        row=[]
                        for u in range(2):
                            last=nxt.copy()
                            fee=41+PRICE[m]
                            if b>=0:
                                last[MODES[b]]=table["last"][i,a,j,b,u]
                                fee+=PRICE[MODES[b]]-1
                            row.append(score(last)-fee/256.)
                        rows.append(row)
                        relaxed[j]=np.maximum(relaxed[j],row)
                    options.append(rows)
                if not choices:
                    continue
                plans=np.array(list(product(*options)))
                count+=len(plans)
                for k in RISK:
                    eta=1.+((8+PRICE[m])/40. if k=="budget" else 0.)
                    value=certainty(certainty(plans,eta=eta)).max()
                    best[k]=max(best[k],value)
        for k,v in best.items():
            out[k].append(v)
        out["future"].append(certainty(relaxed.ravel()))
    expected=envelope(table,menu,paid,force)[0]
    for k in out:
        np.testing.assert_allclose(out[k],expected[k],rtol=0,atol=1.e-14)
    return count


if __name__=="__main__":
    MENUS["small"]=((0,4),True)
    n=0
    for seed in range(6):
        tab=fixture(seed,3)
        n+=brute(tab,"small")
        n+=brute(tab,"small",True)
        n+=brute(tab,"small",force=seed%4)
    print(n,"enumerated feedback policies")
