"""Small synthetic validation. No access to analytical teacher or formal fixtures."""
import json,sys,math,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import learn as L
import clock_student as st
from clock_student import check
SEED=930071903147213
DIRECTION=930071903147219
PRE='1b531e1f0af0c0c90ed5f220fc47a90580d209fd0673f303699385fcea2c1ddd'


def signed(x):
    return np.where(x>0,1,-1).astype('i1')


def cells_check(cells,x,ready):
    n=0
    worst=0.
    unequal=0
    for i,row in enumerate(x[:4]):
        for k,cell in enumerate(cells):
            state=None
            for j,val in enumerate([*row,0]):
                inp=np.zeros(32)
                inp[0]=val
                out,state,_=cell.step(inp,state,elapsed=1.)
                err=abs((out[9]-out[8])-ready['hist'][i,j,k])
                worst=max(worst,float(err))
                unequal+=int(err!=0)
                n+=1
    check(worst<=1.e-12,'cell mismatch')
    return dict(steps=n,unequal=unequal,max_abs=worst)


def forward(x,probe=None):
    bank,heads=st.weights()
    h=st.renewal(bank,x,'H')
    e=st.renewal(bank,x,'E')
    v=L.fast.vectors(x,bayes=False,history=True)
    for a,b in ((v['trace'],h['hist'][:,:,:2]),(v['wh'],h['gate']),(v['we'],e['gate']),
                (v['hcsn_mix'],h['old']),(v['ewma_mix'],e['old'])):
        check(np.array_equal(a,b),'frozen mismatch')
    def raw(name):
        data=h if name in ('H','P') else e if name in ('Q','E') else None
        z,old=st.design(bank,x,name,provided=data)
        return np.sum(z*np.asarray(heads[name]['w'],dtype='<f4').astype(float),axis=1)
    H,E=h['old'],e['old']
    dh,de=signed(H),signed(E)
    P0,Q0,S=raw('P'),raw('Q'),raw('S')
    # Use Python float64 guards explicitly, even under NumPy scalar promotion changes.
    P=P0+.075*dh
    Q=Q0+.075*de
    check(np.array_equal(P,st.predict(x)))
    check(np.array_equal(Q,st.predict(x,arm='Q',guard=.075)))
    ma=x.sum(1)
    z=dh*ma/np.sqrt(x.shape[1])
    result=dict(H_old=H,E_old=E,P=P,P0=P0,Q075=Q,Q025=Q0+.25*de,Q0=Q0,QH=Q0+.075*dh,
                H075=raw('H')+.075*dh,E075=raw('E')+.075*de,S=S,SH=S+.075*dh,majority=ma,
                P_static=np.where(z>0,H,P),P_z25=np.where(z>2.5,H,P))
    checks={}
    if probe:
        checks=cells_check(probe,x,h)
        check(np.array_equal(st.predict(x[::-1]),P[::-1]))
        for name,arm,guard in [('P0','P',0.),('Q025','Q',None),('Q0','Q',0.),
                               ('H075','H',.075),('E075','E',.075),('S','S',None)]:
            check(np.array_equal(st.predict(x,arm=arm,guard=guard),result[name]))
    neg=st.predict(-x)
    check(np.isfinite(neg).all() and all(np.isfinite(a).all()for a in result.values()))
    return {k:signed(a) for k,a in result.items()},checks,int(np.sum(signed(P)==signed(neg))),float(np.max(abs(P+neg)))


def compare(a,b):
    n=len(a)
    r=int((a & ~b).sum())
    l=int((~a & b).sum())
    base=int(b.sum())
    return dict(repair=r,loss=l,net=(r-l)/n,all_loss=l/n,loss_among_old_correct=l/base if base else None)


def group(ix,answers,y,mask):
    n=int(mask.sum())
    check(n>0)
    c={name:a[mask]==y[mask] for name,a in answers.items()}
    counts={name:int(a.sum())for name,a in c.items()}
    pairs={'P/Q075','P/QH','P/Q025','P/P0','P0/Q0','P/H075','P/SH','P/S','Q075/E_old','Q025/E_old','E075/E_old'}
    pairs.update(k+'/H_old'for k in c if k!='H_old')
    return dict(n=n,hits=counts,
                pairs={name:compare(*(c[k]for k in name.split('/'))) for name in sorted(pairs)})


def single(panel,cells):
    fixed=panel if panel in (0,1)else None
    s=SEED if fixed is None else 930071903147233+fixed
    d=DIRECTION if fixed is None else 930071903147239+fixed
    rng=np.random.Generator(np.random.PCG64(s))
    flip=np.random.Generator(np.random.PCG64(d))
    sets=[]
    seen={}
    conflict=0
    err=0.
    for j in range(16 if fixed is None else 4):
        ix,x,length,y=L.draw.draw(rng,1024,fixed=fixed)
        sign=2*flip.integers(2,size=len(ix),dtype='i1')-1
        for t in (32,96):
            mask=length==t
            if not mask.any():continue
            inp=x[mask,:t]*sign[mask,None]
            a,chk,c,w=forward(inp,cells if fixed is None and j==0 else None)
            if chk:seen[str(t)]=chk
            conflict+=c
            err=max(w,err)
            sets.append((ix[mask],length[mask],y[mask]*sign[mask],a))
    ix,l,y=[np.concatenate([piece[k]for piece in sets])for k in (0,1,2)]
    answers={name:np.concatenate([piece[3][name]for piece in sets])for name in sets[0][3]}
    total=group(ix,answers,y,ix>=0)
    data=dict(seed=s,orientation=d,total=total,stem=seen,antipodal_violations=conflict,max_odd_abs=err)
    if fixed is None:
        data['time']={str(k):group(ix,answers,y,l==k)for k in (32,96)}
        data['world']={str(k):group(ix,answers,y,ix==k)for k in range(24)}
    return data


def validate(src):
    pre=(ROOT/'PLAN_ZH.md').read_bytes()
    check(L.sha(pre)==PRE,'plan')
    for f in ('clock_student.py','clock_weights.json','learn.py','dev2_sweep.json','inputs.json'):
        check(L.sha((ROOT/f).read_bytes())in pre.decode('utf8'),f)
    L.setup(src)
    worlds=L.draw.scenarios()
    for k,t in enumerate((32,96)):
        w=worlds[k]
        check(w['n']==t and w['p']==.65 and w['hazard']==0 and w['kind']=='stationary')
    cells,bank=L.build()
    record=json.loads((ROOT/'clock_weights.json').read_bytes())
    check(record['identities']==[cell.identity for cell in cells])
    check(np.array_equal(bank,st.weights()[0]))
    for bad in (np.ones((1,32),dtype='?'),np.zeros((3,32)),np.ones((1,33)),np.full((2,96),np.nan),np.ones(32)):
        try:st.predict(bad)
        except ValueError:pass
        else:raise ValueError('invalid accepted')
    result=dict(pre=PRE,worlds=worlds,malformed_rejected=5,bank_exact=True)
    for name,panel in (('mixed',None),('static32',0),('static96',1)):
        result[name]=single(panel,cells)
        q=result[name]['total']
        print(name,q['n'],q['hits'],q['pairs']['P/H_old'],flush=True)
    check('clock_bayes'not in sys.modules,'teacher')
    return result


if __name__=='__main__':
    value=validate(Path(sys.argv[1]).resolve())
    if '--check'in sys.argv:
        check(value==json.loads((ROOT/'validation.json').read_bytes()),'replay drift')
        print('replay matched')
    else:L.save('validation.json',value)
