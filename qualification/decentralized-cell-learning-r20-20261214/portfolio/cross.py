"""Optimal choice between two frozen portfolios as verification noise varies."""
from judge import *
from sympy import Poly,Symbol,Rational
X=Symbol('e')
def compare_all():
    counts,g,d=load()
    a=(g@cost_panel(counts).reshape(len(counts),-1)).reshape(201,len(ORDERS),2)
    masks={'main':d<2,'transfer':d==2}
    data={}
    results=json.loads((D/'judge.json').read_bytes())
    for b in (2,3,4):
        eligible=np.array([len(p)==b and len(set(p))==b for p in ORDERS])
        idx=choose(a,eligible,d,'domain',0)[g.argmax(0)]
        for name,mask in masks.items():
            histories=Counter()
            for t,mass in enumerate(g[mask].sum(0)):
                if not mass:continue
                p=ORDERS[idx[t]]
                for sign,order in [(1,p),(-1,(p[0],)*b)]:
                    for y,prob in paths(tuple(map(int,counts[t])),order):
                        histories[y]+=sign*int(mass)*prob
            success=wrong=calls=0
            for y,w in histories.items():
                active=w
                for ok in y:
                    calls+=active
                    if ok:
                        success+=active*(1-X)
                        active*=X
                    else:
                        wrong+=active*X
                        active*=1-X
            denom=int(mask.sum())*60*SCALE
            out={}
            for key,eq,pos in [('success',success,0),('wrong',wrong,1),('calls',calls,3)]:
                poly=Poly(eq,X,domain='ZZ')
                for q in (0,1,4,10):
                    v=results['panels'][f'{name}/{b}/{q}/{q}']
                    assert (v['mixed'][pos]-v['same_first'][pos])==poly.eval(Rational(q,20))*20**4
                bounds=[]
                if not poly.is_zero:
                    for (l,r),m in poly.intervals(eps=Rational(1,10**10),inf=0,sup=Rational(1,2)):
                        bounds.append([str(l),str(r),int(m)])
                out[key]=dict(numerator=list(map(int,poly.all_coeffs())),zeros=bounds,
                              sign0=int(poly.eval(0).sign()) if hasattr(poly.eval(0),'sign') else int(np.sign(int(poly.eval(0)))))
            data[name+'/'+str(b)]=dict(denom=denom,delta=out)
    return data
if __name__=='__main__':print(json.dumps(compare_all(),sort_keys=True,indent=2))
