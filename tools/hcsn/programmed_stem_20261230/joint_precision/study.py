"""Stream all physical blocks once per tier. Quantize, promote, project and probe in F32."""
from pathlib import Path
from hashlib import sha256
import sys,json,math
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from storage import (Store,METHODS,DT,C,ASK,ETA,bank,sig,h,quant,formats,measure,
                     compact_output,encode)


def norm(x):
    return x/np.sqrt(np.mean(x*x,axis=1,keepdims=True)+np.float32(1.e-6))


def probes(st):
    g=st.g
    initial=np.arange(g.N)
    ix=list(((initial*11+5)%g.L)*g.W+initial*128+(initial*17+3)%128)
    ix.extend(29*g.W+i for i in (0,810,811,812,1500,2047,g.W-1))
    ix.extend([g.I,g.I+1,g.W*g.numtypes-1,0,g.W-1,g.I-1])
    stress={}
    # Input/head leakage only. No label is consulted for this subset.
    qm=g.pairs(np.arange(g.numtypes)*g.W)[g.numtypes:]
    queries=np.repeat(qm,128,axis=0)
    queries[:,ASK]=np.tile(bank.CODES,(g.numtypes,1))
    for mode in ('f16','bf16','i8'):
        lift,reader,_=st.endpoints(mode)
        leak=(queries@lift.T)@reader.T
        score=abs(leak).max(1)
        loc=[]
        for start,end in ((0,g.L),(g.L,g.numtypes)):
            n=int(score[start*128:end*128].argmax()+start*128)
            position=n//128*g.W+n%128
            loc.append(position)
            ix.append(position)
        stress[mode]=loc
    return np.unique(ix),stress


def expand(w,kind):
    # Preserve the actual physical dimensions for every dense matrix multiply.
    return np.tile(w,(kind,1)) if kind else np.repeat(w,128,axis=0)


class Execution:
    """One common numerical trunk per identical input map and restored core."""
    def __init__(self,store,mode,ids):
        g=self.g=store.g
        self.lift,_,_=store.endpoints(mode)
        self.src=norm(g.source.astype(DT)@self.lift.T)
        self.states=[g.pairs(ids)@self.lift.T]
        self.heads={}


    def add(self,store,name):
        g=self.g
        p,r,trace=store.endpoints(name)
        assert np.array_equal(p,self.lift)
        raw=np.empty((g.numtypes,g.W,C),DT)
        self.heads[name]=dict(reader=r,scores=raw,correct=trace)
        for i in range(g.L,g.numtypes):
            q=g.pairs(i*g.W+np.arange(128))[128:]@self.lift.T
            raw[i]=np.tile(q@r.T,(g.N,1))

    def project(self,i,pars,base,child):
        g=self.g
        x=g.pairs(i*g.W+np.arange(128))[128:]@self.lift.T
        z=norm(x)
        d,db=pars['drive']
        t,tb=pars['time']
        w,bias=pars['gate']
        b=a=np.full((g.N,g.N),.5,DT)
        b,a=bank.step(self.src@d.T+db,.05+.95*sig(self.src@t.T+tb),b,a)
        b,a=bank.step((z@d.T+db)[None],(.05+.95*sig(z@t.T+tb))[None],b[:,None,:],a[:,None,:])
        u=6*(b-.375)
        gate=sig(z@w.T+bias)
        for arm in self.heads.values():
            r=arm['reader']
            leak=x@r.T
            for patch,out in enumerate((base,child)):
                if out is None:
                    continue
                kernel=(r@out*np.float32(1/math.sqrt(g.L))).reshape(C,g.N,128)
                y=np.einsum('iqs,qj,csj->iqc',u,gate,kernel,optimize=True)+leak[None]
                assert y.dtype==DT and np.isfinite(y).all()
                if patch:
                    arm['changed']=y.reshape(g.W,C)
                else:
                    arm['scores'][i]=y.reshape(g.W,C)

    def dense(self,i,pars,base,child):
        g=self.g
        next_states=[]
        for y in self.states:
            def linear(key):
                w,b=pars[key]
                repeats=g.N if key=='gate' else 0
                expanded=expand(w,repeats)
                bias=np.tile(b,repeats) if repeats else np.repeat(b,128)
                return z@expanded.T+bias
            z=norm(y)
            drive=linear('drive')
            dt=.05+.95*sig(linear('time'))
            mix=sig(linear('gate'))
            m=len(y)//2
            a=b=np.full((m,g.W),.5,DT)
            for rows in (slice(0,m),slice(m,None)):
                b,a=bank.step(drive[rows],dt[rows],b,a)
                mix[rows]*=6*(b-.375)
            for out in (base,child):
                if out is not None:
                    value=y+np.float32(1/math.sqrt(g.L))*(mix@out.T)
                    assert np.isfinite(value).all() and value.dtype==DT
                    next_states.append(value)
        self.states=next_states
        assert len(self.states)==1+(i>=29)


def stats(y,t,ref,index,g):
    ok=index<g.I
    truth=t.reshape(g.I,C)[index[ok]]
    a=y[ok]
    b=y[~ok]
    sign=(a>0)!=truth
    valid=abs(a).min(1)>.90
    hi=abs(b).max(1)
    lo=abs(b).min(1)
    assert a.dtype==DT and b.dtype==DT and np.isfinite(y).all()
    magnitude=np.where(truth,a,-a)
    # Diagnostics added after the original pass: inspect the weakest retained rows.
    local=np.flatnonzero(~valid)
    return dict(validRows=len(a),low=float(magnitude.min()),weakBits=int((magnitude<=.90).sum()),
        firstRejected=index[ok][local[:8]].tolist(),weakest=int(index[ok][magnitude.min(1).argmin()]),
        wrongBits=int(sign.sum()),correct=int((valid&~sign.any(1)).sum()),
        wrongAccepted=int((valid&sign.any(1)).sum()),rejected=int((~valid).sum()),
        invalidRows=len(b),illegalPeak=float(hi.max()),illegalViolation=int((hi>=.01).sum()),
        illegalAccepted=int((lo>.90).sum()),illegalBestMin=float(lo.max()),
        referenceDrift=measure(y-ref.reshape(-1,C)[index]),scores=h(y.tobytes()))


def result(st,execs,ids,stress,compact):
    g=st.g
    labels=[st.version(parent) for parent in (True,False)]
    original=labels[0][0]
    changed=labels[1][0]
    outside=np.ones((g.W,C),bool)
    outside[811:2048]=False
    truth=original[29]!=changed[29]
    assert int(truth.sum())==st.patch['flips'] and not truth[outside].any()
    assert not original[29,811:2048].any()
    assert sum(np.count_nonzero(original[i]!=changed[i]) for i in range(g.L) if i!=29)==0
    versions={}
    for trunk in execs.values():
        for name,arm in trunk.heads.items():
            y=arm['scores']
            p=arm['changed']
            old=y[29].copy()
            got=(old>0)!=(p>0)
            edit=dict(missed=int((~got&truth).sum()),extra=int((got&~truth).sum()),
                outsideFlips=int(got[outside].sum()),outsidePeak=measure((p-old)[outside]),
                editedMargin=float(np.where(changed[29],p,-p)[truth].min()))
            size,patch=st.costs(name)
            rec=dict(storageBytes=size,overlayBytes=patch,overlap=arm['correct'],edit=edit)
            for j,tag in enumerate(('base','child')):
                t,ref=labels[j]
                if j:
                    y[29]=p
                probe=(trunk.states[j]@arm['reader'].T)[len(ids):]
                dense=stats(probe,t,ref,ids,g)
                project=stats(y.reshape(-1,C),t,ref,np.arange(len(y)*g.W),g)
                gap=measure(probe-y.reshape(-1,C)[ids])
                rec[tag]=dict(project=project,dense=dense,gap=gap)
            versions[name]=rec
            del arm['scores']
    return dict(tier=g.size,manifest=st.ref['manifest'],source=st.patch['parent_image'],
                overlay=st.patch['overlay'],target=st.patch['image'],tensors=len(st.used),
                probeIds=ids.tolist(),selectedFromLeakage=stress,requiredFlips=int(truth.sum()),
                compact=compact,results=versions)


def run(folder,code):
    store=Store(folder,code)
    g=store.g
    ids,stress=probes(store)
    groups={}
    for mode in METHODS:
        core,ip,_=formats(mode)
        group='compact' if mode=='compact' else (core,ip)
        if group not in groups:
            groups[group]=Execution(store,mode,ids)
        groups[group].add(store,mode)
    compact=dict(rank=C,fullPeak=0.,peakRelativeColumnNorm=0.)
    blocks=sha256()
    overlay=sha256()
    count=0
    for x in (store.lift,store.read):
        blocks.update(x.tobytes())
        count+=x.nbytes
    for i in range(g.L):
        pars,base,child=store.layer(i)
        for core in ('f32','f16','bf16','i8','compact'):
            if core=='compact':
                q={}
                for k,(w,b) in pars.items():
                    q[k]=tuple(quant(x,'f16') for x in (w,b))
                    if k=='gate' or i==0:
                        for x in (w,b):
                            arr=encode(x,'f16')
                            blocks.update(arr.tobytes())
                            count+=arr.nbytes
                a,c=compact_output(store.blend,base)
                blocks.update(c.tobytes())
                count+=c.nbytes
                if child is not None:
                    z,d=compact_output(store.blend,child)
                    overlay.update(d.tobytes())
                else:
                    z=None
                for mat,recon in ((base,a),(child,z)):
                    if mat is None:
                        continue
                    delta=abs(recon-mat)
                    compact['fullPeak']=max(compact['fullPeak'],measure(delta))
                    r=(np.linalg.norm(delta,axis=0)/np.linalg.norm(mat,axis=0)).max()
                    compact['peakRelativeColumnNorm']=max(compact['peakRelativeColumnNorm'],float(r))
                models=[groups[core]]
            else:
                q={k:tuple(quant(x,core) for x in pair) for k,pair in pars.items()}
                a=quant(base,core)
                z=quant(child,core) if child is not None else None
                models=[group for key,group in groups.items() if key[0]==core]
            for model in models:
                model.project(i,q,a,z)
                model.dense(i,q,a,z)
            del a,z
        del base,child
    assert store.used==set(store.catalog)
    assert count==store.costs('compact')[0]
    compact.update(bytes=count,base=blocks.hexdigest(),overlay=overlay.hexdigest())
    return result(store,groups,ids,stress,compact)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True))
