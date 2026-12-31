"""Isolated author and assessor. Use only the prior six-book material and seed 2941."""
from pathlib import Path
from hashlib import sha256
import sys,os,json,tempfile,struct
D=Path(__file__).resolve().parent
A=D.parent/'joint_language_adopt'
sha=lambda b:sha256(b).hexdigest()
blob=lambda x:json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
ROUTES=('12','1342','84','2009','1661','2701')
SEED='2941'
CHECKS='a661bbe10a868d182f5354730b0954fc4116c6ae428fe89a5be73dda702b0137'
POSITIONS=(31,2079,4127,6175)
def pinned():
    manifest=(A/'SHA256SUMS').read_bytes()
    assert sha(manifest)==CHECKS
    for line in manifest.decode().splitlines():
        key,p=line.split()
        assert sha((A/p).read_bytes())==key
    sys.path.insert(0,str(A))
    global a
    import adopt as a
    assert tuple(a.NAMES)==ROUTES
    return json.loads((A/'SEALED.json').read_bytes()),json.loads((A/'RESULTS.json').read_bytes())


def setup(work,stage):
    seal,result=pinned()
    ref=a.setup(work)
    tempfile.tempdir=os.environ['TMPDIR']=str(stage)
    code,recovered=a.v.measure(work,ref)
    assert recovered==seal['projection']
    program=a.na.Native(work,stage,code)
    assert program.identity==seal['program']
    return ref,program,a.radix.Clock(code),seal,result


def author(work,stage):
    ref,k,c,seal,_=setup(work,stage)
    patches,_,record=a.branches(k,c,work)
    assert record==seal['observed']
    base=a.parent(work,SEED,ref)
    records={'root':base}
    for name in ROUTES:
        records[name]=k.combine(base,patches[name],59392)
    records['merged']=a.pooled(k,base,patches)
    for role,raw in records.items():
        model=a.Model(raw,c)
        with (stage.parent/(role+'.col')).open('xb') as f:
            f.write(model.compiled)
            f.flush()
            os.fsync(f.fileno())


def replay_heads(model,panels,wide,positions=POSITIONS):
    import numpy as np
    context=bytearray()
    qd=sha256()
    dq=sha256()
    leaders=[]
    frame=wide.frame(model)
    for panel in panels:
        x,_,n,keys=panel
        for ix in positions:
            assert n[ix]==32
            hist=int(keys[7,ix])
            context.extend(bytes([8])+hist.to_bytes(8,'little'))
            src=x[ix-31:ix+1]
            # Independent HIA program receives 32 actual prefix inputs. No successor or leader.
            buf=wide.predict(frame,np.arange(1,33),src)[-1]
            assert int(buf[258])==hist
            p=buf[:256]
            qd.update(p.tobytes())
            ranking=np.lexsort((-np.arange(255),p[:255]))
            r=np.empty(255,dtype='<u8')
            r[ranking]=np.arange(1,256)
            drive=np.zeros(256,dtype='<u8')
            drive[:255]=((p[:255]+(1<<18))>>19)+64*r
            assert int(buf[256])==int(drive.argmax())<255
            leaders.append(int(buf[256]))
            dq.update(drive.tobytes())
    return bytes(context),dict(count=len(leaders),actions=sha(bytes(leaders)),
        drives=dq.hexdigest(),q44=qd.hexdigest(),input=sha(bytes(context))),leaders


def verify(work,stage):
    ref,k,c,seal,prior=setup(work,stage)
    sys.path.insert(0,str(A))
    from audit import Wide
    assert sys.modules["audit"].__file__==str(A/"audit.py")
    wide=Wide(work,stage,k)
    assert wide.identity==json.loads((A/'AUDIT.json').read_bytes())['program']
    known=seal['models'][SEED]
    root=a.parent(work,SEED,ref)
    # Full independent counter: shift histories, then sum raw weights once. No authored table is trusted.
    shifted={n:a.shift_weights(a.select(work,n,'observe')) for n in ROUTES}
    source={'root':root}
    source.update({n:a.raw_join(root,d) for n,d in shifted.items()})
    source['merged']=a.raw_join(root,*shifted.values())
    old={s:a.chapter(work,c,ref,s) for s in ['validation','test']}
    approve={n:a.batch(c,a.select(work,n,'approve'))[0] for n in ROUTES}
    released={n:a.batch(c,a.select(work,n,'blind'))[0] for n in ROUTES}
    all_inputs=[released[n] for n in ROUTES]+[old['test']]
    rootmodel=a.Model(root,c)
    old_base=rootmodel.assess(old['validation'])['kn8']
    local_before={n:rootmodel.assess(approve[n])['kn8'] for n in ROUTES}
    assert old_base==known['validation']['before']
    ret=prior['models'][SEED]['retention']
    summary={}
    probes={}
    leaders={}
    for role,raw in source.items():
        model=a.Model(raw,c)
        expected=(known['parent'] if role=='root' else known['pooled'] if role=='merged'
                  else known['books'][role]['image'])
        assert model.identity==expected
        assert model.compiled==(stage.parent/(role+'.col')).read_bytes()
        if role in ROUTES:
            gate=model.assess(approve[role])['kn8']
            rec=known['books'][role]
            assert rec['candidate']['kn8']==gate and rec['prior']['kn8']==local_before[role]
            change=a.difference(gate,local_before[role])
            passed=change['brier']<=-.001 and change['nll']<=0
            assert passed==rec['approved'] and passed
            report=dict(delta=change,old_unchanged_by_scope=True)
            inputs=[released[role]]
        elif role=='merged':
            gates=[model.assess(approve[n])['kn8'] for n in ROUTES]
            assert all(g==known['books'][n]['pooled'] for n,g in zip(ROUTES,gates))
            deltas=[a.difference(g,local_before[n]) for n,g in zip(ROUTES,gates)]
            old_new=model.assess(old['validation'])['kn8']
            assert old_new==known['validation']['after']
            oldgap=a.difference(old_new,old_base)
            passed=(all(max(d['brier'],d['nll'])<=0 for d in deltas)
                and sum(g['brier'] for g in deltas)<=-.006
                and oldgap['brier']<=.0001 and oldgap['nll']<=.001)
            assert passed==known['policy']['approved'] and passed
            hold=model.assess(old['test'])['kn8']
            assert hold==ret['pooled_force']
            report=dict(books=a.means(deltas),validation=oldgap,forced_old=a.difference(hold,ret['frozen']))
            inputs=all_inputs
        else:
            hold=model.assess(old['test'])['kn8']
            assert hold==ret['frozen']==ret['routed']
            report=dict(locked=hold['distribution'],count=hold['count'])
            inputs=all_inputs
        context,controls,leaders[role]=replay_heads(model,inputs,wide)
        assert len(context)==9*controls['count']
        (stage.parent/(role+'.in')).write_bytes(context)
        labels=(*ROUTES,'old') if role not in ROUTES else (role,)
        probes[role]={}
        for label,data in zip(labels,inputs,strict=True):
            extra,measurement,_=replay_heads(model,[data],wide,(95,))
            (stage.parent/(role+'-'+label+'.extra')).write_bytes(extra)
            probes[role][label]=measurement
        summary[role]=dict(image=expected['kn8'],raw=expected['raw'],receipt=controls,gate=report)
    differences={n:sum(x!=y for x,y in zip(leaders[n],leaders['root'][4*i:4*i+4]))
                 for i,n in enumerate(ROUTES)}
    differences['merged']=sum(a!=b for a,b in zip(leaders['root'],leaders['merged']))
    return dict(probes=probes,frozen=CHECKS,seed=SEED,sources=summary,sample_changes=differences,
                replay=True,protected_old=summary['root']['gate']['locked'],positions=POSITIONS)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:raise SystemExit(2)
    mode,work,stage=sys.argv[1:]
    path=Path(stage).resolve()
    assert path.is_relative_to(D)
    path.mkdir()
    if mode=='author':
        author(Path(work),path)
    elif mode=='verify':
        print(blob(verify(Path(work),path)).decode())
    else:raise SystemExit(1)
