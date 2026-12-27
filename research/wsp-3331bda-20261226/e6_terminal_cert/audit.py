"""Design-only certificates, with a separate uniform perturbation argument."""
from argparse import ArgumentParser
import json
from pathlib import Path
from time import process_time
from fractions import Fraction as F
from model import build,sha,canonical,S,B,ROOT,PUBLIC,PARENT,DESIGN
from proof import Bound,optimize,mixed,occupancy,number

PINS=['PROTOCOL.zh.md','model.py','proof.py','audit.py']


def error_bound(proxy,raw,roots):
    """Bound all policies, both action sets and all common thresholds at once."""
    scale=1<<96
    scaleq=scale//S
    assert scale==B
    eps=[0]*len(proxy)
    max_c=max_p=max_tv=0
    for i in range(len(proxy)-1,-1,-1):
        h,c,p,actions=proxy[i]
        h2,cc,pp,options=raw[i]
        assert h==h2
        dc,dp=abs(c*scaleq-cc),abs(p*scaleq-pp)
        max_c,max_p=max(max_c,dc),max(max_p,dp)
        err=6*dc+12*dp
        for (a,den,qa),(b,d,rb) in zip(actions,options,strict=True):
            assert den==S and a==b and sum(w for w,j in rb)==d and sum(w for w,j in qa)==den
            common=0
            dist=0
            for (x,j),(y,k) in zip(qa,rb,strict=True):
                assert j==k
                common+=y*eps[j]
                dist+=abs(x*d-y*S)
            assert dist%2==0
            tv=F(dist,2*S*d)
            max_tv=max(max_tv,tv)
            # Child utility range <= [6*(1 - (-3)) + .01*5], at any fixed eta.
            propagated=-((-common)//d)
            penalty=-( (-2405*scale*dist)//(100*2*S*d) )
            err=max(err,propagated+penalty)
        eps[i]=err
    av=F(sum(eps[i] for i in roots),scale*len(roots))
    simple=F(6*max_c+12*max_p,scale)+6*F(2405,100)*max_tv
    assert max_c*2<=scaleq and max_p*2<=scaleq and max_tv<F(1,S)
    assert av<=simple+F(12,scale)
    return av,dict(c_error=number(F(max_c,scale)),p_error=number(F(max_p,scale)),
                   tv_max=number(max_tv),simple=number(simple),uniform=number(av),
                   regret_bound=number(2*av))


def audit(repo):
    t=process_time()
    cfg,q,r,roots,counts=build(repo)
    u,errors=error_bound(q,r,roots)
    grid=Bound(q,roots,S,144)
    raw=Bound(r,roots,B,64)
    n=len(roots)
    assert grid.den==int(cfg['denominator']) and len(grid.knots)==cfg['knots']
    print('forest',len(q),len(grid.packed),len(raw.packed),len(raw.knots),'cpu',process_time()-t,flush=True)
    arms=[]
    for spec in cfg['arms']:
        enabled=spec['allow']
        benefit,eta,p,cert=optimize(grid,spec['eta'],enabled)
        assert eta==spec['eta'] and F(int(spec['numerator']),grid.den)==benefit
        assert cert['unique_knot']==(spec['maximizers']==1) and cert['knot_gap']['value']==spec['gap']
        assert float(benefit)==spec['J'] and float(F(eta,S))==spec['threshold']
        nominal,proxy=mixed(q,roots,S,p)
        assert nominal['J']==benefit and nominal['lower']==nominal['upper']==eta
        assert nominal['root_stops']==spec['root_abstentions']
        direct,replay=mixed(r,roots,B,p)
        assert abs(direct['J']-nominal['J'])<=u
        print('proxy',enabled,cert['best']['value'],cert['certificate'],flush=True)
        opt,term,z,upper=optimize(raw,direct['lower'],enabled)
        whole,actual=mixed(r,roots,B,z)
        assert whole['J']==opt and whole['lower']<=term<=whole['upper']
        assert 0<=opt-direct['J']<=2*u and abs(opt-benefit)<=u
        changed=sum(a!=b for a,b in zip(p,z))
        diffroots=sum(p[i]!=z[i] for i in roots)
        print('unrounded',float(opt),upper['certificate'],changed,diffroots,'cpu',process_time()-t,flush=True)
        arms.append(dict(allow=enabled,grid=cert,grid_policy=proxy,raw_replay=replay,
            raw_optimal=upper,raw_policy=actual,fixed_policy_shift=number(direct['J']-benefit),
            regret=number(opt-direct['J']),different_actions=changed,changed_roots=diffroots))
    return dict(design=DESIGN,public=PUBLIC,checkpoint=PARENT,protocol=sha((ROOT/PINS[0]).read_bytes()),
                sources={p:sha((ROOT/p).read_bytes()) for p in PINS},panels=cfg['panels'],rows=n,
                histories=len(q),counts=counts,uniform=errors,arms=arms)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('--repo',type=Path,required=True)
    cli.add_argument('--out',type=Path)
    cli.add_argument('--compare',type=Path)
    args=cli.parse_args()
    result=audit(args.repo)
    b=(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    if args.compare:
        assert b==args.compare.read_bytes()
    if args.out:
        with args.out.open('xb') as f:
            f.write(b)
    print('bytes',len(b),sha(b))
