"""Search for the seven-message upper witness with shared randomization."""
from codebook import *


def improve(V, ids, w, seed, pool, attempts):
    rng=np.random.default_rng(seed)
    score=(V@w)[ids]
    row=np.arange(len(ids))
    k=7
    # Draw from nearly supporting schedules after repricing each path.
    threshold = score.max(axis=1)
    spread = score.std(1)
    free = []
    for beta in (.05,.2,.35,.5,1.,1.5):
        priority = np.maximum(score-(threshold-beta*spread)[:,None],0).sum(0)
        free.extend(np.argpartition(priority,-250)[-250:].tolist())
    # Always include all previous supports and high net-gain columns.
    free.extend(pool)
    free.extend(np.argpartition(score.sum(0),-800)[-800:].tolist())
    candidates=np.unique(free)
    dense=score[:,candidates].T.copy()
    def choose(M):
        if not M:
            return int(dense.sum(1).argmax())
        return int(np.maximum(dense,dense[M].max(0)).sum(1).argmax())
    best=-np.inf
    for a in range(attempts):
        if a==0:
            selected=[]
        elif a<=attempts//2:
            selected=rng.choice(len(candidates),size=1+(a%4),replace=False).tolist()
        else:
            selected=rng.choice(len(candidates),size=k,replace=False).tolist()
        while len(selected)<k:
            selected.append(choose(selected))
        for _ in range(5):
            changed=False
            for j in rng.permutation(k):
                m=choose(selected[:j]+selected[j+1:])
                if m!=selected[j]:
                    selected[j]=m
                    changed=True
            if not changed:
                break
        value=dense[selected].max(0).sum()
        if value > best:
            best=value
            columns=candidates[selected].tolist()
    full=score.T.copy()
    for _ in range(4):
        changed=False
        for i in rng.permutation(k):
            m=int(np.maximum(full,full[columns[:i]+columns[i+1:]].max(0)).sum(1).argmax())
            if m!=columns[i]:
                columns[i]=m
                changed=True
        if not changed:
            break
    out=np.array(columns)[full[columns].argmax(0)]
    return out.tolist(), V[ids[row,out]].mean(0)


def main():
    from scipy.optimize import linprog
    data = np.load("v10_inputs.npz")
    T=payoffs(data)
    W=np.load("workers.npz")["workers"]
    kind="all_controls"
    raw,ids=compact(T,W,kind)
    V=raw/DELTA
    case=next(c for c in json.loads(Path("channels.json").read_text()) if c["kind"]==kind)
    w=np.array(case["dual"])/Q
    d=len(w)
    pool=set()
    rewards=[]
    codes=[]
    step=0
    for round_id in range(100):
        if round_id<15:
            m,x=dictionary(V,ids,w,7)
        else:
            m,x=improve(V,ids,w,step,list(pool),10 if round_id<=30 else 32)
        if m not in codes:
            codes.append(m)
            rewards.append(x)
            pool.update(m)
        r=linprog([0.]*d+[1.],A_ub=np.column_stack([rewards,-np.ones(len(rewards))]),
                  b_ub=np.zeros(len(rewards)),A_eq=[[1.]*d+[0.]],b_eq=[1.],
                  bounds=[(0.,1.)]*d+[(None,None)],method="highs")
        print(round_id,len(codes),r.fun,float(x@w),flush=True)
        if r.fun>1.e-6:
            g=np.rint(-r.ineqlin.marginals*Q).astype(np.int64)
            g[g.argmax()]+=Q-g.sum()
            mass=[(int(a),j) for a,j in zip(g,codes,strict=True) if a>0]
            value=verify_dictionary(T,W,kind,mass)
            print(value,flush=True)
            Path("seven.json").write_text(json.dumps(dict(kind=kind,mass=mass,**value),indent=2)+"\n")
            return
        step+=1
        w=r.x[:d]
        if round_id>55:
            w=w*np.exp(np.random.default_rng(step).normal(scale=.08,size=d))
            w=w/w.sum()


if __name__=="__main__":
    main()
