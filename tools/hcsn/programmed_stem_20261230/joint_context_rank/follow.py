"""Paired readouts on new positions, with a checked one-literal change in the executable."""
from pathlib import Path
import sys,json,tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import fresh,score
from score import ARMS,sha,run,h,check,design
def inspect16(x,scores):
    active=x[:,40]>0
    assert np.all(active==np.isin(x[:,39],[2,3,4]))
    assert np.all((x[:,40]>=0)&(x[:,40]<=1+1.e-10))
    inside=x[:,41]==1
    ref=x[:,11]
    u=x[:,40]
    a,b,r=x[:,50:53].T
    assert (a>=b).all() and (a>=r).all()
    m1=x[active,43]
    dead=a[active]-b[active]
    assert np.max(np.abs(m1-dead/(dead+b[active]/u[active])))<1.e-11
    dead=a[active]-r[active]
    assert np.max(np.abs(x[active,47]-dead/(dead+0.5*(r[active]/u[active]+x[active,53]))))<1.e-11
    trace={}
    accrual=1+np.arange(1,len(x)+1)/65536
    for k,name in enumerate(ARMS[6:]):
        j=6+k
        d,action,c,f,hits=x[:,57+5*k:62+5*k].T
        vote=46 if name=='rank4_free' else 42
        top=54 if vote==46 else 56 if name=='wild' else 55
        amount=0.50 if name=='wild' else 0.25
        cap=np.minimum(-np.expm1(-0.5*(np.r_[1.,c[:-1]]+1./65536)),(np.r_[1.,f[:-1]]+1./65536)/8.) if name!='wild' else np.ones(len(x))
        cap=np.maximum(cap,0.)
        should=active&inside&(cap>=amount)&(x[:,vote+1]<amount)&(x[:,top]==x[:,vote])
        if name=='bg':should[:]=False
        if name=='dual':should&=np.r_[16,hits[:-1]]>0
        if name in ['dual','dual_free','rank4_free']:should&=x[:,vote+2]==1
        if name in ['dual','dual_free','rank4_free','four_free']:should&=x[:,vote+3]==1
        assert np.array_equal(action,should.astype(float))
        assert np.array_equal(x[:,3*j+2],np.where(should,x[:,vote],ref))
        expected=np.where(inside,0.5*x[:,43],1.)
        expected=np.where(should,amount,np.minimum(0.0625,np.minimum(expected,cap)))
        expected[~active]=0.
        assert np.max(np.abs(d-expected))<1.e-11
        offset=scores[:,j]-scores[:,3]
        delta=np.cumsum(offset,axis=0)
        assert np.array_equal(hits,16+delta[:,2])
        errors=[np.max(np.abs(accrual-delta[:,z]-bal)) for z,bal in enumerate((c,f))]
        assert max(errors)<1.e-7
        if name=='dual':assert hits.min()>=0
        if name!='wild':
            assert min(c.min(),f.min())>=-1.e-7
            assert np.max(offset[:,0]+np.log1p(-d))<1.e-11
            assert np.max(offset[:,1]-4*d)<1.e-11
        mult=1.-d
        novel=x[:,39]==4
        mult[novel]+=d[novel]/u[novel]
        checkmask=~should if name=='rank4_free' else np.ones(len(x),bool)
        assert np.max(np.abs((offset[:,0]+np.log(mult))[checkmask]))<1.e-10
        trace[name]=dict(max_prefix_delta_loss=delta[:,:2].max(axis=0).tolist(),min_prefix_delta_hits=int(delta[:,2].min()),
            min_wallet=[float(v.min()) for v in [c,f,hits]],max_residual=list(map(float,errors)),
            action=int(should.sum()),hits_limit_sites=int((np.r_[16,hits[:-1]]<1).sum()),
            totals=delta[-1].tolist(),switches_inside_U=int((should&(x[:,vote]!=x[:,42])).sum()))
    return trace

def check_variant():
    # This check covers every line of the independent ledger oracle.
    old=(D/'score.py').read_text()
    old=old[old.index('def inspect_loss'):old.index('def pairs')]
    new=(D/'follow.py').read_text()
    new=new[new.index('def inspect16'):new.index('def check_variant')]
    assert old.count('0.125')==1
    assert old.replace('def inspect_loss','def inspect16').replace('0.125','0.0625')==new

def inspect_and_pair(x,stats):
    assert np.array_equal(x[:,15:18],x[:,18:21])
    return inspect16(x,stats)

def narrow(stage):
    source=(stage/'switch.rs').read_text()
    assert source.count('0.125_f64')==1
    variant=source.replace('0.125_f64','0.0625_f64')
    (stage/'switch').rename(stage/'wide')
    design.build(stage,variant,'switch')
    return dict(wide=sha(source.encode()),narrow=sha(variant.encode()))

def compare(stage,seq,plan,books,narrow_result):
    # Re-run the original program unchanged, feeding it the same raw bytes.
    (stage/'switch').rename(stage/'small')
    (stage/'wide').rename(stage/'switch')
    try:
        raw,timing=score.evaluate(stage,seq,'control')
    finally:
        (stage/'switch').rename(stage/'wide')
        (stage/'small').rename(stage/'switch')
    assert np.isfinite(raw).all()
    y=np.frombuffer(seq,'u1')
    stats=raw[:,:39].copy().reshape(-1,len(ARMS),3)
    stats[:,:,2]=stats[:,:,2]==y[:,None]
    audit=score.inspect_loss(raw,stats)
    score.judge.np=np
    score.judge.NAMES=ARMS
    h.editions.BOOKS=books
    tag,_=score.judge.groups(raw[:,np.r_[0:30,39]],seq,plan,(stage/'base').read_bytes(),stats)
    old={a:run.metrics(stats[:,j]) for j,a in enumerate(ARMS)}
    old_new={a:run.metrics(stats[tag==4,j]) for j,a in enumerate(ARMS)}
    for a in ARMS[:6]:
        assert old[a]==narrow_result['scores'][a] and old_new[a]==narrow_result['novel'][a]
    return dict(trace=sha(raw.tobytes()),scores=old,novel=old_new,accounts=audit),timing

def main(work,out):
    global np
    identity=score.seal()
    check_variant()
    body=(D/'FOLLOWUP_SOURCE.sha256').read_bytes()
    for line in body.decode().splitlines():
        ref,n=line.split()
        assert n==Path(n).name
        check(D/n,ref)
    reg=json.loads((D/'FOLLOWUP_REGISTER.json').read_bytes())
    assert reg==fresh.register(work/'joint_context_rank/new')
    books=tuple(map(int,reg['books']))
    out.mkdir()
    values={}
    timing={}
    with tempfile.TemporaryDirectory(dir=work/'joint_context_rank') as tmp:
        stage=Path(tmp)
        projection=score.build(work,stage)
        np=score.np=h.inputs.np
        executables=narrow(stage)
        for label,plan in zip('CD',reg['streams'],strict=True):
            seq=score.stream(work,reg,plan)
            origin=score.inspect_loss
            score.inspect_loss=inspect_and_pair
            try:
                result,parts,cost=score.score(stage,work,plan,seq,books)
            finally:
                score.inspect_loss=origin
            assert result['scores']['bg']==result['scores']['bounded_s']
            assert result['novel']['bg']==result['novel']['bounded_s']
            result['original_wide'],cost['original_wide']=compare(stage,seq,plan,books,result)
            result['parts']=run.write(out,'PARTS_'+label+'.json',parts)
            values[label]=result
            timing[label]=cost
        run.write(out,'FOLLOWUP_RESULTS.json',dict(source=sha(body),first=identity,programs=executables,projection=projection,streams=values))
        run.write(out,'FOLLOWUP_TIMING.json',timing)
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('WORK_ROOT NEW_DIR')
    main(*[Path(x).resolve() for x in sys.argv[1:]])
