"""Cardinality lower bounds at the selected link positions, verified in integers."""
from cases import *
from geometry import Geometry,columns,NOISE,CAP,sq_interval
from minimal import TARGET,EXTRA,UNION
from scipy.optimize import minimize
import argparse


def integer_bound(g,layout,weights):
    cut=g.witness(weights,-NOISE)
    cols=columns(layout)
    coords=[]
    for j in cols:
        z=sum(q*g.matrix[h][j] for h,q in weights)
        coords.append(z*z)
    total=0
    for j,s in enumerate(sorted(coords,reverse=True)):
        total+=s
        if total>cut.threshold:
            return j+1
    raise ValueError('selected layout impossible')


def certify(g,layout,upper):
    cols=columns(layout)
    A=g.A[:,cols]
    b=g.g-float(NOISE)
    k0=g.cut(cols,-NOISE)
    best=k0.y
    lower=integer_bound(g,layout,best)
    start=lower
    y=np.zeros(len(g.meta))
    for h,v in best:
        y[h]=v/(1<<40)
    require(lower<=upper,'bad cardinality')
    solved=0
    # Smooth the top-k squared norm to propose dual weights. All lower bounds
    # are recomputed after quantization; optimizer status has no proof role.
    def find(k,y):
        squares=(A.T@y)**2
        tau=np.sort(squares)[-k]
        z=np.r_[y,100*tau]
        for exponent in (10,14,18,22,26,30):
            temp=2.**-exponent
            def energy(v):
                u=v[:-1]
                t=v[-1]/100
                p=A.T@u
                gaps=p*p-t
                w=np.clip((gaps+temp)/(2*temp),0.,1.)
                approx=w*gaps+temp*w*(1-w)
                return 0.5*(k*t+np.sum(approx))-b@u,np.r_[A@(w*p)-b,(k-w.sum())/200]
            sol=minimize(energy,z,jac=True,method='L-BFGS-B',bounds=[(0,None)]*len(z),
                         options=dict(maxiter=1200,maxcor=24,maxls=64,gtol=1.e-10,ftol=1.e-15))
            z=sol.x
            require(np.isfinite(z).all(),'dual search')
            weights=[(i,round(w*(1<<38))) for i,w in enumerate(z[:-1]) if w>2**-38]
            bound=integer_bound(g,layout,weights)
            if bound>k:
                return weights,bound
        return weights,bound
    hi=upper
    while hi>lower:
        k=(lower+hi)//2
        solved+=1
        proposed,j=find(k,y)
        if j>lower:
            best=proposed
            lower=j
        if j<=k:
            hi=k
    require(lower<=upper and lower==integer_bound(g,layout,best),'proof')
    return dict(first=start,lower=lower,upper=upper,dirty_words_tested=solved,dual=best,links=layout)


def study():
    storage=json.loads((HERE/'storage.json').read_bytes())
    worlds,plans=routes()
    rows={}
    for i in TARGET:
        g=Geometry(worlds[i],sc.first(worlds[i]),plans[i])
        upper=storage['rows'][str(i)]['sparse']['saved']['words']
        rows[str(i)]={}
        for key,layout in [('selected',EXTRA[i]),('union',UNION)]:
            item=certify(g,layout,upper)
            rows[str(i)][key]=item
            print(i,key,item['first'],item['lower'],item['upper'],flush=True)
    return dict(rows=rows,storage=sha((HERE/'storage.json').read_bytes()),script=sha(Path(__file__).read_bytes()))


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--check',action='store_true')
    options=a.parse_args()
    raw=pack(study())+b'\n'
    path=HERE/'support.json'
    if options.check:
        require(raw==path.read_bytes(),'replay')
    else:
        with path.open('xb') as f:
            f.write(raw)
