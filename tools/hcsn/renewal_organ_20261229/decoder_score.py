"""Score only after freezing the hand-filled parent, protocol, and assignment rule."""
import os
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[name]='1'
import sys,json
from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import decoder_hcsn as m
import decoder_guard as g


def digest(x):return sha256(np.asarray(x,dtype='<f8').tobytes()).hexdigest()


def protocol():
    raw=(ROOT/'decoder_protocol.json').read_bytes()
    for path,h in json.loads(raw)['pins'].items():
        g.need(sha256((ROOT/path).read_bytes()).hexdigest()==h,'stale code')
    return sha256(raw).hexdigest()


def evaluate(mode,H,x,n,W,b,W1,b1):
    activation=m.sigmoid if mode=='image' else np.tanh
    valid=np.arange(x.shape[1])<n[:,None]
    z=H@W.T+b
    z1=H@W1.T+b1
    p=activation(z)
    q=activation(z1)
    e=np.where(valid,(p-x)**2,0.)
    e1=np.where(valid,(q-x)**2,0.)
    old=e.sum(1)/n
    new=e1.sum(1)/n
    return dict(n=len(H),mse_parent=float(old.mean()),mse_child=float(new.mean()),
                improved=int((new<old).sum()),worse=int((new>old).sum()),equal=int((old==new).sum()),
                damaged_cells=int((e1>e).sum()),changed_cells=int(((p!=q)&valid).sum()),
                max_pre_change=float(np.max(np.abs(z-z1))),
                max_output_change=float(np.max(np.abs(p-q))),
                exact_pre=z.tobytes()==z1.tobytes(),exact_output=p.tobytes()==q.tobytes()),old,new


def run(mode,outer):
    groups=m.digits() if mode=='image' else {name:m.wave(name) for name in ('edit','protected','hold','shift')}
    P=m.parameters(mode,outer)
    W,b=P['w'],P['b']
    encoded={name:(m.encode(mode,*data,P),*data) for name,data in groups.items()}
    H,x,n=encoded['edit']
    old=encoded['protected'][0]
    g.need(np.all(old[:,0]==0) and np.all(H[:,0]>0),'reserved key symmetry')
    z=H@W.T+b
    result=dict(parent=digest(W),hidden=digest(H),key_min=float(H[:,0].min()),
                key_max=float(H[:,0].max()),range_z=[float(z.min()),float(z.max())],
                protected_rank=int(np.linalg.matrix_rank(np.c_[old,np.ones(len(old))])))
    if outer:
        back,refuse=g.edit(mode,H,W,b,x,n,0,old,'convex')
        g.need(refuse['status']=='parent_outside' and np.array_equal(back,W),'missing refusal')
        result['convex_status']=refuse['status']
    rule='outer' if outer else 'convex'
    child,c=g.edit(mode,H,W,b,x,n,0,old,rule)
    g.need(c['status']=='commit','no editor coverage')
    lower=c.pop('gain')
    c['delta']=[(i,d) for i,d in enumerate(c['delta']) if d]
    result.update(certificate=c,child=digest(child),groups={},unprotected_bias_copy={},sensitivity={})
    # Same budget and hidden bank, but replace the protected column by a bias direction.
    db,v=g.propose(mode,z,np.ones(len(z)),x,n,rule)
    result['bias_modified_rows']=int(np.count_nonzero(db))
    for name,args in encoded.items():
        report,p,q=evaluate(mode,*args,W,b,child,b)
        result['groups'][name]=report
        result['unprotected_bias_copy'][name]=evaluate(mode,*args,W,b,W,b+db/g.R)[0]
        if name=='edit':
            g.need(report['damaged_cells']==0,'entry increased')
            base,after=p,q
            for i,r in enumerate(lower):g.need(p[i]-q[i]+1e-14>=float(r),'bound')
        elif name=='protected':
            g.need(report['exact_pre'] and report['exact_output'],'protection')
    for e in (4,64,1024,16384,262144):
        delta,status=g.propose(mode,z,H[:,0],x,n,rule,e)
        info=dict(status=status)
        if status=='commit':
            check=g.verify(mode,z,H[:,0],x,n,delta,rule,e)
            gain=check.pop('gain')
            info.update(check,mean_gain_lower=float(sum(gain)/len(gain)))
        result['sensitivity'][e]=info
    # Negative controls keep the proposed edits fixed and only perturb the validation conditions.
    d=np.rint(child[:,0]*g.R).astype(np.int64)
    try:g.verify(mode,z,H[:,0],x,n,-d,rule)
    except ValueError as ex:result['reverse_refused']=str(ex)
    else:raise AssertionError('reverse passed')
    bad=old.copy()
    bad[0,0]=2.**-50
    try:g.edit(mode,H,W,b,x,n,0,bad,rule)
    except ValueError as ex:result['old_key_refused']=str(ex)
    else:raise AssertionError('invalid protection')
    result['mean_mse_gain_lower']=float(sum(lower)/len(lower))
    return result,base,after,lower


def rhs(y,beta):return float(y.mean()-beta*(np.sqrt(1+np.var(y))-1))


def trial(outer):
    a,pa,qa,la=run('image',outer)
    b,pb,qb,lb=run('speech',outer)
    P=np.r_[-.25-pa,-.25-.5*pb]
    Q=np.r_[-.25-qa,-.25-.5*qb]
    g.need(P.shape==(128,) and np.all(Q>=P),'terminal')
    mean=(sum(la)+sum(lb)/2)/128
    scores={}
    for beta in (F(0),F(1,10)):
        bound=(1-4*beta)*mean
        old,new=rhs(P,float(beta)),rhs(Q,float(beta))
        g.need(new-old>=float(bound)>0,'NDU')
        scores[str(beta)]=dict(parent=old,child=new,gain=new-old,
              F_lower_exact=str(bound),F_lower=float(bound),U_lower=float(bound/F(41,40)))
    return dict(image=a,speech=b,profile=scores)


def main():
    pilot={}
    z=np.zeros((2,1))
    for name,target,key in [('opposing',[0.,1.],[1.,1.]),('tiny',[0.,0.],[1e-10,1e-10])]:
        d,status=g.propose('image',z,key,np.array(target)[:,None],[1,1])
        g.need(status=='no_safe_movement' and not d.any(),'visibility')
        pilot[name]=status
    return dict(protocol=protocol(),score_source=sha256(Path(__file__).read_bytes()).hexdigest(),
          python=sys.version.split()[0],numpy=np.__version__,negative_controls=pilot,
          convex=trial(False),outer=trial(True),checkpoint_loaded=False,service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
