"""Fixed shared-head recurrence. Needs history_rls_replay.py and the three pinned archives."""
import os,sys,pathlib,runpy
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np,hashlib,json
def stability(seed,P,T,W):
    a=.375
    E=T@W
    check=lambda v: v or (_ for _ in ()).throw(ValueError("verification"))
    def step(v,k):
        sec=slice(6*k,6*(k+1))
        t=T[sec]@v
        return a*P[:,sec]@(np.roll(t,1,axis=0)-t)
    def direct(order):
        counts=np.bincount(order,minlength=6)
        Y=E.copy()
        for j,c in enumerate(counts):
            r=slice(6*j,6*j+6)
            Y[r]=np.roll(E[r],int(c)%6,axis=0)
        return (W+a*P@(Y-E)).astype('<f4')
    def recursive(order):
        Z=W.astype("<f4")
        for k in order:Z=(Z+step(Z,k)).astype("<f4")
        return Z
    dims=[];defects=[];rows=[]
    for k in range(6):
        v=step(W,k)
        dims.append(int(np.linalg.matrix_rank(v,tol=1e-10)))
        check(dims[-1]<=5)
        n=recursive([k]*6)
        z=direct([k]*6)
        check(z.tobytes()==W.astype("<f4").tobytes())
        rows.append([float(np.linalg.norm(n-W)),int(np.sum(n!=W))])
        for j in range(k):
            D=direct([j,k])
            check(np.array_equal(D,direct([k,j])))
            R=recursive([j,k])
            S=recursive([k,j])
            defects.append([j,k,float(np.linalg.norm(R.astype(float)-S)),int(np.sum(R!=S))])
    blocks=list(range(6))
    diag=[]
    for rep in [1,6,12,24,48]:
        order=blocks*rep
        f=direct(order)
        r=recursive(order)
        s=recursive(list(reversed(order)))
        if rep%6==0:check(np.array_equal(f,W))
        diag.append(dict(passes=rep,direct_drift=float(np.linalg.norm(f-W)),feedback_drift=float(np.linalg.norm(r-W)),order_delta=float(np.linalg.norm(r.astype(float)-s)),norm_ratio=float(np.linalg.norm(r)/np.linalg.norm(W))))
    return dict(seed=seed,one_step_ranks=dims,cycle_drift_and_changed=rows,pairwise=defects,passes=diag)
def energy(A,T,P,W,beta):
    alpha=.375
    B=T.T@T+beta*A
    S=T@P
    spectrum=np.linalg.eigvalsh((S+S.T)/2)
    lo,hi=float(spectrum.min()),float(spectrum.max())
    assert 0<lo<=hi<1
    defect=float(np.max(abs(B@P-T.T)))
    assert defect<1e-9
    def norm2(x):return float(np.sum(x*(B@x)))
    current=W.copy()
    initial=norm2(W)
    maximum=0.; cumulative=0.; maximum_breach=0.; spent=0.; required=0.; active=0; decreases=0
    for s in list(range(6))*48:
        r=slice(6*s,6*(s+1))
        V=T[r]@current
        D=np.roll(V,1,axis=0)-V
        Z=current+alpha*P[:,r]@D
        Z32=Z.astype("<f4").astype(float)
        diff=norm2(current)-norm2(Z32)
        paid=alpha*float(np.sum(D*D))-alpha**2*float(np.sum(D*(S[r,r]@D)))
        minimum=alpha*(1-alpha)*float(np.sum(D*D))
        assert paid>=minimum-1e-11
        k=norm2(Z32-Z)
        bound=2*np.sqrt(norm2(Z)*k)+k
        maximum=max(maximum,abs(diff-paid))
        cumulative+=bound
        maximum_breach=max(maximum_breach,abs(diff-paid)-bound)
        spent+=paid
        required+=minimum
        active+=int(minimum>bound)
        decreases+=int(diff>0)
        current=Z32
    assert maximum_breach<2e-8
    final=norm2(current)
    assert abs(initial-final-spent)<=cumulative+1e-7
    return {"min_eigen":lo,"max_eigen":hi,"max_abs_BP_minus_Tt":defect,"initial_B_norm2":initial,
            "final_B_norm2":final,"spent":spent,"lower":required,"sum_round_bound":cumulative,
            "max_abs_residual":maximum,"excess_bound":maximum_breach,"certified_decreases":active,
            "observed_decreases":decreases,"steps":288}

def analyze(seed,Q,T,W,code):
    A=Q.copy()
    A+=np.eye(96)*(1e-4*sum(A.diagonal().tolist())/96)
    U=code["chol"](A,T.T)
    G=code["strict_mul"](T,U)
    beta=.1*sum(G.diagonal().tolist())/72
    P=code["chol"](G+beta*np.eye(72),U.T).T
    result=stability(seed,P,T,W)
    result["energy"]=energy(A,T,P,W,beta)
    return result
def run():
    path=pathlib.Path(__file__).with_name("history_rls_replay.py")
    if hashlib.sha256(path.read_bytes()).hexdigest()!="ec6bc0865a47bfe2fe5bfc1bd94c023fc271b7a2a6400a6639f8e05ab680b6b4":
        raise ValueError("source")
    lib=runpy.run_path(str(path))
    result=[]
    for seed in ["137","311","557"]:
        K,T,W,_,_=lib["take"](pathlib.Path(sys.argv[1]),seed,"dev")
        result.append(analyze(int(seed),lib["strict_mul"](K.T,K),T,W,lib))
    print(json.dumps(result,sort_keys=True,allow_nan=False))
if __name__=="__main__":run()
