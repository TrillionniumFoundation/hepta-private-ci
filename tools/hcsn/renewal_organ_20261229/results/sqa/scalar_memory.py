"""Scalar regenerative comparison. Linear programming proposes weights only.
All correctness checks are integer. Uses the adjacent frozen row_clock.cjs."""
import os,subprocess,json,sys,hashlib,warnings
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
import numpy as np,scipy
from scipy.sparse import csr_matrix
from scipy.optimize import linprog
HERE=Path(__file__).resolve().parent
PIN='1e983a73d09cb3b277fb8ff9a118052e165923d686018ccf2dec378141616aa1'
def need(x,reason):
    if not x:raise ValueError(reason)
def get():
    code=HERE/'row_clock.cjs'
    need(hashlib.sha256(code.read_bytes()).hexdigest()==PIN,'clock')
    js="""const {bounds}=require(process.argv[1]);
    function pick(q,z){const {mat,cold}=bounds(q,z,8,1);return [cold,mat.map(row=>row.slice(3))]}
    console.log(JSON.stringify([Array.from({length:129},(_,i)=>pick(2047,i-64)),pick(4095,-64)]));"""
    return json.loads(subprocess.check_output(['node','-e',js,str(code)]))
def step(q,a,mat,b,n):
    x,y=mat[b]
    return min(q,max(0,(x*a+q//2)//q+y+n))
def write(q,a,mat,b,e,f):return step(q,step(q,a,mat,1-b,e),mat,b,f)
def certificate(mat):
    Q=2047
    spans=[[(write(Q,a,mat,b,-1,-1),write(Q,a,mat,b,1,1))for b in (0,1)]for a in range(Q+1)]
    # Verify monotonicity and integer adjacency used in the compressed cover.
    for b in (0,1):
        need(all(0<=spans[a+1][b][j]-spans[a][b][j]<=1 for a in range(Q)for j in (0,1)),'isotone')
    single=[sorted(set(range(l,r+1))|set(range(u,v+1)))for ((l,r),(u,v))in spans]
    near=[]
    for i,(x,y)in enumerate(spans[:-1]):
        for j in range(i+1,Q+1):
            u,v=spans[j]
            p=x[1]>=u[0];r=y[1]>=v[0]
            if not(p or r):break
            if j==i+1 or not(p and r):near.append((i,j))
    entries=[];offset=[0];rhs=[]
    def add(row,y):
        entries.extend(row);offset.append(len(entries));rhs.append(-y)
    for row in single:add(row,.5)
    for i,j in near:add(sorted(set(single[i])|set(single[j])),1)
    A=csr_matrix((-np.ones(len(entries)),entries,offset),(len(rhs),Q+1))
    # One solver thread. No optimization over task data or model parameters.
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
        sol=linprog(np.ones(Q+1),A_ub=A,b_ub=rhs,method='highs',options={'threads':1})
    need(sol.success,'cover')
    den=1024
    w=[int(v)for v in np.ceil(np.maximum(0,sol.x)*den)]
    # Explicitly check nonnegative integer certificate. The optimizer is untrusted.
    def check():
        return (min(w)>=0 and sum(w)<128*den and
            all(sum(w[u]for u in g)>=den//2 for g in single) and
            all(sum(w[u]for u in set(single[i])|set(single[j]))>=den for i,j in near))
    need(check(),'integer cover')
    return sum(w),len(near)
def upper(cold,mat):
    Q=4095
    def code(h):return 13+25*((h//2+88)%128)+h%2
    need(len(set(map(code,range(256))))==256 and code(0)==cold,'code')
    # Two inverse searches for the greatest lower endpoint not above a.
    def recover(a):
        matches=[]
        for b in (0,1):
            i=0
            for delta in (64,32,16,8,4,2,1):
                if write(Q,13+25*(i+delta),mat,b,-1,-1)<=a:i+=delta
            if write(Q,13+25*i,mat,b,-1,-1)<=a<=write(Q,14+25*i,mat,b,1,1):
                matches.append((i+40)%128+128*b)
        need(len(matches)<=1,'overlap')
        return None if not matches else matches[0]
    table={};n=0
    for h in range(256):
        for b in (0,1):
            for e in (-1,0,1):
                for f in (-1,0,1):
                    a=write(Q,code(h),mat,b,e,f);r=h//2+128*b
                    need(table.setdefault(a,r)==r,'alias')
                    n+=1
    need(all(recover(a)==table.get(a)for a in range(Q+1)),'decoder')
    return dict(bits=12,z=-64,table_free=True,cold=cold,mat=mat,cases=n,states=len(table))
def main():
    low,high=get()
    cover=[certificate(mat)for cold,mat in low]
    return dict(scipy=scipy.__version__,clocks=len(cover),denominator=1024,largest_weight=max(t for t,_ in cover),
        maximum_classes=max(t//1024 for t,_ in cover),near_constraints=sum(c for _,c in cover),
        positive=upper(*high))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,separators=(',',':')))
