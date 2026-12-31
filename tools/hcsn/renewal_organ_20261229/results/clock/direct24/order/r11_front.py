"""Approximate trade-offs for a fifth amendment, never a claim of feasibility."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r10_probe as p
from r10_probe import f,c,np,pilot,need
from r10_load import receipt
from r10_release import ALL,next_table,source
from r10_general import SHIFT
def table(n):
    root,_,v2=f.origin()
    old=source()['picks']
    current=next_table(old,receipt()['changed'])
    a,b=f.shape(n)
    def ref(w):
        bits=c.bits(w)
        return np.array([f.lift(n,bits,i)for i in range(a*b)])
    origin=ref(root)
    B=ref(v2)
    V=B.copy()
    V[current[f.NAMES.index(n)]]^=True
    C=B.copy()
    C[old[f.NAMES.index(n)]]^=True
    T={}
    for law in ALL+SHIFT:
        if law[1]!=n:continue
        a0,b,g,t=(pilot.prefix(law)@pilot.tail(law)).reshape(-1,4).T*1e6
        x=np.where(V,a0+g,b+t)
        y=np.where(V,b+t,a0+g)
        change=lambda base:np.where(base==V,x,-y)
        T[law[0]]=(y-x,x,np.where(V,a0-t,t-a0),change(origin),change(B),change(C))
    return T
def constraints(n,T,level,hard=1,mode=0):
    prior=receipt()['results']
    cells=[];names=[];required=[]
    for law in ALL+SHIFT:
        name=law[0]
        if name not in T or (law in SHIFT and not mode):continue
        G,L,H,R,B,C=T[name]
        def add(s,x,y):
            cells.append(x);names.append((name,s));required.append(y)
        if name=='no_signal':continue
        master=law in c.r.LAWS
        cap=535 if n==64 else 600
        add('gain',G-(.05 if n==64 else .08)*L,(2.5 if master else .25)if hard else 0.)
        add('loss',-L,-cap)
        if master:add('base',-H,32 if name in ('markov','rapid')else -180)
        if name not in prior:continue
        z=prior[name]
        base=z['vs_r6']
        p0=base['old'][0]/1000
        if level>=1:
            total=z['predecessor']['net'][0]/1000
            ref=(source()['results'][name]['predecessor']if law in f.TRIALS else next(x['vs_r8']for x in p.shift()if x['law'][0]==name))
            cap2=total+ref['net'][0]/1000
            add('prev2',G-.047*L,-cap2+5)
        if level>=2 or master:
            add('root_gain',G-.06*L,10-base['net'][0]/1000)
        if level>=3 or master:
            add('root_loss',-R,base['damage'][1]/1000-.000935*p0)
    A=np.array(cells)
    y=np.array(required)
    ix=np.flatnonzero((np.max(A,axis=0)>.0005))
    scale=np.maximum(abs(y),10.)
    return A[:,ix]/scale[:,None],y/scale,ix,names,scale
def study(n):
    T=table(n)
    for level,mode in [(1,0),(2,0),(3,0),(1,1),(0,1)]:
        M,y,ix,keys,scale=constraints(n,T,level,1,mode)
        sol=p.linprog(np.ones(len(ix)),A_ub=-M,b_ub=-y,bounds=(0,1),method='highs-ds')
        print('LP',n,level,mode,sol.success,sol.fun,flush=True)
        if not sol.success:
            r=p.linprog(np.r_[np.zeros(len(ix)),-1.],A_ub=np.c_[-M,np.ones(len(y))],b_ub=-y,bounds=[(0,1)]*len(ix)+[(None,None)],method='highs-ds')
            print('gap',r.fun,[(keys[i],round(float(w),5))for i,w in enumerate(-r.ineqlin.marginals)if w>1e-4],flush=True)
if __name__=='__main__':study(64)
