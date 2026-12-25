"""The predeclared ten contrasts, independent realized-clock evaluator and cluster statistics."""
from math import comb
from types import SimpleNamespace
import numpy as np

from lombard_source import check


LABELS = ("D_same","D_matched","D_static","D_all","D_balanced","D_always","B_A","D_C","D_B","interaction")
STRATA = ("plain_front","plain_side","lombard_front","lombard_side")
MODELS = ("A","B","C","D","same","matched","static","all","balanced","always")
CELLS = np.arange(24).reshape(3,2,2,2)
D = CELLS[:,1,1,1]
MATCH = dict(A=CELLS[:,0,1,0], B=CELLS[:,0,1,1], C=CELLS[:,1,1,0], D=D,
             same=D,matched=D,static=D,all=CELLS[:,1,0,1],balanced=CELLS[:,1,0,1],
             always=np.arange(27,36,4))


def shift(z):
    a,b,c,d,x,y,s,u,m,h = np.moveaxis(z,-1,0)
    return np.stack([d-x,d-y,d-s,d-u,d-m,d-h,b-a,d-c,d-b,(d-c)-(b-a)],axis=-1)


def u(x,b):
    return x-b*(np.hypot(x-.6,.35)-.35)


def inv(x,b):
    z = x-.6-b*.35
    return .6+(z+b*np.hypot(z,.35*np.sqrt(1.-b*b)))/(1.-b*b)


def panel_mean(v,g):
    # A scalar weighted mean over identical public histories, expanded back to rows.
    return (np.bincount(g,weights=v)/np.maximum(1,np.bincount(g)))[g]


def scalar(signal, y, fees, rules, m, menu, indices):
    """Price realized delivery under the actual information retained by each route."""
    g = [v[indices] for v in signal.g]
    f = [v[indices] for v in signal.r]
    b = (.15+.60*signal.bit[indices]).T
    results = []
    for fee,decision in zip(fees,rules,strict=True):
        take,pass_on = decision[menu]
        paid = take[m,g[2]]
        used = paid & pass_on[m,f[2]]
        q = y[used.astype(int),m,indices].copy()
        q[:,2:] -= (fee/256.)*paid[:,None]
        # At t=3 a suppressed purchased observation still belongs to the history.
        last = np.where(paid,f[3]+1+int(max(g[3])),g[3])
        child = inv(panel_mean(u(q[:,3],b[3]),last),b[3])
        for t in (2,1,0):
            v = (u(q[:,t],b[t])+(3.-t)*u(child,b[t]))/(4.-t)
            child = inv(panel_mean(v,g[t]),b[t])
        results.append(float(u(child,.45).mean()))
    return float(inv(np.mean(results),.45))


def independent(a, fees, idx):
    s, y, b, p, _, _, _, on, off, others, _ = a
    results = []
    for k in MODELS:
        model = p if k in ("balanced","always") else b if k in ("same","matched") else y
        policy = others if model is p else off if k == "matched" else on
        menu = "static" if k=="static" else "optional"
        results.append([scalar(s,model,fees,policy,j,menu,idx) for j in MATCH[k]])
    return np.asarray(results)


def compact(a,idx):
    """Remove zero-weight rows. Keep the original policies, with no refit."""
    s,y,b,p,e,c,d,on,off,others,missing = a
    def subset(x):
        z = [np.unique(v[idx],return_inverse=True) for v in x]
        return [pair[1] for pair in z], z[2][0]
    g,coarse = subset(s.g)
    f,paid = subset(s.r)
    signals = SimpleNamespace(g=g,r=f,bit=s.bit[idx])
    def select(rules):
        return [{k:(x[:,coarse],z[:,paid]) for k,(x,z) in row.items()} for row in rules]
    return (signals,y[:,:,idx],b[:,:,idx],p[:,:,idx],e[:,:,idx],c[:,idx],d[:,idx],
            select(on),select(off),select(others),missing)


def paired_results(a, idx):
    from late_eval import values, PRICES
    v = values(compact(a,idx),np.full(len(idx),1./len(idx)))
    table = []
    for k in MODELS:
        z = "previous" if k in ("balanced","always") else k if k in ("same","matched","static") else "optional"
        table.append(v[z][MATCH[k]])
    actual = np.asarray(table)
    second = independent(a,PRICES,idx)
    gap = float(abs(actual-second).max())
    check(gap < 2.e-12,"independent realized-clock utility")
    return actual, gap


def sign(n,k):
    return min(1., 2.*sum(comb(n,j) for j in range(min(k,n-k)+1))/2**n)


def holm(p):
    order = sorted(range(len(p)),key=lambda j:p[j])
    adj = [0.]*len(p)
    prev = 0.
    for i,j in enumerate(order):
        prev = min(1.,max(prev,(len(p)-i)*p[j]))
        adj[j] = prev
    return adj


def statistics(data):
    check(data.shape==(26,4,10,3) and np.isfinite(data).all(),"cluster table")
    means = data.mean(3)
    effects = shift(means)
    overall = effects.mean(1)
    gain = overall.mean(0)
    cells = effects.mean(0)
    rows = []
    for j in range(10):
        v = overall[:,j]
        win,loss = int(sum(v>1.e-12)), int(sum(v< -1.e-12))
        rows.append(dict(label=LABELS[j],effect=float(gain[j]),wins=win,losses=loss,ties=26-win-loss,
                         p=sign(win+loss,win),worst=float(v.min()),best=float(v.max()),
                         by_view=cells[:,j].tolist(),by_seed=shift(data.mean((0,1)).T)[:,j].tolist()))
    for row,adjusted in zip(rows,holm([r["p"] for r in rows])):
        row["holm"] = adjusted
    go = all(r["effect"]>0 and r["holm"]<=.05 for r in rows[:6]) and np.min(cells[:,:2])>=0
    return dict(rows=rows, strata=STRATA, labels=MODELS, means=means.mean((0,1)).tolist(),
                stratum_means=means.mean(0).tolist(), eligible=bool(go))
