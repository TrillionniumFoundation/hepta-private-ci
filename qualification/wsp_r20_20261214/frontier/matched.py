"""Fit only two gains using the same frozen hidden map, row masks, and observation period."""
from common import *
from program import center,softmax,log_softmax
import json

def optimize(c,h):
    a=c.a
    early=c.fit&(a.y>=0)
    z=a.z0[early]
    x=h[early]
    one=np.eye(7)[a.y[early]]
    assert len(z)==76
    def obj(u,kind):
        logits=z+x@u
        if kind=='ce':
            r=softmax(logits,axis=1)-one
            val=-(one*log_softmax(logits,axis=1)).sum()/len(z)
        else:
            r=center(logits-one)
            val=(r*r).sum()/(2*len(z))
        grad=np.einsum('ij,ijq->q',r,x)/len(z)
        return val,grad
    def adam(kind):
        u=np.zeros(2);m=0.;v=0.
        eps=1e-6
        p=np.array([.17,-.29])
        num=np.array([(obj(p+w*eps,kind)[0]-obj(p-w*eps,kind)[0])/(2*eps) for w in np.eye(2)])
        np.testing.assert_allclose(num,obj(p,kind)[1],atol=1.e-8,rtol=0)
        for step in range(1,2001):
            g=obj(u,kind)[1]
            m=.9*m+.1*g
            v=.999*v+.001*g*g
            u=np.clip(u-.03*(m/(1-.9**step))/(np.sqrt(v/(1-.999**step))+1.e-8),-8,8)
        return u
    def direct(target):
        m=center(x).reshape(-1,2)
        q=center(target-z).ravel()
        u=np.linalg.solve(m.T@m,m.T@q)
        assert np.abs(u).max()<8
        return u
    edits={'noop':np.zeros(2),'prior_linear':np.array([1.,-1.]),
           'direct_prior':direct(np.log(c.hist)[None]),'direct_labels':direct(one),
           'adam_labels':adam('ls'),'adam_cross_entropy':adam('ce')}
    assert np.max(abs(edits['direct_labels']-edits['adam_labels']))<1.e-8
    for key,v in edits.items():
        q=v.astype('<f4').astype(float)
        ce,g=obj(q,'ce')
        v0,g0=obj(q,'ls')
        # Frank-Wolfe dual gaps for the continuous square. Include F32 storage error.
        gaps=[float(y@q+8*np.abs(y).sum()) for y in (g0,g)]
        yield key,q,dict(fit_ce=ce,fit_ls=v0,gaps_ls_ce=gaps)

def run(path):
    c,d,h=load(path)
    out={}
    for name,q,summary in optimize(c,h):
        z=c.a.z0+h@q
        actions=score_actions(d,z[None])[0]
        record={}
        for stage,sl,start in [('C',slice(30,60),120),('F',slice(60,90),240)]:
            t=calc(actions[None,sl],d['Y_pay'][start:start+120])[0]
            record[stage]=t.tolist()
        out[name]=dict(xy=q.tolist(),**summary,dev=quality(c.a,z,c.dev),test=quality(c.a,z,c.tst),**record)
    assert out['direct_labels']['xy']==out['adam_labels']['xy']
    return out

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
