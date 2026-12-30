"""Label-free HIA trajectories with frozen geometry and finite perturbation checks."""
from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from history_pen_direct import module
m=module()
np=m.np
from pen_input import check,features,sha
from phase24_run import Phase,Q,ROOT
from phase24_build import ELF
def trace(kernel,curves,enabled):
    data=np.floor((2*curves-1)*Q+.5).astype('i8')
    buf=b''.join(kernel.run(v,enabled) for v in data.tolist())
    out=np.frombuffer(buf,dtype='<i8').reshape(len(curves),8,24,4)[:,:,:,2:].astype('<i4')
    return out.reshape(len(out),8,48).astype('f8')/Q,sha(out.tobytes())
def augment(loc,tilt):
    if tilt==0:return loc
    out=loc.copy()
    v=loc[:,:,:,0]
    valid=np.ptp(v,axis=(1,2))>1.e-9
    x=v[valid]+tilt*loc[valid,:,:,1]
    out[valid,:,:,0]=(x-x.min((1,2),keepdims=True))/np.ptp(x,axis=(1,2),keepdims=True)
    return out
def classify(d,labels):
    return np.column_stack([d[:,labels==j].min(1) for j in range(10)])
def predict(raw,kernel,extend):
    x=raw.reshape(-1,8,2).astype('f8')/100.
    proto,labels,loc=m.write_strokes()
    check(np.array_equal(loc[:,:,2,:],proto) and len(proto)==262)
    h=sha(proto.astype('<f8').tobytes())
    raw_scores={}
    result={}
    info={}
    for enabled in (True,False):
        z,trace_hash=trace(kernel,x,enabled)
        ext='' if enabled else '_silent'
        info['trace'+ext]=trace_hash
        for tilt in ((0,-.30,.30) if extend and enabled else (0,)):
            l=augment(loc,tilt)
            t=l[:,:,2,:]
            ref,rhash=trace(kernel,t,enabled)
            info['template'+ext+'_'+str(tilt)]=rhash
            scale=np.sqrt(np.maximum(.0001,ref.var(0).mean(-1)))[None,:,None]
            phase=m.loss_matrix(z/scale,ref/scale)
            base,stroke=m.geometry(x,t,l)
            joint=.75*stroke+.25*phase
            if not tilt and enabled:
                for name,d in (('phase',phase),('joint',joint),('position',base),('stroke',stroke)):
                    raw_scores[name]=classify(d,labels)
                # Bound both input and prototype deviations with the fixed integer scales.
                eps=(10437/Q)*2*np.sqrt(np.mean(1/scale**2)/2)
                # Leave slack for the double-precision evaluation of mean squared distance.
                lo=np.maximum(0,np.sqrt(np.maximum(0,phase-1.e-10))-eps)**2
                hi=(np.sqrt(np.maximum(0,phase+1.e-10))+eps)**2
                for name,a in (('phase',1.),('joint',.25)):
                    L=classify((1-a)*stroke+a*lo,labels)-1.e-10
                    H=classify((1-a)*stroke+a*hi,labels)+1.e-10
                    pred=raw_scores[name].argmin(1)
                    top=(np.arange(len(raw)),pred)
                    L[top]=np.inf
                    info['separated_'+name]=int((L.min(1)>H[top]).sum())
                info['phase_rms_radius']=float(eps)
            if not enabled:
                raw_scores['silent']=classify(phase,labels)
                raw_scores['joint_silent']=classify(joint,labels)
            if extend and enabled:
                for key,f in (('tilt_stroke',stroke),('tilt_joint',joint)):
                    g=classify(f,labels)+(.03 if tilt else 0.)
                    raw_scores[key]=np.minimum(raw_scores[key],g) if tilt else g
    for name,d in raw_scores.items():
        check(np.isfinite(d).all())
        result[name]=d.argmin(1).astype('u1').tobytes()
    info.update(source_input=sha(raw.tobytes()),n=len(raw),templates=h,
                digests={k:sha(v) for k,v in result.items()})
    return info,result
def run(source,elf,dest):
    start=time.monotonic()
    kernel=Phase(elf)
    old,_=predict(features(source,'test'),kernel,False)
    f=json.loads((ROOT/'history_pen_score.json').read_bytes())['frozen']
    check(old['templates']==f['template_sha'] and old['trace']==f['trace'] and old['trace_silent']==f['mute'])
    check(len(old['digests'])==6 and all(f['prediction_digests'][k]==v for k,v in old['digests'].items()))
    new,records=predict(features(source,'train'),kernel,True)
    dest.mkdir(mode=0o700)
    for key,data in records.items():
        with (dest/(key+'.u8')).open('xb') as g:g.write(data)
    receipts=dict(source=sha(Path(__file__).read_bytes()),input=sha((ROOT/'pen_input.py').read_bytes()),
            elf=ELF,gpu=False,control=old,held=new,seconds=time.monotonic()-start)
    report=(json.dumps(receipts,indent=1,sort_keys=True)+'\n').encode()
    with (dest/'receipt.json').open('xb') as g:g.write(report)
    print(report.decode(),end='')
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
