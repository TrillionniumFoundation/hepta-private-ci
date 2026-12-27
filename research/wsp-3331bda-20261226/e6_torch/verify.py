"""Unpack new E6 W1 slices, check signatures, reread weights, recompute gradients."""
from pathlib import Path
import io,json
import prepare
from prepare import e,train,np,sha,pack,check,HERE
import sys
sys.path.insert(0,str(HERE.parent/'reproduction'))
from wsp4vla import protected_delta
import evaluate as ev
import cert

ALL=('zero',*train.METHODS)
N=train.N

def load_file(raw,d):
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:
        check(set(f.files)=={'weight_xor','receipt'},'files')
        bits,code=f['weight_xor'],f['receipt']
        check(code.dtype==np.uint8 and code.ndim==1 and len(code)<32000,'receipt')
        r=json.loads(code.tobytes())
        check(bits.dtype==np.dtype('<u8') and bits.shape==(7,4,48,43),'slices')
    check(tuple(r['groups'])==train.GROUPS and tuple(r['methods'])==train.METHODS,'groups')
    check(r['keys']==['projection','scores','projection_grad_inf','scores_grad_inf'],'metrics')
    check(r['threads']==2 and r['device'] in ('cpu','cuda') and r['dtype']=='float64','setup')
    check(r['steps']==[4096,4096,1024] and r['teacher_max_abs']<1.e-10,'targets')
    check(r['input']==train.PIN==train.identity(d),'features')
    full,x,w=train.batch(d)
    values=np.bitwise_xor(bits,w.view('<u8')).view('<f8')
    check(r['weight_sha']==sha(values.tobytes()) and np.isfinite(values).all(),'weight bytes')
    check(not bits[:,3].any(),'null update')
    for i,cols in enumerate(train.COLUMNS):
        check(not bits[:,i,:,len(cols):].any(),'padding')
    return r,full,x,w,values

def metrics(d,g,z,target):
    # Distinct CPU implementation. Recompute logits with the stored merged W1.
    j=train.COLUMNS[g]
    z=z[:,:len(j)]
    weight=d['w1']
    delta=z-weight[:,j]
    x=target[:N,j]
    c=target[N:,j]
    ridge=np.sort(np.linalg.norm(x,axis=1))[(N-1)//2]**2
    r=x@delta.T-(c-x)@weight[:,j].T
    b=c@delta.T
    obj=((r*r).sum()+2*(b*b).sum()+ridge*(delta*delta).sum())/(2*N)
    grad=(r.T@x+2*(b.T@c)+ridge*delta)/N
    new=weight.copy()
    new[:,j]=z
    h=np.tanh(target@new.T+d['b1'])
    y=h@d['w2'].T+d['b2']
    check(np.max(abs(y[:,3]))<700,'clipping')
    t=2/(1+np.exp(-y[:,3]))-1
    q=np.column_stack((np.zeros(len(h)),y[:,:3],-t,t))
    error=q-np.tile(d['target'],(2,1))
    u=error*np.tile(d['legal'],(2,1))*np.repeat([1.,2.],N)[:,None]/N
    loss=.5*((u*error).sum()+2**-14*(delta*delta).sum())
    go=np.column_stack((u[:,1:4],(u[:,5]-u[:,4])*.5*(1-t*t)))
    hidden=(go@d['w2'])*(1-h*h)
    grad2=hidden.T@target[:,j]+2**-14*delta
    match=np.argmax(np.where(d['legal'],d['target'],-np.inf),axis=1)
    chosen=np.argmax(np.where(np.tile(d['legal'],(2,1)),q,-np.inf),axis=1)
    notes=dict(clean_flips=int(sum(chosen[N:]!=match)),fault_flips=int(sum(chosen[:N]!=match)),
               entries=int(np.count_nonzero(delta)),norm=float(np.linalg.norm(delta)))
    return np.array([obj,loss,abs(grad).max(),abs(grad2).max()]),notes,q

def actor(weight,idx,tag):
    model=e.deepcopy(e.MODEL)
    w=e.NET['w1'].copy()
    w[:,idx]=weight[:,:len(idx)]
    model['network']['w1']=w.tolist()
    by=pack(model)
    saved=json.loads(e.gzip.decompress(e.gzip.compress(by,mtime=0)))
    a=e.Actor(saved)
    check(np.array_equal(w.view('u8'),a.network['w1'].view('u8')),'restored slice')
    original=a.network['w1'].copy()
    original[:,idx]=e.NET['w1'][:,idx]
    saved['network']['w1']=original.tolist()
    check(pack(saved)==pack(e.MODEL),'protected parameters')
    return a,sha(by)

def verify(raw):
    d=prepare.arrays()
    r,full,x,w,values=load_file(raw,d)
    summary={}
    actors={}
    worst_error=worst_head=0.
    for i,tag in enumerate(train.GROUPS):
        idx=train.COLUMNS[i]
        c,a=x[i,N:,:len(idx)],x[i,:N,:len(idx)]
        reference=e.NET['w1'][:,idx]+protected_delta(e.NET['w1'][:,idx],a,c,precision='reference')
        known=values[0,i,:,:len(idx)]
        slices=np.concatenate([w[i][None,:,:len(idx)],values[:,i,:,:len(idx)]],axis=0)
        certified=cert.bounds(a,c,slices)
        check(np.linalg.norm(known-reference)<1.e-8,'CPU direct matching')
        actors[tag]={}
        watches={}
        for k,name in enumerate(ALL):
            z=w[i] if not k else values[k-1,i]
            run,token=actor(z,idx,tag)
            actors[tag][name]=run
            cpu,notes,q=metrics(d,i,z,full[i])
            error=float(np.max(abs(np.array(r['metrics'][name][i])-cpu)))
            check(error<1.e-9,'objective or gradient mismatch')
            worst_error=max(worst_error,error)
            reread=np.stack([e.read(run,None,None,xi) for xi in full[i]])
            head=float(abs(q-reread).max())
            check(head<1.e-10,'head split')
            worst_head=max(head,worst_head)
            distance=float(np.linalg.norm(z[:,:len(idx)]-known))
            if name=='nag4096':
                check(distance<1.e-7,'accelerated discrepancy')
            watches[name]=dict(notes,model=token,distance=distance,certificate=certified[k])
        summary[tag]=dict(notes=watches,reference=float(np.linalg.norm(known-reference)))
    check(sha(e.FILE.read_bytes())==e.PIN,'source unchanged')
    record=dict(output=sha(raw),torch=r,host=summary,max_gradient_or_loss_error=worst_error,
                max_reload_error=worst_head,original=e.PIN)
    return actors,record
