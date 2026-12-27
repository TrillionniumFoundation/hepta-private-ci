"""Only the prior static-guard development worlds. No held-out evaluator."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'e6_static_guard'))
from shared import (np,F,MODEL,BASE,CLEAN,TRAIN,sample,check,first,target,
                 bounds,clock,GAP,CTX,tag,serial,singleton,common,reload_actor,digest,
                 json,Counter,encoded)
from route import early,link,physical
from task import inputs,BASE_WORDS
from library import N
from dataclasses import dataclass
from scipy.optimize import minimize,linprog,OptimizeWarning
import warnings
from math import sqrt

R=.625
DEV=N
assert TRAIN==2012179127 and N==512
assert digest(ROOT/'e6_static_guard'/'bank.json')=='c3acd2ccaf9d3d37ab653f61c0771cdc3e07bb5b22f2dacadcf3607239a1639b'

def record(name,value,mode):
    data=(json.dumps(value,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n').encode()
    assert len(data)<84500
    if mode=='verify':
        assert (HERE/name).read_bytes()==data
    elif mode!='dev':
        with (HERE/name).open('xb') as f:
            f.write(data)
    return tag(value)

def read(key):
    return json.loads((HERE/key).read_text())

@dataclass
class Task:
    key:str
    p:dict
    original:tuple
    tree:tuple
    cut:list
    states:list

def data():
    panel=sample(TRAIN,DEV)
    assert tag(panel)==json.loads((ROOT/'e6_static_guard'/'bank.json').read_text())['panel']
    kept=[]
    tasks=[]
    for label,worlds in panel.items():
        for i,p in enumerate(worlds):
            name=label+str(i)
            nodes=first(p)
            old=target(nodes,())
            cut=early((),nodes,bounds(p,nodes))
            tree=target(nodes,cut)
            if tree==old:
                kept.append(name)
                continue
            assert link(old,tree) is not None
            states,act,directions=check(p,tree)
            act.update({path:4+int(v) for path,v in directions.items()})
            cols=[]
            for h,s in states.items():
                pred=nodes[h][1]
                H=inputs(p,s,pred)
                q=pred['q']
                valid=[i for i,ok in enumerate(CTX.legal(p,s)) if ok]
                values=BASE_WORDS@H
                assert max(abs(values[:3]-q[1:4]))<1.e-11
                assert abs(np.tanh(values[-1]/2)-q[5])<1.e-11
                cols.append((act[h],valid,H,q,float(pred['logit'])))
            tasks.append(Task(name,p,old,tree,cut,cols))
    assert len(tasks)+len(kept)==2*DEV
    return tasks,kept

def system(task,mode):
    # bool "outer" grants freedom of all 196 readout words via a necessary relaxation.
    A=[]
    b=[]
    for label,allowed,H,q,z in task.states:
        basis=np.zeros((6,4))
        basis[1:4,:3]=np.eye(3)
        values=np.array(list(q),dtype=float)
        if mode=='outer':
            # A lower chord for abs(tanh(.5*z)), or one upper tangent in the desired direction.
            if label<=3:
                mx=abs(z)+7*R+1.e-5
                m=np.tanh(mx/2)/mx
                for j,sign in [(4,-1),(5,1)]:
                    basis[j,3]=sign*m
                    values[j]=sign*m*z
            else:
                sign=2*label-9
                v=np.tanh(.5*sign*z)
                # Tangent valid for positive final signed z. Expansion center is nonnegative.
                assert v>=0
                slope=.5*(1.-v*v)
                basis[label,3]=sign*slope
                values[label]=v
        for j in allowed:
            if j==label:
                continue
            if mode=='outer' and label>=4 and j>=4:
                continue
            r=np.outer(basis[label]-basis[j],H).ravel()
            if mode!='outer':
                r=r[:147]
            if mode=='bias':
                r=r[48::49]
            if mode=='shared':
                r=np.array([-r[48::49].sum()])
            A.append(r)
            b.append(values[j]-values[label])
    return np.array(A),np.array(b)

def collect(tasks,mode):
    a,b=zip(*(system(t,mode) for t in tasks),strict=True)
    return np.vstack(a),np.concatenate(b),np.repeat(np.arange(len(b)),[len(row) for row in b])

def lp(A,b):
    n=A.shape[1]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',OptimizeWarning)
        sol=linprog(np.r_[np.zeros(n),1.],A_ub=np.column_stack((-A,-np.ones(len(b)))),b_ub=-b,
                 bounds=[(-R,R)]*n+[(None,None)],method='highs-ds',
                 options=dict(threads=1,primal_feasibility_tolerance=1.e-9,
                              dual_feasibility_tolerance=1.e-9))
    if not sol.success:
        raise RuntimeError(sol.message)
    m=np.maximum(-sol.ineqlin.marginals,0.)
    return sol.x[:-1],m,float(sol.fun)

def solve(A,b,it=1000):
    def objective(v):
        x=v@A
        f=A@x
        return v@(f*.5-b),f-b
    r=minimize(objective,np.zeros(len(b)),jac=True,bounds=[(0.,None)]*len(b),
             method='L-BFGS-B',options=dict(maxiter=it,maxcor=36,maxls=48,
                                ftol=1e-14,gtol=1e-14))
    x=r.x@A
    return x,r.x

def margin(m,A,b):
    return (m@b-R*np.linalg.norm(m@A))/max(m.sum(),1.e-300)

def scalar(t):
    A,b=system(t,'shared')
    low,high=0.,R/sqrt(3)
    for a,y in zip(A[:,0],b+GAP,strict=True):
        if a>0:
            low=max(low,y)
        elif a<0:
            high=min(high,-y)
        elif y>0:
            return 1.,-1.
    return low,high

if __name__=='__main__':
    t0=clock()
    tasks,kept=data()
    print('tasks',len(tasks),len(kept),Counter(t.cut==[()] for t in tasks),flush=True)
    bounds0=[scalar(t) for t in tasks]
    print('scalar',sum(u<=v for u,v in bounds0),max(t[0] for t in bounds0),flush=True)
    for name,group in [('all',tasks),('root',[t for t in tasks if t.cut==[()]]),
                       ('rest',[t for t in tasks if t.cut!=[()]])]:
        for mode in ('Q','outer'):
            A,b,k=collect(group,mode)
            x,m,u=lp(A,b+GAP-1e-8)
            print(name,mode,A.shape,'LP',u,margin(m,A,b+GAP-1e-8),len(set(k[m>1e-15])),flush=True)
            x,v=solve(A,b+GAP*2,500)
            print(name,mode,'norm',np.linalg.norm(x),'deficit',max(b+GAP-A@x),margin(v,A,b+GAP-1e-8),flush=True)
    print('cpu',(clock()-t0)*1e-9)
