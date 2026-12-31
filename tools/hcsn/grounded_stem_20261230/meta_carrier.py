"""Bounds measured at the gate input for the actual cold probes, not an all-table proof."""
from pathlib import Path
from hashlib import sha256
import sys,numpy as np,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_hybrid import CARRIER,DSTAR,G,r,h,need
from joint_fields import unpack77,encode
def run(final,typed):
    pin=h.frozen('meta_rebuild.json')['final']
    w={}
    m=np.memmap(final,mode='r',dtype='<f4')
    need(m.size==100824092 and sha256(m).hexdigest()==pin,'file')
    p=r.program_for('0.1B')
    pos=0
    for spec in p.specs:
        if spec.name.startswith('blocks.1.'):
            break
        w[spec.name]=m[pos:pos+spec.numel].reshape(spec.shape)
        pos+=spec.numel
    probes=np.vstack((h.m.codes(1017),np.stack([h.m.act.event(*k) for k in h.m.c.s.act_inputs()])))
    need(probes.shape==(1146,32),'probes')
    x=probes.astype('f4')
    layers=[]
    for key in ['base','typed','extra']:
        if key!='base':
            data=unpack77(np.fromfile(typed,dtype=np.int8))
            if key=='extra':
                data[[1,2,3],1]=540
            out=w['blocks.0.out.weight'].copy()
            out[2:29,7:]=encode(data).T
            w['blocks.0.out.weight']=out
        offset=x@w['input_projection.weight'].T+w['input_projection.bias']
        q=offset/np.sqrt(np.mean(offset**2,axis=1,keepdims=True)+p.config.rms_eps)
        def linear(k,z):
            return z@w['blocks.0.'+k+'.weight'].T+w['blocks.0.'+k+'.bias']
        f=r.flow(linear('drive',q)[:,None,:],linear('time',q)[:,None,:])[:,0]
        z=offset+p.config.effective_residual_scale*linear('out',r.sigmoid(linear('gate',q))*(6*(f-.375)))
        c=z[:,CARRIER]
        norm=np.sqrt(np.mean(z*z,axis=1)+p.config.rms_eps)
        alpha=c/norm
        g=2.5*alpha-62
        if key=='base':
            # On these exact inputs all columns from 34 onward are immutable under the new edit rule.
            keep=z[:,34:].astype('f8')
            lower=np.sqrt((keep*keep).sum(1)/1024+p.config.rms_eps)*.999
            bound=float((abs(c)/lower).max())*1.0001
            near=z[:,1008:1013]
            ulp=float(abs(np.spacing(near)).min())
            cap=float(128*np.exp(2.5*bound-62+.02))
            need(bound<10 and cap<ulp/4,'numeric isolation')
            protection=dict(columns=[0,34],lower=float(lower.min()),max_normalized=bound,
                            min_spacing=ulp,max_change=cap)
            # Counterexample to a stronger statement allowing any int from -12 to 12
            # in all first-layer rows. This is outside the typed application layouts.
            unit=p.config.effective_residual_scale*6*(r.flow(np.array([[[.55]]]),np.zeros((1,1,1)))[0,0,0]-.375)*r.sigmoid(12.)
            adversary=np.rint(-offset[0,:1017]/unit)
            adversary[CARRIER]=12
            v=offset[0].copy()
            gate0=r.sigmoid(linear('gate',q[:1]))[0,7]
            v[:1017]+=adversary*(p.config.effective_residual_scale*6*(f[0,7]-.375)*gate0)
            v[1017:]=z[0,1017:]
            norm2=np.sqrt((v*v).mean()+p.config.rms_eps)
            c2=float(v[CARRIER]/norm2)
            bad=dict(lo=float(adversary.min()),hi=float(adversary.max()),norm=float(norm2),
                     normalized=c2,gate=float(r.sigmoid(2.5*c2-62)))
            need(-12<=bad['lo'] and bad['hi']<=12,'table')
        layers.append(dict(name=key,n=len(c),carrier=[float(min(c)),float(max(c))],min_norm=float(min(norm)),
            normalized=[float(min(alpha)),float(max(alpha))],gate=[float(min(g)),float(max(g))],
            largest=float(np.max(r.sigmoid(g))),margin=float(.25-max(c)/G)))
    detail={}
    for dtype in ['f4','f8']:
        v=np.full((1,24,1),float(DSTAR),dtype=dtype)
        a=6*(r.flow(v,np.full_like(v,10))[0,:,0]-.375)
        detail[dtype]=dict(baseline=float(a[0]),change=float(a[0]*G/-.62718344),next=float(a[1]*G/-.62718344))
    return dict(layers=layers,precision=detail,protection=protection,wide=bad)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
