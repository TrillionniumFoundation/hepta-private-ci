"""Independent score reductions and algebraic checks of the matched stream."""
from fractions import Fraction
import argparse
from hashlib import sha256
import json
from pathlib import Path
from energy import (ARMS,CREDIT,END,EXPERTS,FIELDS,HEADER,HIDDEN,LEADS,LOW,METHODS,MIX,N,
                    OFFSET,PARENT,PLAN,Q,RECORD,SCALE,SOURCES,STRIDE,WINDOW,anchor,centered,
                    check,clamp,decode,inspect_files,np,row,sha)
from matched import sources

EPS=1e-10
CONTROLS=('equal','frozen','misroute','opposite','hedge','diag','fast')


def recover(inputs,private,receipt):
    info=json.loads(receipt.read_bytes())
    check(info['plan']==PLAN and info['sources']==SOURCES and info['implementation']==sources(),'pins')
    check(tuple(info['fields'])==FIELDS and tuple(info['methods'])==METHODS and tuple(info['arms'])==ARMS
          and tuple(info['leads'])==LEADS and info['steps']==N,'axes')
    check(info['model']['full_forward_sha256']==PARENT and info['model']['tensors']==208 and
          info['materialized_bytes']==N*12*1025*4 and info['native']['pack_calls']==N*12*1025,'model')
    fields,rows=inspect_files(inputs)
    data=[]
    previous=None
    for raw in rows[:END]:
        stamp,x=decode(fields,raw)
        check(previous is None or (stamp-previous).total_seconds()==600,'time')
        previous=stamp
        data.append(x)
    values=np.stack(data)
    log=info['receipt']
    path=private/'sealed.bin'
    count=RECORD[0]*RECORD[1]
    width=HEADER.size+count*8+32
    check(path.stat().st_size==N*width==log['bytes'] and len(log['seals'])==N,'size')
    history=sha256()
    chain=sha256()
    record=np.empty((N,*RECORD),dtype='<f8')
    seen=0
    with path.open('rb') as f:
        for t in range(N):
            end=WINDOW+t*STRIDE
            for v in rows[seen:end]:history.update(v+b'\n')
            seen=end
            packet=f.read(width)
            check(HEADER.unpack_from(packet)==(t,end,history.digest(),chain.digest()),'prefix')
            seal=sha256(packet[:-32]).digest()
            check(seal==packet[-32:] and seal.hex()==log['seals'][t],'frame')
            record[t]=np.frombuffer(packet,dtype='<f8',count=count,offset=HEADER.size).reshape(RECORD)
            chain.update(seal)
    for v in rows[seen:END]:history.update(v+b'\n')
    check(log['count']==END and log['remain']==4 and history.hexdigest()==log['prefix']
          and chain.hexdigest()==log['chain'] and sha(path.read_bytes())==log['stream'],'chain')
    origins=np.arange(N)*STRIDE+WINDOW
    actual=values[origins[:,None]+np.asarray(LEADS)-1,0].copy()
    check(sha(actual.tobytes())==info['digest']['targets'] and np.isfinite(record).all(),'outcomes')
    check(np.all(record[:,:,1]>0),'scale')
    offset=(actual-record[:,:,0])/record[:,:,1]
    y=.5+.5*offset/(1+abs(offset))
    p=record[:,:,OFFSET:]
    check(np.array_equal(clamp(p),p),'values')
    return info,values,record,actual,y,p


def history(v):
    held=np.arange(len(v))%32==31
    used=v.copy()
    used[held]=0.
    return np.concatenate([np.zeros_like(used[:1]),used[:-1].cumsum(axis=0)],axis=0)


def softmax(x):
    v=np.exp(x-x.max(axis=-1,keepdims=True))
    return v/v.sum(axis=-1,keepdims=True)


def dot(x,y):
    return np.einsum('...i,...i->...',x,y)


def credit(info,z,y,p):
    x=p[:,:,:12]
    w=z[:,:,12:24]
    d=(z[:,:,2:12]-z[:,:,0:1])/z[:,:,1:2]
    check(np.array_equal(clamp(.5+.5*d/(1+abs(d))),x[:,:,:10]),'candidate transformation')
    e=x-y[:,:,None]
    positions=np.where(np.arange(N)%32!=31)[0]
    check(len(positions)==609 and info['supervised']==[609]*3,'supervision')
    seen=np.searchsorted(positions,np.arange(N))
    loss=e*e
    recent=np.zeros_like(x[:,:,:10])
    for t,k in enumerate(seen):
        if k:recent[t]=loss[positions[max(0,k-28):k],:,:10].mean(axis=0)
    leader=np.take_along_axis(x[:,:,:10],recent.argmin(axis=2,keepdims=True),axis=2)[:,:,0]
    leader[0]=x[0,:,:10].mean(axis=1)
    K=history(e[...,None]*e[:,:,None])+np.eye(12)
    g=(K@w[...,None])[...,0]
    margin=g-dot(g,w)[...,None]
    error=max(float(abs(margin[w>0]).max()),float(-margin.min()),float(abs(w.sum(axis=2)-1).max()))
    check(error<1e-9 and w.min()>=0,'first order conditions')
    frozen=w.copy()
    frozen[seen>=64]=w[np.flatnonzero(seen>=64)[0]]
    opposite=np.maximum(0.,2-12*w)
    ratio=1./(1+history(loss))
    controls=np.stack([leader,dot(x[:,:,:10],softmax(-32*recent)),x.mean(axis=2),dot(x,frozen),
                       dot(x,np.roll(w,3,axis=2)),dot(x,opposite/opposite.sum(axis=2,keepdims=True)),
                       dot(x,softmax(-.5*history(loss))),dot(x,w),dot(x,ratio/ratio.sum(axis=2,keepdims=True))],axis=2)
    prediction_gap=float(abs(controls-p[:,:,10:19]).max())
    check(prediction_gap<1e-10,'experts and credit')
    masses=sha256()
    signed=sha256()
    for a,b,value in zip(x.reshape(-1,12),w.reshape(-1,12),p[:,:,19].flat,strict=True):
        q=row(np.maximum(b,2.**-80))[0]
        numerator=sum(j*k for j,k in zip(q,centered(a),strict=True))
        integer=round(Fraction(numerator,Q))
        check(value==.5+integer/SCALE,'exact read')
        masses.update(np.asarray(q,dtype='<u8').tobytes())
        signed.update(np.asarray(integer,dtype='<i8').tobytes())
    check(info['digest']['masses']==masses.hexdigest() and info['digest']['native']==signed.hexdigest(),'integers')
    return dict(credit_gap=prediction_gap,optimality_peak=error,integer_reads=3*N,coordinates=3*N*12)


def normalized_frames(values,z):
    frames=[]
    for j in range(N):
        x=values[j*STRIDE:j*STRIDE+WINDOW]
        mean=x.mean(axis=0)
        s=np.sqrt(x.var(axis=0)+1e-8)
        check(np.all(z[j,:,0]==mean[0]) and np.all(z[j,:,1]==s[0]),'window')
        offset=(x[-STRIDE:]-mean)/s
        frames.append((2*(.5+.5*offset/(1+abs(offset)))-1)[:,[0,1,2,5]])
    return np.stack(frames)


def signals(info,values,z,y,p):
    x=p[:,:,:12]
    b=p[:,:,19]
    delta=np.zeros_like(y)
    delta[1:]=y[:-1]-b[:-1]
    delta[np.arange(N)%32==0]=0.
    history_features=np.stack((x[:,:,0]-.5,x[:,:,3]-b,x[:,:,7]-b,delta),axis=2)
    r=np.clip(2*history_features,-1,1)
    frames=normalized_frames(values,z)
    feed=np.zeros((N,3,25,16),dtype='<f4')
    feed[:,:,:,:4]=frames[:,None]
    feed[:,:,-1,4:]=2*x-1
    encoded=np.concatenate([feed,np.sqrt(1-feed*feed)],axis=3)
    check(sha(encoded.tobytes())==info['digest']['inputs'],'encoded frames')
    def scan(v):
        out=np.empty((*v.shape[:-1],8))
        prior=np.zeros((*v.shape[1:-1],8))
        rate=np.asarray([.5]*4+[.125]*4)
        for t,item in enumerate(v):
            prior=(1-rate)*prior+rate*np.concatenate([item,item],axis=-1)
            out[t]=prior
        return out
    first=scan(r)
    second=scan(frames.reshape(-1,4))[24::25]
    m=np.concatenate([first,np.repeat(second[:,None],3,axis=1)],axis=2)
    coords=np.arange(32)[:,None]
    dct=np.cos((np.pi/32)*(coords+.5)*np.arange(1,5)[None,:])/4.
    u=(encoded.astype(float)-np.r_[np.zeros(16),np.ones(16)])@dct
    cheap=scan(u.transpose(0,2,1,3).reshape(-1,3,4))[24::25]
    normalized=cheap/np.sqrt(1e-8+dot(cheap,cheap)[...,None])
    peak=max(float(abs(normalized-z[:,:,40:48]).max()),float(abs(m-z[:,:,24:40]).max()))
    check(peak<1e-10,'cheap feature')
    return peak


def decisions(z,y,p):
    b=p[:,:,19]
    m=z[:,:,24:40]
    f=z[:,:,40:72].reshape(N,3,4,8)
    def solve(v):
        g=history(v[...,None]*v[:,:,None])+4*np.eye(v.shape[2])
        rhs=history((y-b)[...,None]*v)
        return np.linalg.solve(g,rhs[...,None])[...,0]
    def limit(v):return v/np.maximum(1.,4*abs(v).sum(axis=-1,keepdims=True))
    errors={}
    for j,v in enumerate([m[:,:,:8],m[:,:,8:],m]):
        M=b+dot(v,limit(solve(v)))
        errors[LOW[j]]=float(abs(clamp(M)-p[:,:,20+j]).max())
    errors['unclipped']=float(abs(M-z[:,:,80]).max())
    for k in range(4):
        a=f[:,:,k]
        full=solve(np.concatenate([m,a],axis=2))
        gamma=limit(full[:,:,16:])
        A=history(m[...,None]*m[:,:,None])+4*np.eye(16)
        C=history(m[...,None]*a[:,:,None])
        # Eliminate only the component of f in direction gamma.
        removed=np.linalg.solve(A,C@gamma[...,None])[...,0]
        delta=dot(a,gamma)-dot(m,removed)
        alpha=np.clip((1/256+history(delta*(y-M)))/(1/128+history(delta**2)),0.,1.)
        errors['delta_'+ARMS[k]]=float(abs(delta-z[:,:,76+k]).max())
        errors['alpha_'+ARMS[k]]=float(abs(alpha-z[:,:,72+k]).max())
        errors[HIDDEN[k]]=float(abs(clamp(M+alpha*delta)-p[:,:,23+k]).max())
        slots=p[:,:,[17,20,21,22,27+k]]
        cost=history((slots-y[:,:,None])**2)
        estimate=dot(slots,softmax(-.5*cost))
        errors[MIX[k]]=float(abs(estimate-p[:,:,32+k]).max())
    check(max(errors.values())<1e-10,'causal branch calibration')
    return errors

def describe(values):
    per_lead=values.mean(axis=0)
    return dict(mean=float(per_lead.mean()),leads=per_lead.tolist(),
                early=values[:64].mean(axis=0).tolist(),late=values[64:].mean(axis=0).tolist())


def retention(info,private,p,y):
    saved=info['retention']
    positions=np.flatnonzero(np.arange(N)%32==31)
    check(set(saved['anchors'])==set(map(str,positions)) and len(positions)==19,'anchors')
    restored=sha256()
    reference=[]
    for index in positions:
        f=private/f'anchor_{index}.bin'
        check(sha(f.read_bytes())==saved['anchors'][str(index)],'retained state')
        a=np.fromfile(f,dtype='<f4')
        H=a[:12288].reshape(4,3,1024)
        W=a[12288:-15].reshape(4,3,1025)
        out=a[-15:].reshape(3,5)
        restored.update(out.tobytes())
        check(np.array_equal(clamp(out),p[index,:,27:32]),'original result')
        again=np.sum(H*W[:,:,:-1],axis=2,dtype='<f4')+W[:,:,-1]
        check(np.array_equal(again,out[:,:4].T),'rollback output')
        reference.append(out[:,:4].T.astype(float))
    check(restored.hexdigest()==saved['restored'] and saved['restored_bytes']==19*12*1025*4,'rollback')
    current=private/'probes.bin'
    check(sha(current.read_bytes())==saved['probes'],'retention')
    actual=np.fromfile(current,dtype='<f4').reshape(-1,4,3).astype(float)
    old=np.asarray(reference)
    j,k=np.nonzero(np.arange(N)[:,None]>positions[None,:])
    check(len(j)==len(actual)==saved['pairs']==5852 and np.isfinite(actual).all(),'pairs')
    target=y[positions[k],None,:]
    delta=(clamp(actual)-target)**2-(clamp(old[k])-target)**2
    result={}
    for i,name in enumerate(ARMS):
        d=delta[:,i]
        all_edits=d.mean(axis=0)
        final=d[j==N-1].mean(axis=0)
        result[name]=dict(all_after=all_edits.tolist(),final=final.tolist(),worst=d.max(axis=0).tolist(),
                          regressions=np.sum(d>EPS,axis=0).tolist(),
                          average_retained=bool(max(all_edits.max(),final.max())<=EPS),
                          pointwise_retained=bool(d.max()<=EPS))
    return dict(positions=positions.tolist(),restored=True,comparisons=int(delta.size),
                pairs=len(j),branches=result)


def compare(arm,control):
    gap=control-arm
    per_lead=gap.mean(axis=0)
    mean=float(per_lead.mean())
    return dict(mean=mean,leads=per_lead.tolist(),passed=bool(mean>EPS and per_lead.min()>EPS))


def assessment(inputs,private,receipt):
    info,values,z,actual,y,p=recover(inputs,private,receipt)
    control=credit(info,z,y,p)
    control['cheap_feature_gap']=signals(info,values,z,y,p)
    control['calibration_gaps']=decisions(z,y,p)
    preservation=retention(info,private,p,y)
    scores={}
    loss={}
    for k,method in enumerate(METHODS):
        v=p[:,:,k]
        d=2*v-1
        inv=z[:,:,0]+z[:,:,1]*d/(1-abs(d))
        loss[method]=(v-y)**2
        scores[method]=describe(loss[method])
        scores[method]['rmse']=np.sqrt(np.mean((inv-actual)**2,axis=0)).tolist()
        if k<10:scores[method]['raw_rmse']=np.sqrt(np.mean((z[:,:,2+k]-actual)**2,axis=0)).tolist()
    scopes={
        'credit':('analytic',CONTROLS),
        'physical':('continuous',(*ARMS[:3],'same_reset','analytic',*LOW)),
        'same_hidden':('hidden_continuous',HIDDEN[:3]),
        'mixtures':('mix_continuous',(*MIX[:3],'analytic',*LOW)),
        'experts':('mix_continuous',METHODS[:12])}
    compares={key:{name:compare(loss[arm],loss[name]) for name in controls}
              for key,(arm,controls) in scopes.items()}
    gates={key:all(v['passed'] for v in table.values()) for key,table in compares.items()}
    gates['matched_correction']=gates['physical'] and gates['same_hidden']
    gates['rollback']=preservation['restored']
    gates['average_retention']=preservation['branches']['continuous']['average_retained']
    gates['full']=all(gates.values())
    gates['pointwise_retention']=preservation['branches']['continuous']['pointwise_retained']
    return dict(issued=sha(receipt.read_bytes()),plan=PLAN,leads=LEADS,methods=METHODS,scores=scores,
                checks=control,retention=preservation,comparisons=compares,passed=gates,
                comparison_sign='control loss minus arm loss, positive means lower arm loss',
                retention_sign='current loss minus original loss, positive means regression')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt'):cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(assessment(args.inputs,args.private,args.receipt),indent=2,sort_keys=True,allow_nan=False))
