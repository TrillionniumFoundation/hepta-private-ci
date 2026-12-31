"""Post-registered recheck of numeric identities, HIA agreement and counterexamples. No reselection."""
from pathlib import Path
import sys,json,tempfile,math,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import inputs as src,run
sha=src.sha
alpha=run.alpha
def evidence(nll):
    # Forward marginal of the latent path. Also evaluate Viterbi by an independent reverse scan.
    n,k=nll.shape
    w=np.full(k,1/k)
    transition=np.full((k,k),alpha/k)+np.eye(k)*(1-alpha)
    loss=0.
    maxgap=0.
    for row in nll:
        joint=np.exp(-row)*w
        z=float(joint.sum())
        loss-=math.log(z)
        w=joint@transition/z
        maxgap=max(maxgap,abs(w.sum()-1))
    return loss,maxgap


def reverse_viterbi(nll):
    k=nll.shape[1]
    penalties=np.full((k,k),run.PENALTY)
    np.fill_diagonal(penalties,0.)
    value=nll[-1]
    for row in nll[-2::-1]:
        value=row+(penalties+value[None,:]).min(axis=1)
    return float(value.min())


def hia_check(wide,data,scores,stage):
    from types import SimpleNamespace
    n=flip=ties=0
    worst_b=worst_l=0.
    for j in range(8):
        table=SimpleNamespace(compiled=(stage/f't{j}').read_bytes())
        page=wide.frame(table)
        for t in range(0,len(data)-64,4096):
            x=np.frombuffer(data[t:t+64],'u1')
            y=np.frombuffer(data[t+1:t+65],'u1')
            p=wide.predict(page,np.arange(1,65),x)
            q=p[:,:256].astype('f8')/(1<<44)
            ref=scores[1+t:65+t,j]
            py=q[np.arange(64),y]
            brier=(q*q).sum(1)+1.-2*py
            gap=np.partition(p[:,:256],-2,axis=1)[:,-2:]
            ties+=int(np.count_nonzero(gap[:,1]-gap[:,0]<=4))
            worst_b=max(worst_b,float(abs(brier-ref[:,1]).max()))
            worst_l=max(worst_l,float(abs(np.log(py)+ref[:,0]).max()))
            flip+=int(np.count_nonzero((p[:,256]==y)!=ref[:,2]))
            n+=len(y)
    assert worst_l<1e-4 and worst_b<2e-10
    return dict(model_positions=n,hit_disagreements=flip,small_gap=ties,max_brier_diff=worst_b,max_nll_diff=worst_l)


def diagnostic(stage,wide,data,report,stream):
    out=run.invoke(stage,data,'control')
    assert sha(out[:,:336].tobytes())==report['forecast_record']
    scores=run.decode(out)
    scores0=report['scores']
    nll=scores[:,:10,0]
    d={}
    for k in (8,10):
        loss,err=evidence(nll[:,:k])
        diff=abs(loss-scores0['share'+str(k)]['sum_nll'])
        assert diff<1e-5
        d['share'+str(k)]=dict(cumulative_nll_error=diff,max_mass_error=float(err))
    total=nll.sum(0)
    base=total.min()
    no_share=float(base+math.log(10)-math.log(np.exp(base-total).sum()))
    check=abs(no_share-scores0['no_share10']['sum_nll'])
    assert check<1e-5
    dp=reverse_viterbi(nll)
    delta=abs(dp-report['paths']['oracle_path']['cost'])
    assert delta<1e-5
    # First target per switch: an actual cost of being unable to condition on current provenance.
    start=np.array([s['t'] for s in stream[1:]])
    gap=scores[start,17,0]-scores[start,7,0]
    first=dict(worse_than_pool=int(np.count_nonzero(gap>0)),n=len(gap),
               excess=float(gap.sum()),largest_excess=float(gap.max()))
    return dict(markov=d,static_gap=check,reverse_cost=dp,absolute_error=delta,
                hia=hia_check(wide,data,scores,stage),join_first_target=first)


def counters():
    # A fixed, deterministic binary prediction pair. Both observations have outcome 1.
    def binloss(p):
        return dict(loss=-sum(map(math.log,p)),brier=2*sum((1-x)**2 for x in p),hits=sum(x>.5 for x in p))
    a,b=binloss([.2,.3]),binloss([.05,.8])
    assert a['loss']<b['loss'] and a['brier']>b['brier'] and a['hits']<b['hits']
    stable=.5
    for _ in range(128):
        stable=(1-alpha)*(.99*stable)/(.99*stable+.01*(1-stable))+alpha/2
    first=.01*stable+.99*(1-stable)
    assert first<.5
    return dict(binary=[a,b],after_stable_first_switch_prob=first,excess_vs_current_expert=math.log(.99/first))


def verify(work,folder):
    global np
    scratch=work/'context_owner'
    scratch.mkdir(exist_ok=True)
    ref0=src.check(folder/'RESULTS.json','9e8039eca6e772e0b7cd81f8e51fdbe95200a6f9c062e83ba70d727a98c609ec')
    reports=json.loads(ref0)['streams']
    checks={}
    with tempfile.TemporaryDirectory(dir=scratch) as path:
        stage=Path(path)
        ref=src.setup(work,stage)
        np=run.np=src.np
        subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on',
                      str(D/'main.rs'),'-o',str(stage/'predictor')],cwd=stage,check=True)
        src.build(work,stage,ref)
        sys.path.insert(0,str(src.A))
        from audit import Wide
        assert sys.modules['audit'].__file__==str(src.A/'audit.py')
        from types import SimpleNamespace
        wide=Wide(work,stage,SimpleNamespace(program=(stage/'program').read_bytes()))
        assert wide.identity==json.loads((src.A/'AUDIT.json').read_bytes())['program']
        books,known=src.bodies(work)
        for name,plan in zip(('A','B'),src.reg['streams']):
            r=reports[name]
            src.check(folder/('STRATA_'+name+'.json'),r['strata'])
            data,_=src.assemble(plan,books,known)
            assert sha(data)==r['stream_sha']
            checks[name]=diagnostic(stage,wide,data,r,plan)
    return dict(replay=checks,counters=counters(),hia=wide.identity,reference=sha(ref0))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('python3 -IB check.py WORK_ROOT OUTPUT')
    print(json.dumps(verify(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve()),sort_keys=True,indent=1))
