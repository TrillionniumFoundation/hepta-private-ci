"""Finite floating prototype; no model, network, native kernel, or import action.
Owner partitions are simulated in one process. Exact convergence is proved
separately; floating iterations are qualified only on frozen finite cases.
"""
import math

def dot(a,b):
    return math.fsum(x*y for x,y in zip(a,b,strict=True))

def norm(a):
    return math.sqrt(math.fsum(x*x for x in a))

def partition(d,parts):
    p=tuple(tuple(x) for x in parts)
    if not p or any(not x for x in p):
        raise ValueError("nonempty owner blocks required")
    flat=[i for x in p for i in x]
    if any(type(i) is not int for i in flat) or sorted(flat)!=list(range(d)):
        raise ValueError("complete disjoint coordinate partition required")
    return p

def shape(matrix,n,m):
    if len(matrix)!=n or any(len(row)!=m for row in matrix):
        raise ValueError("matrix shape")
    if any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>16
           for row in matrix for x in row):
        raise ValueError("finite prototype input domain")

class Problem:
    def __init__(self,gamma,beta,X,k,parts):
        d=len(gamma)
        if type(k) is not int or not 1<=k<=8 or not 1<=d<=128:
            raise ValueError("dimension budget")
        if len(beta)!=d or len(X)!=d or not X or not 1<=len(X[0])<=128:
            raise ValueError("feature shape")
        m=len(X[0])
        shape([gamma,beta],2,d);shape(X,d,m)
        self.d,self.k,self.m=d,k,m
        self.gamma=tuple(gamma);self.beta=tuple(beta)
        self.X=tuple(tuple(row) for row in X)
        self.parts=partition(d,parts)
        self.pairs=tuple((i,j) for i in range(1,k+1) for j in range(i))
        self.sqrt_d=math.sqrt(d)
        self.step_bound=(1 if k==1 else k+1)*(
            dot(beta,beta)+(d-1)*dot(gamma,gamma))+math.fsum(dot(row,row) for row in X)

    def reduce(self,values):
        return math.fsum(math.fsum(values[j] for j in block) for block in self.parts)

    def apply(self,W):
        if len(W)!=self.k or any(len(row)!=self.d for row in W):
            raise ValueError("weight shape")
        scalar=[];vector=[]
        zero=[0.0]*self.d
        for i,j in self.pairs:
            left=W[i-1];right=zero if j==0 else W[j-1]
            v=[a-b for a,b in zip(left,right,strict=True)]
            gv=[g*x for g,x in zip(self.gamma,v,strict=True)]
            mu=self.reduce(gv)/self.d
            scalar.append(self.reduce([b*x for b,x in zip(self.beta,v,strict=True)]))
            vector.append([self.sqrt_d*(x-mu) for x in gv])
        endpoint=[[self.reduce([W[i][r]*self.X[r][t] for r in range(self.d)])
                   for t in range(self.m)] for i in range(self.k)]
        return scalar,vector,endpoint

    def adjoint(self,scalar,vector,Y):
        out=[[0.0]*self.d for _ in range(self.k)]
        for (i,j),s,u in zip(self.pairs,scalar,vector,strict=True):
            mu=self.reduce(u)/self.d
            a=[s*self.beta[r]+self.sqrt_d*self.gamma[r]*(u[r]-mu) for r in range(self.d)]
            for r in range(self.d):
                out[i-1][r]+=a[r]
                if j:out[j-1][r]-=a[r]
        for i in range(self.k):
            for r in range(self.d):
                out[i][r]+=dot(Y[i],self.X[r])
        return out

def project_dual(scalar,vector):
    """80 fixed bisections when outside; this is an approximate F64 proximal."""
    lengths=[norm(u) for u in vector]
    a=[max(abs(s),b) for s,b in zip(scalar,lengths,strict=True)]
    b=[min(abs(s),b) for s,b in zip(scalar,lengths,strict=True)]
    if math.fsum(a)<=1:
        return list(scalar),[list(u) for u in vector],{"bisections":0,"lambda":0.0}
    def q(lam):
        return [aa-lam if lam<=aa-bb else max(0.0,(aa+bb-lam)/2)
                for aa,bb in zip(a,b,strict=True)]
    lo=0.0;hi=max(aa+bb for aa,bb in zip(a,b,strict=True))
    for _ in range(80):
        mid=(lo+hi)/2
        if math.fsum(q(mid))>1:lo=mid
        else:hi=mid
    radii=q(hi)
    snew=[max(-qv,min(s,qv)) for s,qv in zip(scalar,radii,strict=True)]
    unew=[[x*(min(1.0,qv/length) if length else 0.0) for x in u]
          for u,length,qv in zip(vector,lengths,radii,strict=True)]
    mass=math.fsum(max(abs(s),norm(u)) for s,u in zip(snew,unew,strict=True))
    scale=math.nextafter(max(1.0,mass),math.inf)
    return [s/scale for s in snew],[[x/scale for x in u] for u in unew],{
        "bisections":80,"lambda":hi,"q":radii,"floating_rescaling":scale,
        "exact_proximal_claimed":False}

def project_margin(v,y,b0,b):
    k=len(v)
    if type(y) is not int or not 0<=y<k or len(b)!=k:
        raise ValueError("margin dimension")
    shape([v,b],2,k);shape([[b0]],1,1)
    competitors=[j for j in range(k) if j!=y]
    ordered=sorted((v[j]+b[j] for j in competitors),reverse=True)
    total=v[y];s=total
    for count in range(len(ordered)+1):
        s=total/(count+1)
        if count==len(ordered) or s>=ordered[count]:
            break
        total+=ordered[count]
    s=max(b0,s)
    return [s if j==y else min(v[j],s-b[j]) for j in range(k)]

def run_fixed_endpoint(problem,T,iterations,tau,sigma):
    if type(iterations) is not int or not 1<=iterations<=4096:
        raise ValueError("fixed iteration budget")
    if not 0<tau or not 0<sigma or not tau*sigma*problem.step_bound<1:
        raise ValueError("strict step condition")
    shape(T,problem.k,problem.m)
    W=[[0.0]*problem.d for _ in range(problem.k)]
    old=[row[:] for row in W];bar=[row[:] for row in W]
    scalars=[0.0]*len(problem.pairs)
    vectors=[[0.0]*problem.d for _ in problem.pairs]
    Y=[[0.0]*problem.m for _ in range(problem.k)]
    cumulative=[[0.0]*problem.d for _ in range(problem.k)]
    snapshots=[];bisections=0
    for step in range(1,iterations+1):
        a,u,B=problem.apply(bar)
        raw_s=[s+sigma*x for s,x in zip(scalars,a,strict=True)]
        raw_u=[[x+sigma*z for x,z in zip(v,w,strict=True)]
               for v,w in zip(vectors,u,strict=True)]
        scalars,vectors,info=project_dual(raw_s,raw_u)
        bisections+=info["bisections"]
        Y=[[Y[i][t]+sigma*(B[i][t]-T[i][t])
            for t in range(problem.m)] for i in range(problem.k)]
        gradient=problem.adjoint(scalars,vectors,Y)
        old=W
        W=[[W[i][r]-tau*gradient[i][r] for r in range(problem.d)]
           for i in range(problem.k)]
        bar=[[2*W[i][r]-old[i][r] for r in range(problem.d)]
             for i in range(problem.k)]
        for i in range(problem.k):
            for r in range(problem.d):
                cumulative[i][r]+=W[i][r]
        if step in (1,16,64,256,1024,4096):
            aa,uu,bb=problem.apply(W)
            snapshots.append({"iteration":step,"W":[x[:] for x in W],
                "radius":max(abs(s)+norm(u) for s,u in zip(aa,uu,strict=True)),
                "constraint_l2":norm([bb[i][t]-T[i][t] for i in range(problem.k)
                                      for t in range(problem.m)])})
    return {"W":W,"average_W":[[x/iterations for x in row] for row in cumulative],
            "dual_scalars":scalars,"dual_vectors":vectors,"Y":Y,
            "snapshots":snapshots,"iterations":iterations,
            "projection_bisections":bisections,"step_upper":problem.step_bound,
            "simulated_owner_count":len(problem.parts),
            "physical_network_calls":0,"model_calls":0,
            "exact_floating_convergence_claimed":False}

