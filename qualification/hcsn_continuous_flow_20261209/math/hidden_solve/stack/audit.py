"""Replay every compiled stack with the independent CostOracle binary inverse."""
from pathlib import Path
import math,json,sys,numpy as np
from scipy.special import expit
from ..audit import raw_data,setup,sha,peak,read
here=Path(__file__).resolve().parent

def paired(a,b,y):
    win=int(((a==y)&(b!=y)).sum())
    lose=int(((a!=y)&(b==y)).sum())
    n=win+lose
    prob=min(1.,sum(math.comb(n,r) for r in range(min(win,lose)+1))/2**n*2)
    return dict(first_right_only=win,second_right_only=lose,different=int((a!=b).sum()),
        delta=(win-lose)/len(y),row_exchangeable_two_sided=prob)

def audit(root):
    src=read(here/'RESULT.json')
    pin=here/'SOURCE_MANIFEST.json'
    assert sha(pin)==src['source'] and sha(here/'STACK.npz')==src['archive']
    for path,h in read(pin)['files'].items():assert sha(here.parent.parent/path)==h
    a=np.load(here.parent/'WEIGHTS.npz',allow_pickle=False)
    w=np.load(here/'STACK.npz',allow_pickle=False)
    x,y,split=raw_data(root)
    fit=split==0
    raw=x.astype(float)
    z=(raw-raw[fit].mean(0))/raw[fit].std(0)
    X=np.column_stack([z,np.ones(len(z))])
    inv,p=setup()
    Y=np.where(y[:,None]==np.arange(10),*p['targets'][::-1])
    cal=read(here.parent/'deep/RESULT.json')['calibration']
    assert max(abs(cal['second']-p['curvature']),abs(cal['a0']-p['center_a']))<1e-10
    export=dict(script=sha(Path(__file__)),weights=src['archive'],arms={},pairs={})
    winner={}
    for arm,fitted in src['arms'].items():
        hx=arm.startswith('hx')
        rank=int(arm.split('_')[1])
        linear=cal['first'] if hx else 3/16
        quad=p['curvature'] if hx else -3/32
        M=np.concatenate([v[:,:rank] for v in a['vec']],axis=1)*1.5
        B=len(M.T)*2
        L=[{name:w[f'{arm}_{k}_{name}'] for name in (['W','mu','sd'] if k==0 else ['W','mu','sd','P','radii'])} for k in range(4)]
        rec=dict(roots=0,max_residual=0.,layers=[])
        def phys(u,head=False):
            if not head and not hx:return expit(math.log(3.)+u)-.75
            message,val,e=inv(u if head else p['center_a']+u,(.25,.25))
            rec['roots']+=int(u.size)
            rec['max_residual']=max(e,rec['max_residual'])
            return val if head else message
        output=np.empty((len(X),4,3),int)
        gradients=[np.zeros_like(t['W']) for t in L]
        losses=np.zeros(4)
        for j in range(0,len(X),128):
            b=slice(j,j+128)
            isfit=fit[b]
            for k,t in enumerate(L):
                if k==0:
                    u=X[b]@M
                    msg=phys(np.column_stack((u,-u)))
                    z=(msg-t['mu'])/t['sd']
                    h=(msg.astype('f4').astype(float)-t['mu'])/t['sd']
                else:
                    C=z@t['P']
                    Q=np.column_stack([C[:,r]*C[:,s]*(1 if r==s else np.sqrt(2.)) for r in range(7) for s in range(r,7)])
                    z=np.column_stack((z,(Q-t['mu'])/t['sd']))
                    so=(3.e-7/12.)**(1./3)/t['radii'][0]
                    se=(24.e-7/110.)**.25/t['radii'][1]
                    pr=h@t['P']
                    q=np.column_stack([pr[:,r] if r==s else (pr[:,r]+pr[:,s])/np.sqrt(2.) for r in range(7) for s in range(r,7)])
                    u=np.column_stack((so*h,se*q))
                    msg=phys(np.column_stack((u,-u))).astype('f4').astype(float)
                    a1,a2=np.hsplit(msg,2)
                    d=h.shape[1]
                    carry=(a1[:,:d]-a2[:,:d])/(2*so*linear)
                    squares=(a1[:,d:]+a2[:,d:])/(quad*se*se)
                    diag=squares[:,[0,7,13,18,22,25,27]]
                    c=0
                    for r in range(7):
                        for s in range(r,7):
                            if r!=s:squares[:,c]=(2*squares[:,c]-diag[:,r]-diag[:,s])/np.sqrt(2.)
                            c+=1
                    h=np.column_stack((carry,(squares-t['mu'])/t['sd']))
                logits=lambda Z,W:Z@W[:-1]+W[-1]
                baseline=logits(z,t['W'])
                diff=(baseline-Y[b])[isfit]
                losses[k]+=np.sum(diff**2)
                gradients[k][:-1]+=z[isfit].T@diff
                gradients[k][-1]+=diff.sum(0)
                compiled=logits(h,t['W'])
                kept=logits(h[:,:B],L[0]['W'])
                output[b,k]=np.column_stack((baseline.argmax(1),phys(compiled,True).argmax(1),kept.argmax(1)))
            if j%2048==0:print(arm,j,flush=True)
        for k,t in enumerate(L):
            loss=float(losses[k]/fit.sum()+.001*(t['W']**2).sum())
            grad=peak(gradients[k]/fit.sum()+.001*t['W'])
            checks=dict(stationarity=grad,objective=loss,objective_diff=abs(loss-fitted['geometry'][k]['objective']))
            for i,tag in enumerate(('teacher','compiled','carry')):
                key=f'{k}_{tag}'
                pr=output[:,k,i]
                delta=int((pr!=w[f'{arm}_{key}_pred']).sum())
                checks[tag+'_diff']=delta
                for s,name in enumerate(('fit','validation','public')):
                    stored=w[f'{arm}_{key}_pred']
                    mask=split==s
                    assert (stored[mask]==y[mask]).sum()==fitted['models'][key][name]['correct']
            rec['layers'].append(checks)
        winner[arm]=output[:,:,1]
        export['arms'][arm]=rec
    for rank in (9,17):
        hx=winner[f'hx_{rank}']
        sg=winner[f'sigmoid_{rank}']
        for key,u,v in [('hx_depth',hx[:,3],hx[:,0]),('sigmoid_depth',sg[:,3],sg[:,0]),
                        ('activation',hx[:,3],sg[:,3])]:
            result={}
            for s,name in enumerate(('fit','validation','public')):
                mask=split==s
                result[name]=paired(u[mask],v[mask],y[mask])
            export['pairs'][str(rank)+'_'+key]=result
    return export

if __name__=='__main__':
    result=audit(Path(sys.argv[1]))
    print(json.dumps(result,indent=2))
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open('x') as f:json.dump(result,f,indent=2)

