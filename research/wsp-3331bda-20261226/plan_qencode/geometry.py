"""Exact affine constraints from the binary64 feature snapshots; no evaluation law."""
from cases import (F,BASE,BASE_WORDS,CTX,inputs,np,na,sc,sha,pack,require)
from scipy.linalg import solve_triangular
from scipy.optimize import nnls
from dataclasses import dataclass
from math import sqrt,isqrt

CAP=F(5,8)
GAMMAS=(F(0),F(1,32768),F(1,4096))
NOISE=F(1,2**32)


def dot(u,v):
    return sum(a*b for a,b in zip(u,v,strict=True))


def columns(active):
    return list(range(147))+[j+147 for j in active]


def rational_solve(matrix,rhs):
    tab=[[F(v) for v in line]+[F(v)] for line,v in zip(matrix,rhs,strict=True)]
    for j in range(len(tab)):
        require(tab[j][j]>0,'dependent normals')
        z=tab[j][j]
        tab[j]=[v/z for v in tab[j]]
        for i in range(len(tab)):
            if i!=j and tab[i][j]:
                w=tab[i][j]
                tab[i]=[p-w*q for p,q in zip(tab[i],tab[j])]
    return [v[-1] for v in tab]


def vector(x):
    return [F(float(y)) for y in x]


def stringify(v):
    return [hex(v.numerator),hex(v.denominator)]


def snapshot(public,nodes,route):
    tree=sc.target(nodes,route)
    states,actions,labels=na.check(public,tree)
    actions.update({k:4+int(q) for k,q in labels.items()})
    rows,offset,metadata=[],[],[]
    immutable=[]
    weights=[vector(r) for r in BASE_WORDS[:3]]
    require(max(abs(v) for w in weights for v in w)<=1,'base bound')
    for k,a in actions.items():
        state=states[k]
        pred=nodes[k][1]
        h=vector(inputs(public,state,pred))
        x=vector(np.r_[CTX.public_features(public,state),pred['mass'],pred['bank']])
        require(len(h)==49 and len(x)==85 and max(map(abs,h))<=1 and max(map(abs,x))<=8,'features')
        score=vector(pred['q'])
        for j,w in enumerate(weights):
            r=dot(h,w)
            require(abs(r-score[j+1])<NOISE/4,'Q layout')
            score[j+1]=r
        for j,v in enumerate(CTX.legal(public,state)):
            if not v or j==a:
                continue
            signs=[int(a==q)-int(j==q) for q in (1,2,3)]
            if not any(signs):
                immutable.append(score[a]-score[j])
                continue
            row=[z*r if z else F(0) for vec in (h,x) for z in signs for r in vec]
            rows.append(row)
            offset.append(score[j]-score[a])
            metadata.append((k,a,j))
    return rows,offset,metadata,immutable


@dataclass
class Minimum:
    cost:F
    real:list
    active:list
    multipliers:list

    def report(self):
        return dict(norm=sqrt(float(self.cost)),support=self.active,cost=str(self.cost),
                   vector=sha(pack([stringify(v) for v in self.real])),
                   multipliers=sha(pack([stringify(v) for v in self.multipliers])))


class Geometry:
    def __init__(self,p,nodes,route):
        rows,gaps,self.meta,self.fixed=snapshot(p,nodes,route)
        common=max(v.denominator for row in rows for v in row)
        scale=max(common,2**32,max(v.denominator for v in gaps))
        require(common&(common-1)==scale&(scale-1)==0,'dyadic')
        self.common=common
        self.scale=scale
        self.matrix=[[v.numerator*(common//v.denominator) for v in row] for row in rows]
        self.offset=[v.numerator*(scale//v.denominator) for v in gaps]
        self.A=np.array([[float(x) for x in row] for row in rows])
        self.g=np.array(list(map(float,gaps)))
        self.base=range(len(self.meta))
        self.immutable=min(self.fixed,default=F(10))
        self.pin=sha(pack([common,scale,self.matrix,self.offset,self.meta]))

    def rhs(self,margin):
        forbid=margin*self.scale
        require(forbid.denominator==1,'non-dyadic rhs')
        return [v+forbid.numerator for v in self.offset]

    def numerical(self,cols,margin,rows=None):
        idx=list(self.base if rows is None else rows)
        raw=self.A[idx][:,cols]
        length=np.linalg.norm(raw,axis=1)
        require(np.all(length>0),'empty normals')
        A=raw/length[:,None]
        b=(self.g[idx]+float(margin))/length
        gram=A@A.T
        gram[np.diag_indices_from(gram)]+=na.RIDGE
        low=np.linalg.cholesky(gram)
        y,_=nnls(low.T,solve_triangular(low,b,lower=True),maxiter=na.MAX)
        return [(i,float(v/r)) for i,v,r in zip(idx,y,length) if v>0]

    def minimum(self,cols,margin):
        # A numerical solve proposes only the index set. Solve its KKT system
        # and reject any failure of full primal or dual feasibility over Q.
        chosen=self.numerical(cols,margin)
        support=[k for k,u in chosen]
        C=[[self.matrix[i][j] for j in cols] for i in support]
        gram=[[dot(row,s) for s in C] for row in C]
        rhs=self.rhs(margin)
        y=rational_solve(gram,[rhs[k] for k in support])
        require(self.immutable>=margin and all(v>=0 for v in y),'dual')
        u=[sum((v*row[j] for v,row in zip(y,C)),F(0)) for j in range(len(cols))]
        scores=[dot([row[j] for j in cols],u) for row in self.matrix]
        require(all(a>=b for a,b in zip(scores,rhs)),'primal')
        require(all(scores[i]==rhs[i] for i in support),'active constraints')
        cost0=dot(u,u)
        require(cost0==dot(y,[rhs[i] for i in support]),'KKT equality')
        size=F(self.common,self.scale)
        return Minimum(cost0*size**2,[z*size for z in u],support,y)

    def cut(self,cols,margin,rows=None):
        # An integer dual supplies a family of lower bounds. Never rely
        # on the floating objective or NNLS convergence as a proof.
        candidate=self.numerical(cols,margin,rows)
        y=[(i,round(v*(1<<40))) for i,v in candidate if round(v*(1<<40))>0]
        require(y and all(k>0 for i,k in y),'dual support')
        return self.witness(y,margin)

    def witness(self,y,margin):
        require(len({i for i,v in y})==len(y) and all(type(v) is int and v>0 and
                type(i) is int and 0<=i<len(self.meta) for i,v in y),'nonnegative dual')
        b=self.rhs(margin)
        p=sum(v*b[i] for i,v in y)
        require(p>0,'weak certificate')
        subset=[(v,self.matrix[i]) for i,v in y]
        z=[sum(v*row[j] for v,row in subset) for j in range(402)]
        return Cut(y,p*self.common,self.scale,z)


class Cut:
    def __init__(self,y,num,den,z):
        self.y=y
        self.num=num
        self.den=den
        self.base=sum(v*v for v in z[:147])
        self.extra=[v*v for v in z[147:]]
        self.numerator=num**2
        self.threshold=(self.numerator*64-1)//(25*den**2)

    def rules_out(self,extra):
        return self.base+sum(self.extra[j] for j in extra)<=self.threshold

    def bound(self,extra):
        return F(self.numerator,(self.base+sum(self.extra[j] for j in extra))*self.den**2)


def sq_interval(z):
    scale=10**12
    lo=isqrt((z.numerator*scale**2)//z.denominator)
    require(F(lo,scale)**2<=z<F(lo+1,scale)**2,'sqrt')
    return [lo,lo+1]
