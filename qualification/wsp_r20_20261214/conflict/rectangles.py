"""Post-hoc offset cells. Never used by the locked forward or for live selection."""
from pathlib import Path
import sys, os, json
from itertools import product
for variable in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[variable]='1'
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'neuron'), str(ROOT/'chronology')]
import freeze_next as fr
from joint_credit import np, check, G, FEES, LAGS, GRID, inputs, totals
from bi5_r13 import build

CLOCKS='YWXZA'
STAGES=['N','F','C']


def load(archive, ticks):
    file = archive/'control'/'sample.npz' if archive.is_dir() else archive
    model = fr.source(file)
    new, audit = build(ticks, '2026-12-14')
    original = json.loads((ROOT/'chronology'/'dec14.json').read_text())
    check(audit['panels'] == original['data'] and audit['hours'] == original['hours'])
    _, old, _ = inputs(file)
    p = {'N'+k:fr.unpack(a) for k,a in new.items()}
    for k in CLOCKS:
        p['F'+k] = old['F' if k=='Y' else k+'_F']
        if k!='A':
            p['C'+k] = old['C'] if k=='Y' else old[k+'_all'].sub(np.unique(old['C'].dates))
    return model,p,original


def observe(x, model):
    tab = fr.evaluate_features(x,model).reshape(-1,4,258,2)
    live = np.zeros(len(x.time),bool)
    live[x.idx] = True
    live = live.reshape(-1,4)
    premium = x.pay[:,LAGS,0].reshape(-1,4,12)
    cost = x.pay[:,LAGS,1].reshape(-1,4,12)
    return tab, live, premium, cost


def tables(ob, sign_a, sign_b, credit=True):
    tab,live,premium,cost=ob
    z = tab[:,:,128,1]
    first = np.sign(z).astype('i1')*np.broadcast_to(sign_a,z.shape)
    v = np.where(live & (z!=0), tab[:,:,128,0]+abs(z), -np.inf)
    first_cash = first[:,:,None]*premium-cost-FEES
    score = np.full((*z.shape,4,12), -np.inf)
    side = np.zeros(score.shape, np.int8)
    for h,i in zip(*np.where(live)):
        for j in range(i+1,4):
            if not live[h,j]:
                continue
            cash = first_cash[h,i]
            a = np.nan_to_num(cash) if credit else np.zeros(12)
            q = np.where(a>=0,4-a,-4-a) / G**(j-i)
            coef = np.array([np.where(a>=0,np.interp(q,GRID,c[:129]),np.interp(q,GRID,c[129:]))
                            for c in tab[h,j].T])
            score[h,i,j] = np.where(np.isfinite(cash) & (coef[1]!=0),coef[0]+abs(coef[1]),-np.inf)
            side[h,i,j] = np.sign(coef[1])*np.broadcast_to(sign_b,z.shape)[h,j]
    return v,first,first_cash,score,side,premium,cost


def boundary(v):
    ordered = np.unique(-v[np.isfinite(v)])
    cuts = np.r_[-np.inf,ordered,np.inf]
    # Region j is (cuts[j], cuts[j+1]]. Floor equality waits.
    representatives = np.r_[ordered, np.nextafter(ordered[-1],np.inf)] if len(ordered) else np.array([0.])
    return cuts, representatives


def first_history(book,b2):
    v,first,paid,scores,sides,premium,cost = book
    # Select earliest executable action. Dummy index 4 stands for no execution.
    h = np.arange(len(v))
    ran = v > -b2
    i = np.where(ran.any(1), ran.argmax(1), 4)
    idx = np.minimum(3,i)
    later = np.arange(4)[None,:] > i[:,None]
    potential = np.where(later[:,:,None],scores[h,idx],-np.inf)
    second = sides[h,idx]
    cash = np.where(i[:,None]<4, paid[h,idx],0.)
    direction = np.where(i<4,first[h,idx],0)
    return i, direction, cash, potential, second, premium,cost


def rows(history,b1):
    i, direction, cash, potential, second, premium,cost = history
    n = len(i)
    h = np.arange(n)[:,None]
    lag = np.arange(12)[None,:]
    # Build per-(hour,scenario) payoff table for every second slot plus waiting.
    p = second*premium-cost-FEES
    p = np.concatenate([p,np.zeros((n,1,12))],axis=1)
    c = np.nansum(np.where(np.isfinite(cash),cash,0.),axis=0)
    holes = (~np.isfinite(cash)).sum(0)
    factor = (G**(np.arange(5)[None,:]-i[:,None]))[:,:,None]
    lower = np.nan_to_num((cash[:,None,:]+factor*np.nan_to_num(p.clip(-4,4),nan=-4.)).clip(-4,4),nan=-4.)
    lower *= (G**i)[:,None,None]
    stop = np.full((len(b1),n,12),4,'i1')
    for j in (3,2,1,0):
        stop = np.where(potential[None,:,j,:] > -b1[:,None,None],j,stop)
    selected = p[h,stop,lag]
    money = c+np.nansum(selected,axis=1)
    utility = lower[h,stop,lag].sum(1)
    missing = holes+(~np.isfinite(selected)).sum(1)
    return np.stack((money,utility,missing),axis=-1),stop


def all_tapes(history,stop):
    i,d,_,_,second,_,_=history
    a=np.zeros((len(stop),len(i),4,12),'i1')
    for j in range(4):
        a[:,:,j] = np.where((i==j)[:,None],d[:,None],np.where(stop==j,second[:,j],0))
    return a


def tape(history,stop):
    return all_tapes(history,stop[None])[0]


def cells(book, verify=None):
    edge, two = boundary(book[0])
    count = good = maximum = 0
    rects=[]
    margin=0.
    for j,b in enumerate(two):
        hist=first_history(book,b)
        side, one=boundary(hist[3])
        v,moves=rows(hist,one)
        count+=len(one)
        ok=(v[:,:,2]==0)&(v[:,:,0]>0)&(v[:,:,1]>0)
        if verify is not None:
            actions=all_tapes(hist,moves)
            reference=totals(verify,actions).sum(1)[:,:,[0,1,3]]
            check(np.allclose(reference,v,rtol=0.,atol=1.e-10),'cash replay')
            check(np.array_equal(ok,(reference[:,:,2]==0)&(reference[:,:,0]>0)&(reference[:,:,1]>0)),
                  'ambiguous status')
        passing=ok.all(1)
        good+=int(passing.sum())
        maximum=max(maximum,int(ok.sum(1).max()))
        if passing.any():
            values=v[passing,:,:2].min((1,2))
            check(values.min()>1.e-10,'ambiguous margin')
            margin=max(margin,float(values.max()))
        # Join consecutive successful intervals within the same first-slot cell.
        changes=np.diff(np.r_[False,passing,False].astype(int))
        for l,r in zip(np.flatnonzero(changes==1),np.flatnonzero(changes==-1)):
            rects.append((edge[j],edge[j+1],side[l],side[r]))
    return rects,dict(cells=count,complete_positive=good,max_passes=maximum,
                      best_minimum_both=max(0.,margin),rectangles=len(rects))


def run(archive,ticks):
    model,p,obs=load(archive,ticks)
    for name,x in p.items():
        z=observe(x,model)
        print(name,end=' ',flush=True)
        for a,b in ((-1,-1),(1,1),(-1,1),(1,-1)):
            book=tables(z,a,b)
            rect,info=cells(book,x if name[0]=='N' else None)
            print((info['max_passes'],info['complete_positive'],len(rect)),end=' ',flush=True)
        print(flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
