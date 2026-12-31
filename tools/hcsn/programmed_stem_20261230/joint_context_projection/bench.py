"""Frozen comparisons on held-out G/H streams, separate from development diagnostics."""
from pathlib import Path
import sys,tempfile,resource,os,time,json,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import pilot
from pilot import h,check,sha,run,design,R
import score as prior
import judge
ARMS='pool near growing share10 unbound_s bounded_s dual group arithmetic geometric half four none ceiling'.split()
CATEGORIES=judge.CATEGORIES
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
        raw=check(work/'joint_context_projection/new'/(item+'.txt'),reg['books'][item]['sha256'])
        b=prior.volumes.book(raw)[piece['lo']:piece['hi']]
        assert sha(b)==piece['digest'] and len(buf)==piece['t']
        buf.extend(b)
    assert len(buf)==196608 and sha(buf)==plan['stream_sha256']
    return bytes(buf)


def build(work,temp):
    result,src=pilot.prepare(work,temp)
    base=(temp/'main.rs').read_text().split('struct Forecast')[0]
    original=(R/'switch.rs').read_text().replace('0.125_f64','0.0625_f64')
    design.build(temp,base.replace('const WIDTH: usize = 48;', 'const WIDTH: usize = 92;')+original,'switch')
    head=src.replace('const WIDTH: usize = 48;', 'const WIDTH: usize = 117;')
    design.build(temp,head+(D/'controller.rs').read_text(),'project')
    return result
def evaluate(temp,seq,mode):
    start=time.monotonic()
    cost=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=subprocess.run([temp/'project',mode],input=seq,cwd=temp,stdout=subprocess.PIPE,check=True,timeout=600)
    then=resource.getrusage(resource.RUSAGE_CHILDREN)
    assert len(result.stdout)==len(seq)*117*8
    used=(then.ru_utime+then.ru_stime)-(cost.ru_utime+cost.ru_stime)
    timing=dict(wall_s=time.monotonic()-start,cpu_s=used,trace_bytes=len(result.stdout))
    return np.frombuffer(result.stdout,'<f8').reshape(-1,117),timing


def inspect_loss(x,scores):
    active=x[:,53]>0
    assert np.array_equal(active,np.isin(x[:,42],[2,3,4]))
    first=x[:,11]
    inside=x[:,44]==1
    second=x[:,45]
    p=x[:,47]
    r=x[:,48]
    a=x[:,49]
    b=x[:,50]
    u=x[:,53]
    gap=(p-r)[active]
    assert (gap>=0).all()
    assert np.max(abs(x[active,46]-gap/(gap+r[active]/u[active])))<1.e-11
    gated=active&inside&(x[:,46]<.25)&(second==x[:,59])
    assert np.array_equal(gated,x[:,43].astype(bool))
    assert np.all(x[gated,54]>=np.sqrt(a[gated]*b[gated])-1.e-12)
    assert np.all(x[gated,55]>=np.sqrt(a[gated]*b[gated])-1.e-12)
    assert np.all(x[gated,58]>=1.-1.e-12)
    assert np.all(x[gated,57]>=x[gated,56])
    assert np.array_equal(first,x[:,17])
    assert np.max(np.abs(a[inside]-p[inside]*(1.-x[inside,60])))<1.e-11
    assert np.max(np.abs(b[inside]-r[inside]*(1.-x[inside,60]+x[inside,60]/u[inside])))<1.e-11
    assert np.all(a[inside]>=b[inside])
    trace={}
    accrual=1.+np.arange(1,len(x)+1)/65536
    for k,name in enumerate(ARMS[6:]):
        mark,l,m,hits,d,worst_l,worst_b=x[:,61+7*k:68+7*k].T
        nl=np.r_[1.,l[:-1]]+1./65536
        nb=np.r_[1.,m[:-1]]+1./65536
        cap=np.maximum(0.,np.minimum(-np.expm1(-0.5*nl),nb/8.))
        assert np.max(worst_l-nl)<=1.e-9 and np.max(worst_b-nb)<=1.e-9
        can=gated.copy()
        if name!='none':can &= x[:,52]==1
        if name not in ['none','four']:can &= x[:,51]==1
        skip=int((can&(b<.5*a)).sum())
        if name!='dual':can &= b>=.5*a
        if name=='ceiling':can &= a<=.5
        take=can & (cap>=.25) & (np.r_[16.,hits[:-1]]>=1.)
        assert np.array_equal(take,mark)
        assert np.array_equal(x[:,3*(6+k)+2],np.where(take,second,first))
        background=np.minimum(cap,np.where(inside,.5*x[:,46],1.))
        expected=np.where(take,.25,np.where(active,np.minimum(background,.0625),0.))
        assert np.max(np.abs(d-expected))<1.e-10
        offset=scores[:,k+6]-scores[:,3]
        assert np.max(offset[:,0]-worst_l)<1.e-10 and np.max(offset[:,1]-worst_b)<1.e-10
        delta=np.cumsum(offset,axis=0)
        assert np.array_equal(16+delta[:,2],hits)
        residual=max(np.max(np.abs(accrual-delta[:,z]-bal)) for z,bal in enumerate((l,m)))
        assert residual<1.e-7 and min(l.min(),m.min())>=-1.e-7 and hits.min()>=0
        group=(~take) if name in ('arithmetic','geometric','half') else np.ones(len(x),bool)
        corr=1.-d
        outside=x[:,42]==4
        corr[outside]+=d[outside]/u[outside]
        assert np.max(np.abs((offset[:,0]+np.log(corr))[group]))<1.e-10
        trace[name]=dict(action=int(take.sum()),eligible=int(can.sum()),below_ratio_if_tested=skip,
             hit_veto=int((can & (np.r_[16.,hits[:-1]]<1.)).sum()),cash_veto=int((can&(cap<.25)).sum()),
             max_prefix_delta_loss=delta[:,:2].max(axis=0).tolist(),min_prefix_delta_hits=int(delta[:,2].min()),
             max_residual=float(residual),min_wallet=[float(z.min()) for z in (l,m,hits)],totals=delta[-1].tolist(),
             worst_one_step=[float(worst_l.max()),float(worst_b.max())])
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
    old,prior_time=prior.evaluate(temp,seq,'control')
    assert np.array_equal(old[:,np.r_[0:18,21:24]],raw[:,:21])
    assert np.array_equal(old[:,39],raw[:,42])
    del old
    y=np.frombuffer(seq,'u1')
    scores=raw[:,:42].copy().reshape(-1,len(ARMS),3)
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
    tag,detail=judge.groups(raw[:,np.r_[0:30,42]],seq,plan,(temp/'base').read_bytes(),scores)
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
                          whole=bool(u[2]>0 and u[0]<0 and u[1]<0))
    refs=['share10','bounded_s']
    condition={field:all(changes[key][field] for key in refs) for field in ['primary','whole']}
    dl,db,dn=changes['dual']['delta']
    condition['versus_dual']=bool(dl<0 and db<0 and dn>=0)
    detail['vs_bounded_s']={z:pairs(scores,tag==i,5) for i,z in enumerate(CATEGORIES)}
    detail['vs_dual']={z:pairs(scores,tag==i,6) for i,z in enumerate(CATEGORIES)}
    # Partition independent of any switch chosen by a gate.
    win=raw[:,11]==y
    outsider=raw[:,45]==y
    loose=raw[:,14]==y
    labels=[win,~win&~outsider,~win&outsider&loose,~win&outsider&~loose]
    assert np.array_equal(np.sum(labels,axis=0),np.ones(len(seq)))
    breakdown={key:int(np.sum(q&novel)) for key,q in zip(['correct','unseen_rank_miss','recover_1_16','need_more'],labels)}
    result=dict(trace=sha(raw.tobytes()),identical_live_control=True,tail_prefix=k,verified=verified,
                scores=main,novel=unseen,accounts=trace,group_minus=changes,passed=condition,partition=breakdown)
    timing=dict(prior=prior_time,live=cost,control=cost_control,cumulative_child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return result,detail,timing


def main(work,out):
    global np
    source=seal()
    raw=(D/'REGISTER.json').read_bytes()
    assert raw==subprocess.check_output([sys.executable,'-IB',D/'volumes.py',work/'joint_context_projection/new'])
    reg=json.loads(raw)
    books=tuple(map(int,reg['books']))
    out.mkdir()
    results={}
    costs={}
    with tempfile.TemporaryDirectory(dir=work/'joint_context_projection') as tmp:
        stage=Path(tmp)
        projection=build(work,stage)
        np=prior.np=h.inputs.np
        for name,plan in zip('GH',reg['streams'],strict=True):
            seq=stream(work,reg,plan)
            result,detail,cost=score(stage,work,plan,seq,books)
            result['parts']=run.write(out,'PARTS_'+name+'.json',detail)
            results[name]=result
            costs[name]=cost
        run.write(out,'RESULTS.json',dict(source=source,streams=results,projection=projection))
        run.write(out,'TIMING.json',costs)
if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('WORK_ROOT NEW_DIR')
    main(*[Path(a).resolve() for a in sys.argv[1:]])
