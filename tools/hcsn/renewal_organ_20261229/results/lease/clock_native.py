"""Replay worst-case schedules and dual supports as real calls on the original HIA backend.
Uses the actual F64 features returned by the model, not the kernel's Taylor approximations."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from clock_shared import Clock,events,copy_host,parent,BASE,json,sha,np,F
from memory_field import child,event,dual_gap

def paths(i,pattern,r):
    bits=list(map(int,bin(i+2)[3:]))
    assert 1<=len(bits)<=8
    if pattern:
        assert len(pattern)==2*len(bits) and set(pattern)<={0,1}
        dt=[1+r if q else 1-r for q in pattern]
    else:dt=[1.]* (2*len(bits))
    return [(x,d)for x,d in zip([y for x in bits for y in (x,None)],dt,strict=True)]
def run(src,lib):
    orig=parent(src)
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    h=NativeAffineStep(lib)
    c=Clock(orig,events(copy_host(orig)))
    j0=json.loads((BASE/'memory_weights.json').read_bytes())['projections']['joint']
    seed=child(orig,j0)
    examples=json.loads((BASE/'clock_shared.json').read_bytes())
    out=[]
    for example in examples:
        r=example['r']
        new=child(orig,example['edited'])
        memo={}
        def follow(i,pattern):
            key=()
            for b,dt in paths(i,pattern,r):
                before=key
                key=(*key,(b,dt))
                if key not in memo:
                    state=memo[before][1]if before else None
                    memo[key]=new.step(event(b),state,elapsed=dt,native=h)
            return memo[key]
        tests=[]
        for j,v in enumerate(example['edited']):
            t=c.targets[:,j]
            points=[];sign=[];mix={}
            for weight,i,pattern in v['dual']:
                _,s,x=follow(i,pattern)
                assert s.cursor==c.nz[i]and s.receipt==0
                mix[len(sign)]=F(weight)
                points.append(x[:68]);sign.append(t[i])
            ub=dual_gap(np.array(points),sign,mix)
            assert 0<v['lower']<=float(ub)+1e-14
            check={}
            for model,tag in ((seed,'nominal'),(new,'edited')):
                w=model.readout[4+j].astype(float)
                norm=np.abs(w[:-1]).sum()
                lo,d=c.extremum(w,t,r)
                approx=c.eval(range(len(t)),d)@w
                delta=0.;fail=0;small=10.;worst=999
                for i,y in enumerate(t):
                    bits=(d[i,-c.nz[i]:]>1).astype(int).tolist()
                    # The nominal and edited models share every operation up to and including x.
                    scores,state,x=follow(i,bits)
                    assert state.receipt==0 and state.receipt_cursor==-1
                    score=float((model.readout.astype(float)@x)[4+j])
                    if tag=='edited':assert score==scores[4+j]
                    delta=max(delta,abs(score-approx[i]))
                    assert y*score>=lo[i]-2e-14
                    fail+=int(y*score<=0)
                    if y*score/norm<small:
                        small=float(y*score/norm);worst=i
                ref=example[tag][j]
                assert ref['failed']==fail and abs(ref['actual']-small)<1e-13
                if tag=='edited':assert not fail
                # An independent cold trajectory through the full original child.
                state=None;bitlist=(d[worst,-c.nz[worst]:]>1).astype(int).tolist()
                for bit,dt in paths(worst,bitlist,r):
                    scores,state,x=model.step(event(bit),state,elapsed=dt,native=h)
                assert float(t[worst]*scores[4+j]/norm)==small
                check[tag]=dict(fail=fail,worst=worst,minimum=small,formula_max_abs=float(delta))
            tests.append(dict(upper_real_samples=str(ub),upper=float(ub),
                relative=float(v['lower']/float(ub)),schedules=check))
        out.append(dict(radius=r,tests=tests,unique_steps=len(memo),child=new.identity))
        print(r,[(x['relative'],x['schedules']['nominal']['fail'])for x in tests],file=sys.stderr,flush=True)
    return dict(native=h.calls,library=h.receipt['build']['artifact_sha256'],entries=out,
       candidate_sha=sha((BASE/'clock_shared.json').read_bytes()))
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
