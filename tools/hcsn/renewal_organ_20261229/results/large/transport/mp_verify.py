"""Fixed synthetic constructions only. No experiment labels or user data."""
from pathlib import Path
import sys,hashlib,json,math,gc
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=Path(sys.argv[1]).resolve()
PFT=Path(sys.argv[2]).resolve()
sys.path[:0]=[str(HERE),str(ROOT.parent),str(PFT)]
PINS={'mergeable_readout.py':'f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9',
      'summary_transport.py':'6af2dbf452d6e2f81ec947b970160b3207368404532717830608d75ac30e18cf',
      'margin_readout.py':'92f299f2ebc53e6447cf6d62be6e88943d94749a3ae8b90a2a443bff6deb9cd1'}
def check(v,msg='witness'):
    if not v:raise AssertionError(msg)

def pin(path,h):
    data=path.read_bytes()
    check(hashlib.sha256(data).hexdigest()==h,'changed source')
    return data

for name,h in PINS.items():pin(PFT/name,h)
import margin_readout as mr
import summary_transport as st
import mergeable_readout as mg
import mp_panel as m
from hcsn.leased_stem_20261230 import model as core
from hcsn.direct_stem_20261227 import program as comp
KERNEL='9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b'
COMP='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081'
pin(Path(core.__file__),KERNEL);pin(Path(comp.__file__),COMP)
LANE='f6d5f4e7d4896cca2b7bd728a49193b55799c98639322b26f7e880b92cac630b'
pin(ROOT/'large_lanes.py',LANE)

def error(a,b):
    return float(np.max(abs(a-b)))

def rejected(f):
    try:f()
    except ValueError as e:return str(e)
    raise AssertionError('missing rejection')

def actual(seq):
    """Use the actual scalar kernel on each high/low saturated pulse, never a model."""
    b=np.full(513,.5);a=b.copy()
    for j in seq:
        drive=np.full(513,112.)
        drive[j]=-101.
        q=core.affine_coefficients(drive,np.full(513,64.),.05,1.)
        b,a=q['db']*b+q['g']*a+q['rb'],q['da']*a+q['ra']
        yield 3*(b[-1]-b[:-1])

def extremal():
    k=m.threshold()
    check(m.RMAX<m.HIGH and m.D0>m.LOW and m.K1>0 and m.K2>0 and m.K3<0)
    seq=list(range(1,65))+[64,64,0]
    x=list(actual(seq))[-1];z=list(m.track(seq))[-1]
    check(error(x,z)<1e-12)
    peak=float(x[0]/3)
    tail=float((x.sum()-x[0])/3)
    check(abs(tail-m.RMAX)<1e-12)
    beta=(m.HIGH+(.05+m.LOSS)/3)/m.LOW
    lower=(tail+.05/3)/peak
    low_real=(m.RMAX+(.05-m.LOSS)/3)/m.D0-1e-12
    check(lower<beta and k==3326)
    # Sign drift lower bound from a single protected address and a current edited pulse.
    one=3*(m.D0+m.G/6);cur=3*(m.D0+m.G*m.A/6)
    prior=3*(m.D*one/3-m.G*(m.C+(m.B-m.A)/6))
    budget=2.1/m.M
    floor=((prior/one)*(one-m.LOSS+.05)-budget*19.5*(1+cur/one+prior/one))/(1+cur/one)-1e-6
    check(floor>.134)
    # Exhaust all three-letter sequences of length 8 via a vectorized recurrence.
    count=3**8
    batch=np.arange(count)
    a=np.full((count,4),.5);b=a.copy()
    for i in range(8):
        j=(batch//(3**i))%3
        r=a[batch,j];s=b[batch,j]
        b=m.D*b+(1-m.D)*31/48+m.G*(a-1/3)
        a=m.A*a+(1-m.A)/3
        a[batch,j]=m.B*r+1-m.B
        b[batch,j]=m.D*s+(1-m.D)*3/16
    zz=b[:,3:]-b[:,:3]
    smallest=float(min(2*zz[batch,j]-abs(zz).sum(1)))
    check(smallest>m.D0-m.RMAX-1e-12)
    return dict(continuous_threshold=beta,grid_numerator=k,grid_denominator=m.L,
        allowing_leak_lower=low_real,grid_ratio_bound=(1+k/m.L)/(1+low_real),ideal_forced_lower=lower,no_leak_sufficient=(m.RMAX+.05/3)/m.D0,
        certified_margin=3*(m.LOW*k/m.L-m.HIGH)-m.LOSS,
        insufficient_grid_bound=3*(m.LOW*(k-1)/m.L-m.HIGH)-m.LOSS,
        standard_margin=3*(m.LOW-m.HIGH)-m.LOSS,relative_frobenius=(1+k/m.L)/2,
        inherited_tail=m.RMAX,actual_witness_tail=tail,
        kernel_delta=error(x,z),exhaustive_history_count=count,min_gap=smallest,
        pulse_coefficients=[m.K1,m.K2,m.K3],two_step_lanes=[one,cur,prior],
        exact_protection_impeded=dict(update_budget=budget,min_drift=floor))

def hard_targets():
    W=np.stack([-np.ones(512)*.5,np.ones(512)*.5])
    e=np.eye(512);H=list(actual([0]))[-1]
    q=e[:,1:].copy()
    left,right,diag=mr.minimum_margin_patch(W,H,0,.05,protected_basis=q)
    patch=mr.apply_margin_patch(W,left,right,expected_field_sha256=diag['base_field_sha256'])
    w=patch[0]-patch[1]
    stress=list(actual([17,0]))[-1]
    value=float(w@stress)
    check(value<-.18 and abs(float(w@H)-.05)<1e-10)
    keep=error(w[1:],-np.ones(511))
    stop1=rejected(lambda:mr.minimum_margin_patch(W,H,0,.05,protected_basis=e))
    stop2=rejected(lambda:mr.apply_margin_patch(patch,left,right,expected_field_sha256=diag['base_field_sha256']))
    # A new independent finite-panel minimum for 4 orthogonal edits, not reused for evaluation.
    phi=H[0]
    cells=[0,1,2,3]
    col=-np.ones(512);col[cells]=.05/phi
    alt=-np.ones(512);alt[cells]=m.threshold()/m.L
    challenge=list(actual(list(range(100,164))+[163,163,2]))[-1]
    check(col@challenge<-.4 and alt@challenge>.0543)
    return dict(fit_margin=float(w@H),fit_protected_drift=keep,projected_norm=diag['update_frobenius_norm'],
                separate_two_step=value,four_targets_shortcut=float(col@challenge),
                four_targets_robust=float(alt@challenge),full_protection=stop1,stale=stop2)

def transport():
    rng=np.random.default_rng(36234)
    T=rng.choice([-1.,1.],size=(512,16));T[1]=T[0]
    J=[0,17,139]
    diff=np.zeros((3,16))
    for i,j in enumerate(J):diff[i,i]=-2*T[j,i]
    target=T.copy();target[J]+=diff
    rank=int(np.linalg.matrix_rank(np.column_stack([T,target]))-np.linalg.matrix_rank(T))
    check(rank==len(J))
    # Four disjoint streams. Pair each output with its negative to retain 16 independent logits.
    parts=[];xx=[];yy=[];idx=0
    for n in (23,29,31,37):
        seq=np.r_[J,rng.integers(0,512,size=n)]
        lanes=np.stack(list(actual(seq)))
        old=lanes@T
        new=lanes@target
        signs=target[seq]
        y=np.column_stack([signs,-signs])*.5
        parts.append(st.augmented_leaf(old,lanes[:,J],y,range(idx,idx+len(seq)),'old+3'))
        xx.append(new);yy.append(y);idx+=len(seq)
    merged=mg.merge(mg.merge(parts[0],parts[1]),mg.merge(parts[2],parts[3]))
    transferred,info=st.transport_augmented(merged,np.eye(16),diff.T,
                                    source_coordinate_id='old+3',target_coordinate_id='after')
    X=np.vstack(xx);Y=np.vstack(yy)
    direct=mg.leaf(X,Y,range(idx),'after')
    x,_=st.ridge_recover(transferred,.5);ref,_=st.ridge_recover(direct,.5)
    w=mg.recover(transferred)[0]
    gap=abs(mg.objective(transferred,w)-mg.objective(direct,w))
    check(error(x,ref)<1e-10 and gap<1e-9)
    # Same observable rows and old summaries, opposite evidence about the first edited output.
    vec=T[0]
    old=np.stack([vec,vec])
    ya=np.array([[1.,-1.],[-1.,1.]])
    first=mg.leaf(old,ya,[0,1],'same')
    second=mg.leaf(old,ya,[0,1],'same')
    q=np.zeros((2,16));q[:,0]=target[0,0]*np.array([1.,-1.])
    panel=target[[0,1]]
    cost1=mg.objective(mg.leaf(panel,ya,[0,1],'new'),q)
    cost2=mg.objective(mg.leaf(panel[::-1],ya,[0,1],'new'),q)
    check(np.array_equal(first.r,second.r) and cost1<1e-12 and cost2>15.999)
    return dict(streams=4,rows=idx,additional_rank=rank,merged_field_error=error(x,ref),
        transported_objective_error=gap,mapped_bytes=info['numeric_payload_bytes'],
        identical_old_new_costs=[cost1,cost2],augmented_cross_terms=True)

def fired(seq):
    b=np.full(513,.5);a=b.copy()
    for j in seq:
        drive=np.full(513,112.);drive[j]=-101.
        q=core.affine_coefficients(drive,np.full(513,64.),.05,1.)
        b,a=q['db']*b+q['g']*a+q['rb'],q['da']*a+q['ra']
        yield b.copy()

def real_cols(basis,u):
    d=len(basis);s=1/math.sqrt(24)
    old=(.001*basis[4:517].T).astype('f4')
    new=np.empty_like(old)
    new[:,:512]=old[:,:512].astype(float)-(2048/s)*u
    new[:,512]=old[:,512].astype(float)+(2048/s)*u.sum(1)
    return new.astype(float),s

def actual_panel(c,u):
    # No supervised examples. The only nonzero residual is the real changed terminal columns.
    # Independent manual request: four positives on an all-negative first column.
    out,s=real_cols(c,u);d=len(c)
    x=((np.arange(512)[:,None]>>np.arange(8,-1,-1))&1)*2.-1.
    inp=(math.sqrt(d)/8*c[:,:9]).astype('f4')
    h0=x@inp.T[:9,:]
    def final(seq):
        b=list(fired(seq))[-1]
        return h0[seq[-1]]+s*(out@(3*(b-.375)))
    goal=-np.ones((512,16),'i8')
    goal[:4,0]=1
    start=-np.ones((512,16),'i8')
    short=start.astype(float);short[:4,0]=.05/(3*(m.D0+m.G/6))
    wshort=((short.T@u.T)/2048).astype('f4')
    p=m.Panel(u,start)
    before=p.emit().copy()
    requests=[(i,0,1)for i in range(4)]
    one_cost,r1=p.commit(0,requests[:1])
    lone=p.emit()
    hx=final([13]);hy=final([0,13])
    single_drift=float(max(abs((lone[0].astype(float)-before[0])@z) for z in (hx,hy)))
    check(np.linalg.norm(lone[0].astype(float)-before[0])<2.1/m.M and single_drift>.135)
    p.undo(r1)
    cost,receipt=p.commit(2,requests)
    w=p.emit();fb=m.full(u,goal*m.L)
    h=final([13])
    h1=final([0,13])
    drift=float(max(abs((w[0].astype(float)-before[0])@z)for z in (h,h1)))
    check(drift>.13)
    seqs=[list(range(200,265))+[264,264,j] for j in range(4)]
    seqs+=[[27,j] for j in range(4)]
    h=np.stack([final(seq) for seq in seqs])
    f=h@fb[0];r=h@w[0];v=h@wshort[0]
    check(min(r)>.05 and min(f)>.18 and max(v)<0)
    # A separate pseudo-random stream, no labels or reused hard-fit features.
    rng=np.random.default_rng(1012957)
    ids=np.r_[rng.permutation(512),rng.integers(0,512,512)]
    signals=np.stack(list(fired(ids)))
    least=10.;sign_errors=0
    for off in range(0,len(ids),32):
        ij=ids[off:off+32]
        h=h0[ij]+s*((3*(signals[off:off+32]-.375))@out.T)
        got=h@w.T
        least=min(least,float(np.min(got*goal[ij])))
        sign_errors+=int(np.sum(got*goal[ij]<=0))
    check(sign_errors==0 and least>.05)
    p.undo(receipt);check(np.array_equal(p.emit(),before))
    issues={}
    for what,fn in {
        'contradiction':lambda:p.commit(p.version,[(0,0,1),(0,0,-1)]),
        'protected':lambda:p.commit(p.version,requests,{(2,0)}),
        'budget':lambda:p.commit(p.version,requests,max_norm=.00001),
        'stale':lambda:p.commit(0,requests),
        'uncertified':lambda:p.commit(p.version,requests,margin=.20)}.items():
        issues[what]=rejected(fn)
    check(p.version==4 and np.array_equal(p.emit(),before))
    return dict(stress_inputs=len(seqs),single_pulse_projection_max=float(max(v)),
                multi_margin_min=float(min(r)),rebuild_min=float(min(f)),
                single_analog_drift=single_drift,single_budget=one_cost,protected_old_analog_drift=drift,new_stream_events=len(ids),
                new_stream_decisions=int(len(ids)*16),new_stream_min=least,
                errors=sign_errors,coefficient_patch_norm=cost,undo_equal=True,rejected=issues)

def drift(u):
    rng=np.random.default_rng(2895126)
    t=rng.choice([-1,1],size=(512,16))
    t[:,0]=-1
    p=m.Panel(u,t)
    # Keep the first sixteen addresses of column 0 protected throughout the stress edits.
    p.commit(0,[(i,0,1) for i in range(16)])
    init=p.coeff.copy();s0=p.shadow.copy()
    base=m.full(u,init)
    exact0,unc0=p.emit(True)
    scan0=m.scan(u,init)
    check(scan0.tobytes()==exact0.tobytes())
    naive=base.copy()
    old_hash=hashlib.sha256(base.tobytes()).hexdigest()
    acc=0.;flips=0
    shadowguard=base.copy();resets=0;guard_max=0.
    def rankadd(delta):
        nonlocal flips
        for j,i in zip(*np.nonzero(delta)):
            naive[i]=(naive[i].astype(float)+(int(delta[j,i])/(m.L*m.M))*u[:,j]).astype('f4')
            shadowguard[i]=(shadowguard[i].astype(float)+(int(delta[j,i])/(m.L*m.M))*u[:,j]).astype('f4')
            flips+=1
    for step in range(256):
        cells=rng.choice(496,size=64,replace=False)+16
        reqs=[(int(j),0,1)for j in cells]
        _,receipt=p.commit(p.version,reqs)
        diff=p.coeff-init
        rankadd(diff)
        shadowguard[0],f=m.gate(shadowguard[0],p.shadow[0],p.coeff[:,0]);resets+=int(f)
        if step%32==0:
            check(np.array_equal(p.shadow,p.coeff.T@p.fixed.T))
            acc=max(acc,error(naive,m.full(u,p.coeff)))
        p.undo(receipt)
        rankadd(-diff)
        shadowguard[0],f=m.gate(shadowguard[0],p.shadow[0],p.coeff[:,0]);resets+=int(f)
        guard_max=max(guard_max,float(np.linalg.norm(shadowguard[0].astype(float)-m.forward(p.shadow[0]))))
    check(np.array_equal(init,p.coeff) and np.array_equal(s0,p.shadow))
    guarded,guard_rejected=m.gate(shadowguard[0]+np.float32(.01),p.shadow[0],p.coeff[:,0])
    check(guard_rejected and np.array_equal(guarded,p.emit()[0]))
    exact1,unc1=p.emit(True)
    check(exact0.tobytes()==exact1.tobytes() and unc0==unc1)
    changed=int(np.sum(naive!=base))
    check(changed>0)
    challenge=np.stack([list(m.track(list(range(71,138))+[137,137,i]))[-1] for i in range(16)])
    X=m.M*(challenge@u.T)
    exact_nominal=challenge@(init[:,0]/m.L)
    pre=X@base[0]
    post=X@naive[0]
    worst=float(max(abs(post-pre)))
    check(worst>0)
    rng2=np.random.default_rng(3818128)
    held=np.stack([list(m.track(np.r_[rng2.choice(np.arange(16,512),64,replace=False),i%16]))[-1] for i in range(128)])
    hx=m.M*(held@u.T)
    protected_old=hx@base[0]
    protected_final=hx@naive[0]
    old_losses=int(np.sum(protected_final<protected_old))
    nominal=held@(init[:,0]/m.L)
    held_lost=int(np.sum((protected_old>=nominal)&(protected_final<nominal)))
    held_gain=int(np.sum((protected_old<nominal)&(protected_final>=nominal)))
    # Stronger consumer gate uses a uniform error budget, not a zero-slack comparison.
    floor=3*(m.LOW*m.threshold()/m.L-m.HIGH)-m.LOSS
    slack=floor-.05
    bound_steps=int(math.log1p(slack/(3000*1.001*math.sqrt(512)/2048))/math.log1p(6.1e-8))
    uncert=int(np.sum(p.emit()!=scan0))
    return dict(reversed_batches=256,rank_one_updates=flips,initial_digest=old_hash,
        guard_reissues=resets,guard_calls=512,max_guarded_undo_norm=guard_max,
        rejected_spurious_field=guard_rejected,shadow_bits=45,all_integer_restored=True,naive_changed_coordinates=changed,
        naive_max_coordinate_error=error(naive,base),new_held=128,canonical_floor_losses=old_losses,
        held_no_slack_losses=held_lost,held_no_slack_gains=held_gain,intermediate_max_error=acc,
        naive_worst_ideal_readout_change=worst,nominal_challenges=len(challenge),
        no_slack_pass_before=int(np.sum(pre>=exact_nominal)),
        no_slack_pass_after=int(np.sum(post>=exact_nominal)),
        no_slack_losses=int(np.sum((pre>=exact_nominal)&(post<exact_nominal))),
        no_slack_gains=int(np.sum((pre<exact_nominal)&(post>=exact_nominal))),
        certified_gate_failures=int(np.sum(post<.05)),
        exact_same_scan=True,scan_and_gemm_differences=int(np.sum(scan0!=base)),
        shadow_rounded_vs_scan_differences=uncert,scan_fallbacks=unc0,
        total_coordinates=int(scan0.size),naive_uniform_sufficient_updates=bound_steps)

def main(out):
    results=dict(compiler=COMP,kernel=KERNEL,lanes=LANE,parameter_field=PINS)
    for fn in (extremal,hard_targets,transport):
        results[fn.__name__]=fn();print(fn.__name__,results[fn.__name__],flush=True);gc.collect()
    c=comp.dct_basis(1024)
    u=c[:,32:544]
    results['actual_panel']=actual_panel(c,u)
    print('panel',results['actual_panel'],flush=True)
    gc.collect()
    results['drift']=drift(u)
    print('drift',results['drift'],flush=True)
    out=Path(out);out.mkdir(exist_ok=True)
    payload=(json.dumps(results,sort_keys=True,indent=2)+'\n').encode()
    (out/'mp_report.json').write_bytes(payload)
    print(len(payload),hashlib.sha256(payload).hexdigest())

if __name__=='__main__':main(sys.argv[3])
