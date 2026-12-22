"""Exploratory one-parameter Witten–Bell control. Fit only on the calibration suffix."""
from scipy.optimize import minimize_scalar
from review import build,read,Path,sys,np,json,HERE,LN2,by_region

def prob(data,s):
    base,levels=data
    q=base; a=2.**s
    for m,factor,group in levels:
        g=np.where(factor>0,a*factor/(2+(a-1)*factor),1.)
        q=(1-g)*m+g*q
    return q

def transformed(data,w):
    peak=0.
    for j,(m,h2,b) in enumerate(data[1]):
        f=w[j,b]
        # h2 = 2T/(N+T). Invert the learned backoff to a local count multiplier.
        t_over_n=h2/(2-h2)
        alpha=2*f/(1+(1-2*f)*t_over_n)
        g=alpha*t_over_n/(1+alpha*t_over_n)
        peak=max(peak,float(abs(g-f*h2).max()))
    return peak

def fit(data):
    def obj(s):return float(-np.log(prob(data,s)).mean()/LN2)
    grid=np.arange(-4.,4.25,.5)
    loss=[obj(s) for s in grid]
    i=int(np.argmin(loss))
    left=grid[max(i-1,0)]; right=grid[min(i+1,len(grid)-1)]
    sol=minimize_scalar(obj,method='bounded',bounds=[left,right],options={'xatol':1e-8})
    assert sol.success
    s=float(sol.x if sol.fun<loss[i] else grid[i])
    return dict(log2_alpha=s,alpha=2.**s,grid_log2=grid.tolist(),grid_bpb=loss,
                interval=[float(left),float(right)],cal_bpb=obj(s),
                numeric_slope_bpb_per_log2=(obj(s+1e-5)-obj(s-1e-5))/(2e-5))

if __name__=='__main__':
    layer={}
    build(*read(Path(sys.argv[1])),layers=layer)
    D={k:(layer['base'][k],v) for k,v in layer['levels'].items()}
    model=fit(D['cal'])
    orig=json.loads((HERE/'REPLAY.json').read_bytes())['metrics']
    full=json.loads((HERE/'EXTENDED.json').read_bytes())['all_train_dictionary']['metrics']
    cases=json.loads((HERE/'HIERARCHY_REPLAY.json').read_bytes())['branches']
    model['maximum_mapping_error']={name:max(transformed(case,np.array(v['table'])) for case in D.values())
                                    for name,v in cases.items()}
    assert max(model['maximum_mapping_error'].values())<1e-12
    for k in ('valid','test'):
        score=by_region(-np.log(prob(D[k],model['log2_alpha'])).reshape(-1,64).sum(axis=1))
        baseline=orig[k]['WB_4']
        comparisons=dict(prefix=baseline,whole=full[k]['WB_4'])
        for name,r in cases.items():
            comparisons[name]=dict(bits_per_byte=r['history'][-1][k],
                             regions=np.array(baseline['regions'])+r[k]['prefix']['delta40'])
        score['minus']={name:dict(delta_bpb=score['bits_per_byte']-c['bits_per_byte'],
                             lower_regions=int(sum(np.array(score['regions'])<c['regions']))) for name,c in comparisons.items()}
        model[k]=score
    print({k:v for k,v in model.items() if k not in ('valid','test')})
    for k in ('valid','test'):print(k,model[k]['bits_per_byte'],model[k]['minus'])
    (HERE/'SMOOTHING.json').write_text(json.dumps(model,indent=2,allow_nan=False)+'\n')

