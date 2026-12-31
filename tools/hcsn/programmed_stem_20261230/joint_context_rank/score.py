"""Offline scoring and independent causal checks for the registered switch study."""
import os,sys,json,struct,tempfile,time,resource,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import volumes,design
from design import h,check,sha,run
import judge
ARMS='pool near growing share10 unbound_s bounded_s bg dual dual_free four_free any_free wild rank4_free'.split()
CATEGORIES=judge.CATEGORIES
FIELDS=['n','nll','brier','accuracy']
STOPS=judge.STOPS
def seal():
    raw=(D/'SOURCE.sha256').read_bytes()
    for line in raw.decode().splitlines():
        digest,name=line.split()
        assert Path(name).name==name
        check(D/name,digest)
    return sha(raw)

def stream(work,reg,plan):
    buf=bytearray()
    for piece in plan['pieces']:
        item=str(piece['title'])
        raw=check(work/'joint_context_rank/new'/(item+'.txt'),reg['books'][item]['sha256'])
        b=volumes.book(raw)[piece['lo']:piece['hi']]
        assert sha(b)==piece['digest'] and len(buf)==piece['t']
        buf.extend(b)
    assert len(buf)==196608 and sha(buf)==plan['stream_sha256']
    return bytes(buf)

def build(work,temp):
    project,base=design.prepare(work,temp)
    head=base.split('struct Forecast')[0].replace('const WIDTH: usize = 48;', 'const WIDTH: usize = 92;')
    design.build(temp,head+(D/'switch.rs').read_text(),'switch')
    return project

def evaluate(temp,seq,mode):
    start=time.monotonic()
    cost=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=subprocess.run([temp/'switch',mode],input=seq,cwd=temp,stdout=subprocess.PIPE,check=True,timeout=600)
    then=resource.getrusage(resource.RUSAGE_CHILDREN)
    assert len(result.stdout)==len(seq)*92*8
    used=(then.ru_utime+then.ru_stime)-(cost.ru_utime+cost.ru_stime)
    timing=dict(wall_s=time.monotonic()-start,cpu_s=used,trace_bytes=len(result.stdout))
    return np.frombuffer(result.stdout,'<f8').reshape(-1,92),timing

def inspect_loss(x,scores):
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
        expected=np.where(should,amount,np.minimum(0.125,np.minimum(expected,cap)))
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

def pairs(count,selector,ix=3):
    if not np.any(selector):return {}
    out={}
    choices=count[selector]
    for i,key in enumerate(ARMS):
        v=choices[:,i]-choices[:,ix]
        out[key]=[len(v),int((v[:,2]>0).sum()),int((v[:,2]<0).sum()),float(v[:,0].sum()),float(v[:,1].sum())]
    return out

def score(temp,work,plan,seq,books):
    raw,cost=evaluate(temp,seq,'live')
    ctrl,cost_control=evaluate(temp,seq,'control')
    assert np.array_equal(raw,ctrl) and np.isfinite(raw).all()
    del ctrl
    k=16384
    tail,_=evaluate(temp,seq[:k]+b'X'*139,'control')
    assert np.array_equal(tail[:k],raw[:k])
    del tail
    old=h.execute(temp,seq,'control')
    assert np.array_equal(old[:,[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,18,19,20]],raw[:,:18])
    assert np.array_equal(old[:,30],raw[:,39])
    del old
    y=np.frombuffer(seq,'u1')
    scores=raw[:,:39].copy().reshape(-1,len(ARMS),3)
    scores[:,:,2]=(scores[:,:,2]==y[:,None])
    assert np.array_equal(scores[:,5,2],scores[:,3,2])
    baseline=run.invoke(temp,seq,'control')
    ref=run.decode(baseline)
    assert np.array_equal(ref[:,[7,8,9,17]],scores[:,:4])
    del baseline
    verified=h.inputs.snapshots(work,temp,seq,ref,points=(*STOPS,len(seq)))
    del ref
    # Reuse the independent byte-window implementation for old novelty labels.
    judge.np=np
    judge.NAMES=ARMS
    h.editions.BOOKS=books
    tag,detail=judge.groups(raw[:,np.r_[0:30,39]],seq,plan,(temp/'base').read_bytes(),scores)
    trace=inspect_loss(raw,scores)
    novel=tag==4
    assert novel.any()
    detail['contrast_fields']=['n','gains','losses','delta_sum_nll','delta_sum_brier']
    detail['vs_share10']={z:pairs(scores,tag==i) for i,z in enumerate(CATEGORIES)}
    book=np.zeros(len(seq),int)
    for p in plan['pieces']:
        book[p['t']:p['t']+p['hi']-p['lo']]=p['title']
    detail['novel_book']={str(b):judge.packed(scores,novel&(book==b)) for b in books}
    detail['novel_vs_share10']={str(b):pairs(scores,novel&(book==b)) for b in books}
    detail['global_vs_share10']=pairs(scores,np.ones(len(seq),bool))
    main={arm:run.metrics(scores[:,j]) for j,arm in enumerate(ARMS)}
    unseen={arm:run.metrics(scores[novel,j]) for j,arm in enumerate(ARMS)}
    changes=dict()
    for j,key in enumerate(ARMS):
        gap=scores[:,7]-scores[:,j]
        new_gain=int(gap[novel,2].sum())
        wins=sum(gap[novel&(book==b),2].sum()>0 for b in books)
        u=gap.sum(axis=0)
        changes[key]=dict(novel_gain=new_gain,books_up=int(wins),delta=u.tolist(),
                          primary=bool(200*new_gain>=int(novel.sum()) and wins>=4),
                          whole=bool(u[2]>0 and u[0]<=0 and u[1]<=0))
    refs=['share10','bounded_s']
    condition={field:all(changes[key][field] for key in refs) for field in ['primary','whole']}
    # Partition independent of any switch chosen by a gate.
    win=raw[:,11]==y
    outsider=raw[:,42]==y
    loose=raw[:,14]==y
    labels=[win,~win&~outsider,~win&outsider&loose,~win&outsider&~loose]
    assert np.array_equal(np.sum(labels,axis=0),np.ones(len(seq)))
    breakdown={key:int(np.sum(q&novel)) for key,q in zip(['correct','unseen_rank_miss','recover_1_16','need_more'],labels)}
    result=dict(trace=sha(raw.tobytes()),identical_live_control=True,tail_prefix=k,verified=verified,
                scores=main,novel=unseen,accounts=trace,dual_minus=changes,passed=condition,partition=breakdown)
    timing=dict(live=cost,control=cost_control,cumulative_child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return result,detail,timing

def main(work,out,old=False):
    global np
    ident=None if old else seal()
    reg=h.REG if old else json.loads((D/'REGISTER.json').read_bytes())
    if not old:assert reg==volumes.register(work/'joint_context_rank/new')
    books=tuple(map(int,reg['books']))
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=work/'joint_context_rank') as tmp:
        stage=Path(tmp)
        project=build(work,stage)
        np=h.inputs.np
        scores={}
        times={}
        for label,plan in zip('AB',reg['streams'],strict=True):
            seq=h.stream(work,plan) if old else stream(work,reg,plan)
            result,detail,timing=score(stage,work,plan,seq,books)
            result['parts']=run.write(out,'PARTS_'+label+'.json',detail)
            scores[label]=result
            times[label]=timing
            if old:break
        run.write(out,'RESULTS.json',dict(source=ident,projection=project,streams=scores))
        run.write(out,'TIMING.json',times)
if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (3,4):raise SystemExit('WORK_ROOT NEW_DIR [development]')
    if len(sys.argv)==4:assert sys.argv[3]=='development'
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),len(sys.argv)==4)
