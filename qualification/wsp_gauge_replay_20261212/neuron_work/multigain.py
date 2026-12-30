"""Post-hoc finite-domain boundaries on nine frozen conditional first-side scores.
Solvers propose coefficients. Rational enclosure tests accept or reject independently.
"""
import os
for v in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[v]='1'
from verify import *
from scipy.optimize import minimize,linprog
from fractions import Fraction as Q
arms=['full','mlp0','mlp1','mlp2','no_PRICE','no_first','no_reset','no_belief','clock_spread']
B=1<<80
def prepare():
    days={};total=0;by={}
    for k in 'YWXZ':
        ts,ix,day,s,pay=panel(k)
        sel=db[k+'_t'][db[k+'_id']]//DAY>=20788
        path=db[k+'_path'][sel];ok=(db[k+'_lab'][sel]>=0)&(path[:,0]!=0)
        obs=path[ok,0].astype(object)
        assert all(abs(int(x))==1 for x in obs)
        def prog(name):
            # Exact ratio from the stored binary64 probability outputs, followed by downward rounding.
            p=P['path_'+k+'_'+name]
            out=[]
            for row in p:
                l=sum(map(Q,row[1:7]));r=sum(map(Q,row[7:13]))
                assert min(l,r)>0
                q=(r-l)/(r+l)
                v=int((B*q)//1);assert v>=-B and v<B and Q(v,B)<=q<Q(v+1,B)
                out.append(v)
            return out
        F=np.array([prog(n)for n in arms],dtype=object).T
        by[k]=F
        F=F[ok]
        for day_id in np.unique(day):
            u=day[ok]==day_id;Y=obs[u];A=F[u];n=len(A)
            assert n>0
            # Unnormalized within-day sums of products.
            sy=sum(Y);s=A.sum(0)
            cv=(n*(A.T@Y)-s*sy)*Q(1,n*B)
            gram=(n*(A.T@A)-np.outer(s,s))*Q(1,n*B*B)
            days[k,int(day_id)]=(n,cv,gram)
        total+=len(F)
    return days,total,by
def scenes(days,r):
    cases=[]
    for k in 'YWXZ':
        ds=sorted(d for a,d in days if a==k)
        for omit in itertools.combinations(ds,r):
            cells=[days[k,d]for d in ds if d not in omit]
            n,c,H=map(sum,zip(*cells))
            cases.append((k,omit,n,c/n,H/n))
    return cases
def inverse(A):
    n=len(A)
    M=[list(A[i])+[Q(int(i==j))for j in range(n)]for i in range(n)]
    for j in range(n):
        p=next(i for i in range(j,n)if M[i][j])
        M[j],M[p]=M[p],M[j]
        M[j]=[t/M[j][j]for t in M[j]]
        for i in range(n):
            if i!=j:
                a=M[i][j];M[i]=[y-a*z for y,z in zip(M[i],M[j])]
    inv=np.array([r[n:]for r in M],dtype=object)
    assert np.array_equal(inv@A,np.eye(n,dtype=int))
    return inv
def signed(cases,n,ids):
    c=np.stack([row[3][:n]for row in cases])
    active=np.array(ids)
    A0=np.vstack([c[active].T,np.array([Q(1)]*len(ids),dtype=object)])
    inv=inverse(A0)
    u=inv[:,-1]
    assert min(u)>0 and sum(u)==Q(1)
    # Score errors <1/B. Centering covariances changes entries by at most 2/B.
    rho=max(abs(inv).sum(1))*len(u)*Q(2,B)
    assert rho<1 and min(u)>rho*max(u)/(1-rho)
    return dict(n=n,indices=ids,weights=[str(z)for z in u],scenes=[cases[i][:3]for i in ids],
               rho_upper=float(rho),min_weight=float(min(u)),correction_bound=float(rho*max(u)/(1-rho)))
def maximin(cases):
    # One shared signed readout with L1 <= 1, so every future bounded input stays in [-1,1].
    C=np.stack([r[3] for r in cases]);H=np.stack([r[4] for r in cases])
    c=C.astype(float);h=H.astype(float);I=np.eye(9);A=np.c_[I,-I,np.zeros(9)]
    def gains(x):
        u=A@x
        return np.r_[1000*(2*c@u-np.einsum('i,kij,j->k',u,h,u))-x[-1],1.-np.sum(x[:-1])]
    def jac(x):
        B0=2000*(c-h@(A@x))@A;B0[:,-1]=-1.
        return np.vstack([B0,np.r_[-np.ones(18),0.]])
    g=np.r_[np.zeros(18),-1.]
    s=minimize(lambda x:-x[-1],np.zeros(19),method='SLSQP',jac=lambda x:g,
           constraints={'type':'ineq','fun':gains,'jac':jac},bounds=[(0,None)]*18+[(None,None)],
           options={'ftol':1.e-13,'maxiter':3000})
    # Quantize onto feasible rational L1 ball. Normalize nonnegative solver multipliers.
    den=10**10
    z=np.rint((A@s.x)*den).astype(int)
    w=np.array([Q(int(y),max(den,int(np.abs(z).sum())))for y in z],dtype=object)
    assert sum(abs(w))<=1
    t=[max(0,int(round(d*den))) for d in s.multipliers[:len(C)]]
    d=np.array([Q(y,sum(t))for y in t],dtype=object)
    assert min(d)>=0 and sum(d)==1
    a=2*C@w-(H@w)@w;bb=np.argmin(a)
    # Each empirical Gram matrix is PSD. Tangent after averaging majorizes the min for every v.
    grad=d@(2*(C-H@w))
    bound=d@a-grad@w+max(abs(grad))
    # For every unit-L1 w, uncentered score error <=1/B, centered <=2/B.
    # Improvement error <= (2*2 + 2*2)*2/B = 16/B.
    lo=min(a)-Q(16,B);hi=bound+Q(16,B)
    assert hi>=lo>0 and hi-lo<Q(1,10**8)
    return w,dict(proposer_success=bool(s.success),w=[str(i)for i in w],l1=str(sum(abs(w))),solver_status=s.message,
                   limiting_scene=cases[bb][:3],lower=str(lo),upper=str(hi),lower_float=float(lo),upper_float=float(hi),duality_gap=float(hi-lo),
                   dual={i:str(a)for i,a in enumerate(d)if a>0})
def main():
    days,total,by=prepare()
    s1=scenes(days,1);s2=scenes(days,2);s3=scenes(days,3)
    assert s1[19][:2]==('X',(20789,)) and s1[27][:2]==('Z',(20788,))
    combo=(s1[19][3]*7+s1[27][3]*3)/10
    assert max(combo)+Q(2,B)<Q(-263,100000)
    proofs=[signed(s1,5,[0,14,19,27,29,31]),signed(s2,8,[4,39,47,74,75,108,109,111,126]),
            signed(s3,9,[7,9,55,92,138,169,181,271,275,277])]
    w,ext=maximin(s2)
    stats=[]
    for depth in (0,1,2,3):
        for k,omit,n,c,H in scenes(days,depth):
            gain=2*c@w-w@H@w
            if depth<3:assert gain>Q(16,B)
            stats.append(dict(panel=k,excluded='|'.join(map(str,omit)),depth=depth,n=n,gain_lower=float(gain-Q(16,B)),
                              gain_upper=float(gain+Q(16,B))))
    write('mixed_scenarios',stats)
    evidence=dict(arms=arms,total_hits=total,grid=B,nonnegative_scenarios=[s1[i][:3]for i in [19,27]],
                  combo_cov_upper=[float(x+Q(2,B))for x in combo],signed_duals=proofs,
                  signed_simplex=ext,exploratory_uses_test_labels=True)
    (D/'mixed_proof.json').write_text(json.dumps(evidence,indent=2,default=lambda x:x.item())+'\n')
    print(ext)
if __name__=='__main__':main()
