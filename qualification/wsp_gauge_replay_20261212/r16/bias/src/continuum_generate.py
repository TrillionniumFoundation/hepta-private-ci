"""Generate nonnegative integer dual witnesses. No solver status is a proof."""
import time
from continuum import np, UNIT, DUAL, GRID, ROOT, children, verify_dual
from scipy.optimize import linprog
from scipy.sparse import csr_array


class WarmLP:
    """Reuse the basis over many objectives when SciPy bundles this API."""
    def __init__(self,g):
        from scipy.optimize._highspy import _core
        self.optimal=_core.HighsModelStatus.kOptimal
        h=self.h=_core._Highs()
        h.setOptionValue('output_flag',False)
        h.setOptionValue('threads',1)
        h.setOptionValue('presolve','off')
        h.setOptionValue('primal_feasibility_tolerance',1.e-8)
        h.setOptionValue('dual_feasibility_tolerance',1.e-8)
        h.setOptionValue('solver','simplex')
        h.setOptionValue('simplex_strategy',4)
        m,n=g.shape
        self.ix=np.arange(n,dtype='int32')
        h.addCols(n,np.zeros(n),np.zeros(n),np.full(n,np.inf),0,[],[],[])
        mat=csr_array(np.vstack((-g,np.ones(n))))
        h.addRows(m+1,np.r_[np.full(m,-np.inf),1.],np.r_[np.zeros(m),1.],len(mat.data),
                  mat.indptr.astype('int32'),mat.indices.astype('int32'),mat.data)

    def check(self,c):
        h=self.h
        h.changeColsCost(len(c),self.ix,-c)
        h.run()
        if h.getModelStatus()!=self.optimal:
            return None
        if h.getObjectiveValue()<1.e-8:
            return False
        return -np.asarray(h.getSolution().row_dual[:-1])


class ColdLP:
    def __init__(self,g):
        self.g=g

    def check(self,c):
        result=linprog(-c,A_ub=-self.g,b_ub=np.zeros(len(self.g)),A_eq=np.ones((1,len(c))),b_eq=[1.])
        if not result.success:
            return None
        if result.fun<1.e-8:
            return False
        return -result.ineqlin.marginals


def suggest(g):
    m,n=g.shape
    result=linprog(np.r_[np.zeros(m),1.],A_ub=np.c_[g.T,-np.ones(n)],b_ub=np.zeros(n),
                  A_eq=np.r_[np.ones(m),0.][None], b_eq=[1.0],bounds=[(0.,None)]*m+[(None,None)])
    return result.x[:-1] if result.success and result.fun<0 else None


def pack(i,weights):
    coeff=np.r_[float(i>=0),np.maximum(weights,0.)]
    scaled=np.floor((DUAL-1)*coeff/coeff.sum()).astype(np.int64)
    return [i,int(scaled[0]),*(int(v) for t in np.flatnonzero(scaled[1:]) for v in (t,scaled[t+1]))]


class Solver:
    def __init__(self,study):
        self.study=study
        self.start=time.time()
        self.visits=0
        self.leaves=0
        self.limit=15000

    def generate(self):
        return self.walk(ROOT,set(),0)

    def split(self,domain):
        # First separate the large-continuation regime. Then bisect along
        # the widest estimated effect on the underlying advantage.
        if domain[0]==ROOT[0]:
            return [0,64*GRID]
        if domain[0][0]>=64*GRID and domain[0][0]*2<domain[0][1]:
            return [0,2*domain[0][0]]
        widths=[(b-a)*w if b-a>1 else 0 for (a,b),w in zip(domain,(.009,.22,.30))]
        j=int(np.argmax(widths))
        a,b=domain[j]
        if b-a<2:
            raise RuntimeError(f'unresolved {domain}')
        return [j,(a+b)//2]

    def walk(self,domain,excluded,depth):
        self.visits+=1
        if self.visits>self.limit:
            raise RuntimeError('incomplete cover')
        g,a=self.study.arrays(domain)
        try:
            solver=WarmLP(g/UNIT)
        except (ImportError,AttributeError):
            solver=ColdLP(g/UNIT)
        additions=[]
        excluded=excluded.copy()
        attempted=False
        for i in range(len(a)):
            if i in excluded:
                continue
            estimate=solver.check(a[i]/UNIT)
            if estimate is None:
                if not attempted:
                    attempted=True
                    dual=suggest(g/UNIT)
                    if dual is not None:
                        proof=pack(-1,dual)
                        try:
                            verify_dual(g,a,proof,True)
                        except AssertionError:
                            continue
                        self.leaves+=1
                        return {'contradiction':proof}
                continue
            if estimate is False:
                continue
            proof=pack(i,estimate)
            try:
                verify_dual(g,a,proof)
            except AssertionError:
                continue
            additions.append(proof)
            excluded.add(i)
        bound=self.study.replay(excluded)
        node={'remove':additions}
        if self.visits<=10 or self.visits%20==0 or depth>=24:
            print(self.visits,'leaves',self.leaves,'depth',depth,'left',len(a)-len(excluded),
                  'bound',bound/UNIT,'box',[(l/GRID,u/GRID) for l,u in domain],
                  'time',round(time.time()-self.start,2),flush=True)
        if bound<0:
            self.leaves+=1
            return node
        edge=self.split(domain)
        node['split']=edge
        node['parts']=[self.walk(child,excluded,depth+1) for child in children(domain,*edge)]
        return node
