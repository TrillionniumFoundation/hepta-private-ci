"""Construct small, finite hindsight codebooks. No access to new labels."""
from channels import *


def dictionary(V,ids,w,k):
    # Greedy search followed by coordinate exchange. This affects only the lower witness.
    A=(V@w)[ids].T.copy()
    n = A.shape[1]
    columns=[]
    row=np.arange(n)
    def choose(other):
        if not other:
            return int(A.sum(1).argmax())
        incumbent=A[other].max(0)
        return int(np.maximum(A,incumbent).sum(1).argmax())
    for _ in range(k):
        columns.append(choose(columns))
    for _ in range(4):
        changed=False
        for j in range(k):
            cand=choose(columns[:j]+columns[j+1:])
            if cand!=columns[j] and (np.maximum(A[cand],A[columns].max(0)).sum()>A[columns].max(0).sum()+1e-9 or
                    A[columns[:j]+columns[j+1:]+[cand]].max(0).sum()>A[columns].max(0).sum()+1.e-9):
                changed=True
                columns[j]=cand
        if not changed:
            break
    selected = np.array(columns)[A[columns].argmax(0)]
    return selected.tolist(), V[ids[row,selected]].mean(0)


def learn(raw,ids,k,init):
    from scipy.optimize import linprog
    d=len(init)
    V=raw/DELTA
    w=np.array(init)/Q
    rewards=[]
    codes=[]
    for step in range(85):
        m,x=dictionary(V,ids,w,k)
        if m in codes:
            return None
        codes.append(m)
        rewards.append(x)
        r=linprog([0.]*d+[1.],A_ub=np.column_stack([rewards,-np.ones(len(rewards))]),
                  b_ub=np.zeros(len(rewards)),A_eq=[[1.]*d+[0.]],b_eq=[1.],
                  bounds=[(0.,1.)]*d+[(None,None)],method="highs")
        assert r.success
        if step%10==0:
            print(step,r.fun,flush=True)
        if r.fun>1.e-5:
            mass=np.rint(-r.ineqlin.marginals*Q).astype(np.int64)
            mass[mass.argmax()]+=Q-mass.sum()
            return [(int(a),j) for a,j in zip(mass,codes,strict=True) if a>0]
        w=r.x[:d]
    return None


def verify_dictionary(table,workers,kind,mass):
    assert sum(a for a,c in mass)==Q and all(a>0 for a,c in mass)
    k=0
    totals=None
    for a,c in mass:
        assert len(c)==64 and min(c)>=0 and max(c)<=65535
        k=max(k,len(set(c)))
        u = values(table,workers[np.arange(64),c])
        vectors=[u-values(table,workers[:,0])]
        if kind=="all_controls":
            vectors += [u-values(table,workers[:,b]) for b in (ONLY_TOP,ONLY_JUDGE)]
        if kind=="paired_controls":
            vectors += [u-values(table,workers[np.arange(64),np.array(c)&b]) for b in (ONLY_TOP,ONLY_JUDGE)]
        z = np.column_stack(vectors).sum(axis=0).astype(object)*a
        totals=z if totals is None else z+totals
    # Exact conservative bound subtracted before converting to float.
    lower = int(totals.min())-Q*64
    assert lower>DELTA*Q*64
    return dict(symbols=k,lower_numerator=lower,denominator=64*SCALE*Q,
                minimum=lower/(64*SCALE*Q))


def main():
    data = np.load("v10_inputs.npz")
    table=payoffs(data)
    workers = np.load("workers.npz")["workers"]
    out=[]
    for case in json.loads(Path("channels.json").read_text()):
        kind = case["kind"]
        raw,ids=compact(table,workers,kind)
        for k in range(case["required"],case["required"]+4):
            print(kind,k,flush=True)
            mass=learn(raw,ids,k,case["dual"])
            if mass is not None:
                value=verify_dictionary(table,workers,kind,mass)
                print(value,flush=True)
                out.append(dict(kind=kind,mass=mass,**value))
                Path("codebooks.json").write_text(json.dumps(out,indent=2)+"\n")
                break


if __name__=="__main__":
    main()
