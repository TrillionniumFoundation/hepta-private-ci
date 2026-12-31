"""Development-only analytical projection of exact posterior means onto the clock feature span."""
from pathlib import Path
import sys,os,json,time,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import clock_student as st
from clock_student import check
ARMS=('S','H','E','P','Q')
FIT_SEED=530031220916703
SELECT_SEED=530031220916823
REG=(.000001,.00001,.00003,.0001,.0003,.003)
GUARD=(0.,.025,.05,.075,.10,.125,.15,.175,.20,.25,.30,.35)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def save(n,o):
    b=(json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with (ROOT/n).open('xb')as f:
        f.write(b)
    print(n,len(b),sha(b),flush=True)


def setup(src,teacher=None):
    global fast,draw,stem,cb
    pins=json.loads((ROOT/'inputs.json').read_text('utf8'))
    for n,expected in pins.items():
        check(sha((src/n).read_bytes())==expected,n)
    sys.path[:0]=[str(src/'clock33sweep1'),str(src)]
    import clock_draw as draw,clock_fast as fast
    from hcsn.leased_stem_20261230 import model as stem
    if teacher is not None:
        check(sha((teacher/'clock_bayes.py').read_bytes())=='b45606ce8c3424bf140b767bdd584403b5d03fa8f1e8d5d1752d7ce1a47ba96d')
        sys.path.insert(0,str(teacher))
        import clock_bayes as cb


def build():
    cells=list(fast.load_cells().values())
    parent=cells[0]
    for dt in st.DURATIONS[2:]:
        p=(dt-.02)/.98
        params=dict(parent.core)
        params['blocks.0.time.bias']=np.full(4,np.log(p/(1-p)),dtype='<f4')
        cells.append(stem.Stem(parent.config,params,parent.readout,parent.rates,parent.memory_weights,
                                parent=parent.identity,contract=parent.contract,exact_receipt=False))
    bank=[]
    for cell in cells:
        c=cell.config
        z=[]
        for val in (-1.,0.,1.):
            x=np.zeros(32)
            x[0]=val
            w=cell.core
            h=w['input_projection.weight']@x+w['input_projection.bias']
            u=h/np.sqrt(np.mean(h*h)+c.rms_eps)
            seq=stem.affine_coefficients(w['blocks.0.drive.weight']@u,w['blocks.0.time.bias'].astype(float),c.dt_min,c.dt_max)
            z.append(np.stack([seq[key][:2]for key in ('db','g','rb','da','ra')]))
        bank.append(np.stack(z))
    bank=np.stack(bank,axis=1)
    check(np.array_equal(bank[:,:2],fast.table()[:,:,:,:2]))
    return cells,bank


def dataset(seed,batches=64):
    # Deliberately ignore the generator's world index and latent target.
    rng=np.random.Generator(np.random.PCG64(seed))
    for _ in range(batches):
        _,x,n,_=draw.draw(rng,1024)
        for m in (32,96):
            rows=x[n==m,:m]
            teacher=2*cb.predict(rows)-1
            yield rows,teacher


def statistics(bank,batches):
    moments={}
    total=0
    for x,y in dataset(FIT_SEED,batches):
        total+=len(x)
        for arm in ARMS:
            z,old=st.design(bank,x,arm)
            if arm not in moments:
                moments[arm]=[np.zeros((z.shape[1],z.shape[1])),np.zeros(z.shape[1])]
            moments[arm][0]+=z.T@z
            moments[arm][1]+=z.T@y
    return {arm:[g/total,b/total] for arm,(g,b) in moments.items()}


def solve(g,b,reg):
    rms=np.sqrt(np.maximum(1.e-16,np.diag(g)))
    A=g/rms[:,None]/rms[None,:]
    A.flat[::len(A)+1]+=reg
    return (np.linalg.solve(A,b/rms)/rms).astype('<f4')


def expected(old,s,y):
    olddir=np.where(old>0,1.,-1.)
    direction=np.where(s>0,1.,-1.)
    repair=(direction!=olddir)*(1-olddir*y)*.5
    loss=(direction!=olddir)*(1+olddir*y)*.5
    net=repair-loss
    return dict(n=len(y),risk=float((1.-direction*y).mean()/2),oldrisk=float((1.-olddir*y).mean()/2),
                net=float(net.mean()),old_loss=float(loss.mean()),repair=float(repair.mean()),
                changed=int(np.sum(olddir!=direction)))


def candidates(bank,mom,batches):
    ws={arm:[solve(*mom[arm],r)for r in REG]for arm in ARMS}
    parts={k:[]for k in ARMS}
    for x,y in dataset(SELECT_SEED,batches):
        prev=None
        for arm in ('H','E','P','Q','S'):
            z,old=st.design(bank,x,arm)
            if arm=='H':
                prev=old
            if arm=='S':
                old=prev
            raw=np.stack([np.sum(z*w.astype(float),axis=1) for w in ws[arm]])
            parts[arm].append((old,raw,y))
    heads={}
    details={}
    for k in ARMS:
        old=np.concatenate([v[0]for v in parts[k]])
        raw=np.concatenate([v[1]for v in parts[k]],axis=1)
        target=np.concatenate([v[2]for v in parts[k]])
        reports=[]
        for idx,reg in enumerate(REG):
            for guard in GUARD if k!='S' else (0.,):
                score=raw[idx]+guard*np.where(old>0,1.,-1.)
                m=expected(old,score,target)
                reports.append(dict(reg=reg,guard=guard,rmse=float(np.mean((raw[idx]-target)**2)**.5),
                                    **m))
        def utility(m):
            return m['net']-2*max(0.,m['old_loss']-.0155)
        pick=max(reports,key=utility)
        heads[k]=dict(w=ws[k][REG.index(pick['reg'])].tolist(),guard=pick['guard'])
        details[k]=dict(pick=pick,control=reports[0],width=len(heads[k]['w']),grid=reports)
        print(k,pick,flush=True)
    return heads,details


def train(src,teacher,batches=64,tune=16):
    setup(src,teacher)
    cells,bank=build()
    mom=statistics(bank,batches)
    heads,info=candidates(bank,mom,tune)
    return dict(schema=1,durations=st.DURATIONS,coefficients=bank.tolist(),identities=[c.identity for c in cells],
                time_bias=[c.core['blocks.0.time.bias'].tolist()for c in cells],readouts=heads),info
