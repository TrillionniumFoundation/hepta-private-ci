"""Frozen address, short-prefix and reversible one-row tests on both tiers."""
import json,sys,math
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from field import Field,Reduced,Direct,events,check,h,DT,C,ETA,HEADS,HERE,latest
from causal import Net,stats,costs,ROLES


def verdict(y,ref,ids,g):
    assert y.dtype==DT and y.shape==ref.shape==(len(ids),C) and np.isfinite(y).all()
    valid=ids<g.I
    accepted=abs(y).min(1)>=.90
    diff=((y>0)!=(ref>0))&valid[:,None]
    ok=valid&accepted&~diff.any(1)
    counts=diff.reshape(-1,7,4).sum((0,2))
    return dict(correct=int(ok.sum()),wrong=int((valid&accepted&~ok).sum()),
        rejected=int((valid&~accepted).sum()),wrongBitSigns=int(diff.sum()),
        headErrors=dict(zip(HEADS,map(int,counts),strict=True)),spurious=int((~valid&accepted).sum()),
        low=float(abs(y[valid]).min(initial=2)),illegalPeak=float(abs(y[~valid]).max(initial=0)),
        maxAbsDiff=float(abs(y-ref).max()))


def perfect(m,n):
    assert m['correct']==n and m['low']>.90 and m['illegalPeak']<.01 and not m['spurious']


def stream(g,fn,ids,batch):
    result=np.empty((len(ids),C),DT)
    for i in range(0,len(ids),batch):
        x=events(g,ids[i:i+batch])
        check(g,x)
        result[i:i+batch]=fn(x)
    return result


def changes(a,b):
    assert a.dtype==b.dtype and a.shape==b.shape
    return dict(scalars=int((a!=b).sum()),bytes=int((np.frombuffer(a.tobytes(),'u1')!=
                np.frombuffer(b.tobytes(),'u1')).sum()))


def prefix_cases(f):
    g=f.g
    layer,a,b=np.indices((g.L,g.N,g.N))
    mask=a!=b
    layer,a,b=layer[mask],a[mask],b[mask]
    # Symmetric slot choice forces exchanged-source sequences to share both queries.
    slot=(23*layer+67*(a+b)+3)%128
    ids=layer*g.W+128*b+slot
    before=layer*g.W+128*a+slot
    target=f.content.reshape(-1,C)[ids]
    different=(target!=f.content.reshape(-1,C)[before]).any(1)
    first,last=events(g,before),events(g,ids)
    s,q=first[:,:1],last[:,1:]
    t=last[:,:1]
    old=q.copy()
    old[:,:,20]*=-1
    newer=q.copy()
    newer[:,:,21]*=-1
    cases=dict(oldQuery=[s,old,t,q],sourceOnly=[s,t,q],intrusion=[s,t,old,q],gap=[s,old,t,newer,q])
    return ids,b,different,target,cases


def prefix(f,tied,dense,reduced,table):
    g=f.g
    ids,b,different,target,cases=prefix_cases(f)
    reports={}
    for kind,parts in cases.items():
        x=np.concatenate(parts,axis=1)
        check(g,x)
        assert np.array_equal(latest(g,x)[0],b)
        options={arm:tied.forward(x,arm,skip=True) for arm in ROLES[:4]}
        options.update(reduced=reduced(x),resetReduced=reduced(x,reset=True),direct=table(x))
        raw=options['reduced']
        options['postHocCap']=np.where(abs(raw).max(1,keepdims=True)<=1.1,raw,0)
        # A fixed previous-position policy has no valid adjacent source after intrusion.
        prev=x[:,-2]
        adjacent=((prev@g.source.astype(DT).T)>.5).any(1)
        options['adjacentTable']=np.where(adjacent[:,None],options['direct'],0)
        out={}
        for name,y in options.items():
            m=verdict(y,target,ids,g)
            if name in ('role_age','resetReduced','direct'):
                perfect(m,len(ids))
            out[name]=[m['correct'],m['wrong'],m['rejected']]
        # Dense and tied expansion check on a fixed, nonidentical slice for each arm.
        ix=np.linspace(0,len(x)-1,24,dtype=int)
        gap=0.
        for arm in ROLES[:4]:
            for net in (dense,tied):
                y=net.forward(x[ix],arm,full=True)
                gap=max(gap,float(abs(y-options[arm][ix]).max()))
                assert np.array_equal(abs(y).min(1)>=.9,abs(options[arm][ix]).min(1)>=.9)
        assert gap<1e-4
        mask=(abs(raw).min(1)>=.9)&((raw>0)!=(target>0)).any(1)
        tag,freq=np.unique(ids[mask]//g.W,return_counts=True)
        reports[kind]=dict(events=len(parts),outcomes=out,maxExpansionGap=gap,
            wrongByTag=dict(zip(map(str,tag),map(int,freq),strict=True)),
            wrongAllZeroTarget=int((target[mask]<0).all(1).sum()),
            wrongAllPositivePrediction=int((raw[mask]>0).all(1).sum()),
            wrongMaxAbsFloor=float(abs(raw[mask]).max(1).min()) if mask.any() else None)
    assert int(different.sum())%2==0
    return dict(n=len(ids),minimumWrongOrRejectForSwapInvariant=int(different.sum()//2),
                columns=['correct','wrong','rejected'],expandedPerCondition=24,byPrefix=reports)


def edit(f,tied,dense,reduced,direct,packed):
    g=f.g
    lex=(HERE.parent/'confluence/VOCAB.json').read_bytes()
    assert h(lex)=='9fcc6501e6688a7ecce64d42ddacea155286879405ed377fa180c61e19a068dc'
    names=json.loads(lex)['words']
    oldslot=names.index(['en','alarm'])
    newslot=names.index(['en','calendar'])
    assert oldslot==4 and newslot==30
    layer=21
    ix=g.W*layer+oldslot
    target=f.content[layer].reshape(g.W,C).copy()
    delta=target[newslot].astype('f8')-target[oldslot]
    target[oldslot]=target[newslot]
    before=f.content[layer].reshape(g.W,C)
    assert np.count_nonzero(delta)>0
    ids=g.W*layer+np.arange(g.W)
    metrics={}
    for name,reader in [('tied',tied),('dense',dense),('direct',direct),('packed',packed)]:
        changed=reader.payload
        old=changed.copy()
        if name=='packed':
            # Apply only the byte masks of flipped bits.
            bits=ix*C+np.flatnonzero(delta)
            np.bitwise_xor.at(changed,bits//8,(1<<(bits%8)).astype('u1'))
        else:
            changed[ix,delta!=0]=target[oldslot,delta!=0]
        diff=changes(old,changed)
        y=stream(g,reader,ids,48 if name=='dense' else 512)
        perfect(verdict(y,target,ids,g),g.W)
        assert np.array_equal(np.flatnonzero(((y>0)!=(before>0)).any(1)),[oldslot])
        diff['rechecked']=len(ids)
        changed[:]=old
        assert np.array_equal(old,changed)
        assert np.array_equal(reader(events(g,[ix]))>0,before[[oldslot]]>0)
        metrics[name]=diff
        del old
    # Apply the corresponding update to real F32 out.weight columns in RAM.
    # Reconstruct the blend basis from the physical seven heads and use the
    # fixed source inverse. No checkpoint writes or target-file reloads.
    block=f.tensor(f'blocks.{layer}.out.weight')
    original=h(block.tobytes())
    pos=oldslot+128*np.arange(g.N)
    backup=block[:,pos].copy()
    amp=(g.scale*g.inv[:,0,None])*delta
    update=(f.reader.astype('f8').T*ETA)@amp.T
    block[:,pos]=(backup.astype('f8')+update).astype(DT)
    physical=changes(block[:,pos],backup)
    physical['columns']=len(pos)
    assert h(block.tobytes())!=original
    new=f.contract(block)
    contracted=changes(new,reduced.payload[layer])
    baseline=stream(g,reduced,ids,512)
    reduced.payload[layer]=new
    updated=stream(g,reduced,ids,512)
    diff=verdict(updated,target,ids,g)
    perfect(diff,g.W)
    changed=np.flatnonzero(((baseline>0)!=(updated>0)).any(1))
    assert np.array_equal(changed,[oldslot])
    drift=abs(updated-baseline)
    drift[oldslot]=0
    block[:,pos]=backup
    assert h(block.tobytes())==original
    reduced.payload[layer]=f.contract(block)
    assert np.array_equal(reduced.payload,f.kernel)
    assert np.array_equal(stream(g,reduced,ids,512),baseline)
    return dict(layer=layer,slot=oldslot,copyFrom=newslot,flips=int(np.count_nonzero(delta)),
                changedRows=len(changed),physical=physical,contracted=contracted,readers=metrics,
                layerRetested=g.W,otherScoreChanges=int(np.count_nonzero(drift)),
                peakOtherScoreChange=float(drift.max()),changedMin=diff['low'],rollback=True)


def run(folder,key):
    f=Field(folder,key)
    g=f.g
    tied,dense=Net(f),Net(f,True)
    reduced=Reduced(f)
    direct=Direct(f)
    packed=Direct(f,True)
    assert np.array_equal(tied.payload,dense.payload)
    assert all(v.payload.size==g.I*C for v in (reduced,tied,dense,direct))
    params=dict(dense=stats(dense.w.values()),tied=stats(tied.w.values()),
                reduced=stats((reduced.payload,reduced.drive,reduced.gate,reduced.coeff)),
                direct=stats((direct.payload,)),packed=dict(bytes=packed.payload.nbytes,
                digest=h(packed.payload.tobytes())))
    # No reference-file reads until all models have been constructed.
    ref=f.reference()
    ids=np.arange(len(ref))
    outputs={}
    for name,reader in [('tiedSkip',tied),('reduced',reduced),('direct',direct),('packed',packed)]:
        y=stream(g,reader,ids,1024)
        outputs[name]=verdict(y,ref,ids,g)
        perfect(outputs[name],g.I)
        outputs[name]['removedByCap']=int((abs(y[:g.I]).max(1)>1.1).sum())
    probes,gold=f.probes()
    sample={}
    sparse=stream(g,tied,probes,128)
    for name,reader in [('dense',dense),('tied',tied)]:
        y=stream(g,lambda x:reader.forward(x,full=True),probes,48)
        m=verdict(y,gold,probes,g)
        perfect(m,g.L*g.N)
        m['skipGap']=float(abs(y-sparse).max())
        assert m['skipGap']<1e-4
        sample[name]=m
    for arm in ROLES:
        y=stream(g,lambda x:tied.forward(x,arm,skip=True),probes,256)
        m=verdict(y,gold,probes,g)
        if arm not in ('no_value','no_key'):
            perfect(m,g.L*g.N)
        sample[arm]=m
    seq=prefix(f,tied,dense,reduced,direct)
    update=edit(f,tied,dense,reduced,direct,packed)
    assert stats(dense.w.values())==params['dense'] and stats(tied.w.values())==params['tied']
    assert stats((direct.payload,))==params['direct'] and h(packed.payload.tobytes())==params['packed']['digest']
    assert np.array_equal(reduced.payload,f.kernel)
    base=f.content[:30,:16].copy()
    evidence=dict(manifest=f.ref['manifest'],tensorCount=len(f.used),
                  touchedPayloadBytes=sum(4*f.catalog[n]['numel'] for n in f.used),
                  maxRecoveredDrift=f.distance,originalParameters=f.ref['counts']['parameter_scalars'],
                  originalSharedChunkParameters=f.ref['unique_chunk_scalars'],
                  bitDigest=h((f.content>0).astype('u1').tobytes()),payloadCount=g.I*C)
    return base,dict(source=evidence,parameters=params,denseMAC=costs(g,True),tiedMAC=costs(g,False),
        legal=g.I,illegal=len(ids)-g.I,allPairs=outputs,denseProbeCount=len(probes),
        onExistingProbes=sample,shortPrefixes=seq,edit=update)


if __name__=='__main__':
    data={}
    shared=[]
    for key in ('05','10'):
        a,report=run(Path(sys.argv[1]),key)
        shared.append(a)
        data[key]=report
    assert np.array_equal(*shared)
    data['inherited']=dict(rows=shared[0].size//C,identical=True)
    print(json.dumps(data,sort_keys=True,indent=2))
