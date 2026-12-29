"""Post-hoc paired comparisons on sealed panels. No fit to held-out values."""
import argparse
from collections import Counter, deque
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_covariance_20261229'
sys.path.insert(0,str(HERE.parent/'learn_pm_20261229'))
from pm_score import readback
from bike import check, np, solution, Q, SCALE, row, centered, clamp, transform
from assess import unpack
from evaluate import material
from issue import streams

PLAN='7a20ac60b3515072b10bee1fd39410407f3ef39cf2d10c9e942573c95405b4a6'
PINS={
    'ett':('ea196a3794fcb64078b52209e864202dd308455c82a0fc13e6360f11affe4ba2',
           '8ad8edca49264672752fd9e4a731356e01324d1ce53e01e1f1b0e6dc29941f8f'),
    'bike':('3103bbdabe8c267f66520f8be78f8484340cd434859c62d3b2e37774aeddf87f',
            'e382cb7d845d84a236cbf76640b170c6f429b31bd1fee84323a29379befea763'),
    'pm':('f9ed874613bbd3b23e8a1b903bbe49ecccdbce0e4f1d2a4fdf1da5a0875137d0',
          '5edfdf4adcec067667eb71431c10719e21fca4f9c8e6b65814fd5218c3011dbf')}
FILES={'ett':['ETTh1.csv','ETTh2.csv'],'bike':['hour.csv','lf.csv'],
       'pm':['source_a.csv','source_b.csv']}
CONTROLS=('equal','frozen','misroute','opposite','hedge','fast','diag')
EPS=1e-10


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def opened(root,key):
    with TemporaryDirectory() as folder:
        location=Path(folder)
        dirs=[]
        for name,files in [(key,FILES[key]),(key+'01',['sealed.bin'])]:
            source=root/name
            if all((source/f).is_file() for f in files):
                dirs.append(source)
                continue
            stage=location/name
            stage.mkdir()
            for f in files:
                path=source/f
                if path.is_file():
                    (stage/f).symlink_to(path.resolve())
                else:
                    with gzip.open(str(path)+'.gz','rb') as src,(stage/f).open('wb') as dst:
                        shutil.copyfileobj(src,dst)
            dirs.append(stage)
        yield dirs


def source(root,key):
    archive=OUT.parent/f'hcsn_learn_{key}_20261229'
    receipt=archive/'ISSUED.json'
    result=archive/'RESULT.json'
    check((digest(receipt),digest(result))==PINS[key],'archive')
    info=json.loads(receipt.read_bytes())
    w=alt=None
    with opened(root,key) as (inputs,private):
        if key=='ett':
            z,_,y,p=material(inputs,private,info)
            # The latest row is t-1. A 24-step prediction minus two days uses t-25.
            times=672+25*np.arange(len(z))
            raw=np.asarray(seasonal(streams(inputs),times))
            alt=clamp(transform(raw,z[:,:,2,:,0],z[:,:,2,:,1]))
        elif key=='bike':
            _,z,_,y,p=unpack(inputs,private,receipt)
        else:
            _,z,_,mask,y,p=readback(inputs,private,receipt)
    if key!='pm':mask=np.ones_like(y,dtype=bool)
    if key!='ett':w=z[...,12:24].reshape(len(z),-1,12)
    actual=clamp(transform(z[...,2:12],z[...,0:1],z[...,1:2]))
    check(np.array_equal(actual,p[...,:10]),'base')
    return (info,json.loads(result.read_bytes()),w,alt,
            p.reshape(len(y),-1,p.shape[-1]),y.reshape(len(y),-1),mask.reshape(len(y),-1))


def seasonal(pair,times):
    return [[[float(s) for s in rows[t-25].split(b',')[1:]] for rows in pair] for t in times]


def distribution(x):
    a=np.exp(x-np.max(x,axis=-1,keepdims=True))
    return a/np.sum(a,axis=-1,keepdims=True)


def dot(a,b):
    return np.sum(a*b,axis=-1)


def pair(a):
    return a[...,None]*a[...,None,:]


def certificate(g,w):
    # Necessary and sufficient first-order conditions on a simplex for a PSD matrix.
    check(np.all(np.isfinite(w)) and np.min(w)>=0.,'nonnegative')
    rho=dot(w,g)[:,None]
    reduced=g-rho
    err=max(float(np.max(abs(w.sum(axis=1)-1))),float(-np.min(reduced)),
            float(np.max(abs(reduced[w>0]))))
    check(err<1e-9,'optimality')
    return err


def exact(w,x,masses,signed):
    out=[]
    for v,points in zip(w,x,strict=True):
        m=row(np.maximum(v,2.**-80))[0]
        s=sum(a*b for a,b in zip(m,centered(points),strict=True))
        a,r=divmod(s,Q)
        out.append(a+int(2*r>Q or (2*r==Q and a%2!=0)))
        masses.update(np.array(m,dtype='<u8').tobytes())
    h=np.asarray(out,dtype='<i8')
    signed.update(h.tobytes())
    return .5+h.astype(float)/SCALE


def rerun(x10,y,mask):
    n,d=y.shape
    check(x10.shape==(n,d,10) and mask.shape==(n,d),'shape')
    check(np.min(x10)>=1/16 and np.max(x10)<=15/16,'range')
    K=np.tile(np.eye(12),(d,1,1))
    G=np.tile(4*np.eye(8),(d,1,1))
    rhs=np.zeros((d,8))
    smooth=np.zeros((d,2,4))
    previous=np.zeros(d)
    seen=np.zeros(d,dtype=int)
    fixed=np.zeros((d,12))
    recent=[deque(maxlen=28) for _ in range(d)]
    scores={name:np.empty_like(y) for name in (*CONTROLS,'leader','cov','b','ema')}
    weights=np.empty((n,d,12))
    stats=Counter(exhaustive=0)
    cert=diag_cert=0.
    masses,signed=sha256(),sha256()
    for t,p in enumerate(x10):
        x=np.empty((d,12))
        x[:,:10]=p
        for i,prices in enumerate(recent):
            if not prices:
                x[i,10:]=p[i].mean()
            else:
                costs=np.mean(np.stack(prices),axis=0)
                x[i,10]=p[i,costs.argmin()]
                x[i,11]=dot(p[i],distribution(-32*costs))
        w=np.stack([solution(k,stats) for k in K])
        weights[t]=w
        diag=np.diagonal(K,axis1=1,axis2=2)
        z=1./diag
        z/=z.sum(axis=1,keepdims=True)
        cert=max(cert,certificate((K@w[...,None])[...,0],w))
        diag_cert=max(diag_cert,certificate(diag*z,z))
        fixed[seen<=64]=w[seen<=64]
        opposite=np.maximum(1/6-w,0.)
        opposite/=opposite.sum(axis=1,keepdims=True)
        b=exact(w,x,masses,signed)
        for method,v in [('leader',x[:,10]),('fast',x[:,11]),('equal',x.mean(axis=1)),
                         ('frozen',dot(x,fixed)),('misroute',dot(x,np.roll(w,3,axis=1))),
                         ('opposite',dot(x,opposite)),('hedge',dot(x,distribution(-.5*(diag-1)))),
                         ('cov',dot(x,w)),('diag',dot(x,z)),('b',b)]:
            scores[method][t]=v
        r=np.clip(2*np.column_stack([x[:,0]-.5,x[:,3]-b,x[:,7]-b,previous]),-1,1)
        smooth+=np.array([.5,.125])[:,None]*(r[:,None,:]-smooth)
        m=smooth.reshape(d,8)
        beta=np.linalg.solve(G,rhs[...,None])[...,0]
        beta/=np.maximum(1.,4*abs(beta).sum(axis=1,keepdims=True))
        scores['ema'][t]=clamp(b+dot(m,beta))

        # Update only after the whole concurrent batch has been recorded.
        ok=mask[t]
        e=x[ok]-y[t,ok,None]
        K[ok]+=pair(e)
        G[ok]+=pair(m[ok])
        previous.fill(0.)
        previous[ok]=y[t,ok]-b[ok]
        rhs[ok]+=previous[ok,None]*m[ok]
        for i,v in zip(np.flatnonzero(ok),e,strict=True):recent[i].append(v[:10]**2)
        seen+=ok
    checks=dict(kkt_peak=cert,diagonal_kkt_peak=diag_cert,solver=dict(stats),
                masses=masses.hexdigest(),signed=signed.hexdigest(),settled=seen.tolist(),
                coefficient_vectors=n*d,coordinates=12*n*d)
    return scores,weights,checks

def axes(lanes):
    idx=np.arange(lanes)
    check(lanes in (3,21,42),'number of streams')
    if lanes==42:
        groups={'ETTh1':idx<21,'ETTh2':idx>=21}
    elif lanes==21:
        groups={'weather':idx%7<4,'usage':idx%7>=4}
    else:
        groups={}
    return ((idx//7)%3 if lanes>3 else idx),groups


def summarize(v):
    ix,groups=axes(len(v))
    return dict(mean=float(v.mean()),leads=[float(v[ix==k].mean()) for k in range(3)],
                groups={name:float(v[sub].mean()) for name,sub in groups.items()})


def cells(a,include):
    n=include.sum(axis=0)
    check(np.min(n)>0,'empty stream')
    return np.where(include,a,0.).sum(axis=0)/n


def compare(a,base,y,mask):
    d=a-base
    v=(a-y)**2-(base-y)**2
    q=d*d
    interaction=2*d*(base-y)
    check(np.max(abs(q+interaction-v)[mask])<1e-14,'paired identity')
    stages={}
    seen=mask.cumsum(axis=0)
    for name,include in [('all',mask),('early',mask&(seen<=64)),('late',mask&(seen>64))]:
        u=cells(v,include)
        s=summarize(u)
        wins=int(np.sum(u< -EPS))
        good=max([s['mean'],*s['leads'],*s['groups'].values()])< -EPS and 2*wins>len(u)
        stages[name]=dict(change=s,quadratic=summarize(cells(q,include)),
                          interaction=summarize(cells(interaction,include)),wins=wins)
        if name=='all':stages[name]['consistent']=bool(good)
    return stages


def panel(data,key,replace=False):
    info,result,w0,alt,p,y,mask=data
    x10=p[:,:,:10].copy()
    if replace:
        check(key=='ett' and np.array_equal(p[:,:,0].reshape(-1,2,3,7)[:,:,2],
                                           p[:,:,2].reshape(-1,2,3,7)[:,:,2]),'duplication')
        x10.reshape(-1,2,3,7,10)[:,:,2,:,2]=alt
    scores,w,audit=rerun(x10,y,mask)
    x=scores
    refs={}
    pairs=[('cov',c) for c in CONTROLS]+[('ema','cov')]
    if not replace:
        refs={'leader':'leader','fast':'fast','equal':'equal'}
        extra=['physical','reset']
        if key=='ett':
            refs['hedge']='analytic'
        else:
            refs.update({'hedge':'hedge','cov':'analytic','b':'native','frozen':'frozen',
                         'misroute':'misroute','opposite':'opposite','ema':'old' if key=='pm' else 'smooth'})
            audit['weight_gap']=float(np.max(abs(w-w0)))
            check(audit['weight_gap']<1e-10 and info['digest']['masses']==audit['masses']
                  and info['digest']['native']==audit['signed'],'archived credit')
            extra+=['hidden','reset_same']
            if key=='pm':extra+=['hourly','combined','plain','surrogate']
            else:extra+=['direct','instant']
        for name in extra:
            x[name]=p[...,info['methods'].index(name)]
            refs[name]=name
        gaps={name:float(np.max(abs(x[name]-p[...,info['methods'].index(src)])))
              for name,src in refs.items()}
        check(max(gaps.values())<1e-10,'original predictions')
        audit['prediction_gap']=gaps
        pairs+=[('physical',a) for a in ['ema','cov','reset']]
        if key=='ett':pairs+=[('physical','hedge')]
        else:
            pairs+=[('physical','hidden'),('physical','reset_same'),('hidden','ema')]
            if key=='pm':pairs+=[('physical',c) for c in ['hourly','combined','plain','surrogate']]
            else:pairs+=[('physical','direct'),('ema','instant')]
    tables={}
    for name,v in scores.items():
        risk=cells((v-y)**2,mask)
        tables[name]=dict(cell=risk.tolist(),**summarize(risk))
        if name in refs:
            src=result['scores'][refs[name]]
            archived=np.asarray(src['leads'] if key=='pm' else src['cell']).ravel()
            check(abs(tables[name]['mean']-src['mean'])<EPS and
                  np.max(abs(archived-risk))<EPS,'archived scores')
    compare_all={a+'_minus_'+b:compare(scores[a],scores[b],y,mask) for a,b in pairs}
    if key!='ett':
        for c in CONTROLS[:-1]:
            old=result['analytic_vs_control'][c]
            new=compare_all['cov_minus_'+c]['all']
            check(old['wins']==new['wins'] and old['passed']==new['consistent'],'archived test')
    return dict(audit=audit,fields=info['fields'],leads=info['leads'],original_refs=refs,
                origins=len(y),streams=y.shape[1],valid_counts=mask.sum(axis=0).tolist(),
                scores=tables,paired=compare_all,seasonal_replaced=replace)


def main(root):
    check(digest(OUT/'PLAN.md')==PLAN,'plan')
    cases={}
    for key in PINS:
        data=source(root,key)
        cases[key]=panel(data,key)
        if key=='ett':cases['ett_dedup']=panel(data,key,True)
        print('checked',key,file=sys.stderr,flush=True)
    return dict(plan=PLAN,archives=PINS,post_hoc=True,reran_backbone=False,reran_native=False,
                changes_eligibility=False,panels=cases,code=digest(Path(__file__)),
                sign='positive means higher loss for the first arm')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    print(json.dumps(main(cli.parse_args().root),indent=2,sort_keys=True,allow_nan=False))
