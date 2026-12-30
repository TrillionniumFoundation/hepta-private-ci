"""Replay integers, Decimal values, structural refusals and synthetic adversaries."""
from pathlib import Path
import sys,json
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from itertools import product
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import capture_gate as g
import capture_values as v

B=g.fees(True,4,copy=True)
I=g.fees(True,0)


def status():
    pre=g.before_any_charge()
    audit=g.before_payment()
    guarantee={k:dict(status=s,minimum_abs_margin=v.dec(m)) for k,(s,m) in audit.items()}
    impossible=[k for k,s in pre.items() if s=='cannot_beat_all']
    g.ensure(len(impossible)==7 and sum(s=='no_certificate' for s in pre.values())==3,'gate')
    return dict(before_commitment=pre,against_copy=guarantee)


def robust():
    a,b=g.LOW,g.HIGH
    low,high=g.tariff((0,)*9,B)
    image_only_worst=v.value(D('-.5'),I)-v.value(D('-.5'),B)
    # Rational separation, independent of decimal approximation.
    umin,umax=g.tariff(I,B)
    least=-umax/b**9
    most=-umin/a**9
    g.ensure(v.dec(least)<image_only_worst<v.dec(most),'bracket')
    ext={}
    for k in range(1,5):
        credit=max(F(0),-g.tariff(g.fees(True,k,True),B)[0])/a**9
        g.ensure(credit<least,'partial prefix cannot be a worse adversary')
        ext[k]=v.dec(credit)
    noncopy=(F(1,2)+low)/b**9
    g.ensure(noncopy>most,'fixed policy separation')
    return dict(free_all_credit_ceiling=v.dec(-low),unbeatable_if_image_mse_above=v.dec(-2*low),
        fixed_copy_worst_regret=image_only_worst,bracket=[v.dec(least),v.dec(most)],
        other_prefix_max_regret_against_copy=ext,any_fixed_noncopy_worst_regret_at_least=v.dec(noncopy))


def worlds():
    # All labels here are constructed mathematical loss vectors, not archive records.
    n=0
    signs={}
    win=[]
    for m,*vid in product((0,1),repeat=5):
        n+=1
        fixed={}
        for name,(a,b,k,cost) in g.references().items():
            t=-F(a+b*m,2)-F(sum(vid[:k])+4-k,8)
            fixed[name]=v.value(v.dec(t),cost)
        best=max(fixed,key=fixed.get)
        g.ensure(best in (g.BASE,g.CATALOG[2]),'reference reduction')
        for i in (False,True):
            for k in range(5):
                # Illustrative cost, fixed before all constructed worlds.
                work=110_000
                c=g.fees(i,k,True,False,work)
                t=-F(m if i else 1,2)-F(sum(vid[:k])+4-k,8)
                actual=v.value(v.dec(t),c)
                delta=actual-fixed[best]
                code=f'image{int(i)}_video{k}'
                signs.setdefault(code,dict(positive=0,nonpositive=0))
                signs[code]['positive' if delta>0 else 'nonpositive']+=1
                decision,proof=g.against_all(i,k,(F(m),F(m)),[(F(x),F(x)) for x in vid],(work,work))
                if decision=='certified':g.ensure(delta>0,'false gain')
                if decision=='cannot_beat_all':g.ensure(delta<=0,'false exclusion')
                if i and k in (1,2,3) and not m and vid==[int(j>=k) for j in range(4)]:
                    g.ensure(decision=='certified','expected gain')
                    win.append(dict(prefix=k,video_loss=vid,advantage=delta,best=best,
                           certified_lower=min(v.dec(x) for _,x in proof.values())))
    # Same m and same synthetic prior, different unobserved futures.
    examples=[]
    for e in [0,1]:
        t0=D('-.5')
        tv=-D(e)/2
        examples.append(dict(video_loss=e,image_loss=0,
                    fixed_image_minus_fixed_copy4=v.value(t0,I)-v.value(tv,B),
                    paid_image0video_minus_copy4=v.value(t0,g.fees(True,0,True,False,110000))-v.value(tv,B)))
    g.ensure(examples[0]['fixed_image_minus_fixed_copy4']<0<examples[1]['fixed_image_minus_fixed_copy4'],'nonidentifiability')
    return dict(corners=n,plans_checked=10*n,signs=signs,
                positive_prefix_witnesses=sorted(win,key=lambda w:w['prefix']),
                opposite_worlds=examples,imputed_native_work=110000,
                interpret_as='loss-box counterexamples only')


def thresholds():
    out={}
    for k in (1,2,3):
        lb=g.tariff(g.fees(True,k,True),B)[0]
        ub=g.tariff(g.fees(True,k,True,False,110000),B)[1]
        front=g.tariff(g.fees(True,k,True,False,110000),I)[1]
        # Whole boxes, not just eight point examples.
        unit=F(1,2)+F(4-k,8)
        cut=-ub/unit
        q=cut/2
        bounds=[(F(0),F(1,2))]*k+[(1-q,F(1))]*(4-k)
        proof,prices=g.against_all(True,k,(F(0),q),bounds,(0,110000))
        g.ensure(proof=='certified','nonempty open improvement set')
        out[k]=dict(max_image_mse_for_any_gain=v.dec(-2*lb),
               image_and_tail_error_cut=v.dec(cut),sufficient_leading_video_error_strictly_below=v.dec(1-8*front/k),
               tested_allowance=v.dec(q),verified_gain=v.dec(min(m for s,m in prices.values())))
    g.ensure(g.moment_guard(F(0),1,None,None,None,B,B,B)[0]=='no_certificate','missing confidence')
    return out


def approximate_cases(d):
    archive={tuple(key):row for key,row in zip(d['root_order'],d['roots'])}
    stats=dict(roots=0,plans=0,argument=D(0),value=D(0),saved_residual=D(0),
               max_score_delta=D(0),catalogue_max_delta=D(0))
    cases=[]
    for q in d['cases']:
        scores=v.replay(q,archive,stats)
        info=[]
        for t in (0,1):
            r=v.savings(q,scores,t)
            g.ensure(r['advantage_vs'][g.ORIGINAL]<0 and
                     all(r['advantage_vs'][k]>0 for k in g.CATALOG[1:4]),'comparison signs')
            # Dominance at every nonnegative price in this data, even for a zero-cost route.
            im=F(r['image_mse'])
            cutoff=-2*g.tariff((0,)*9,B)[0]
            g.ensure(im>cutoff,'complete waiver cannot rescue actual loss')
            info.append(r)
        cases.append(dict(request=q['request'],cell=q['law']['cell'],atoms=q['law']['atom_count'],
              native=q['routes']['ndu']['native'],cost_delta=[a-b for a,b in zip(q['routes']['ndu']['fees'],B)],
              estimate=info[0],single_capture=info[1]))
    g.ensure(stats['roots']==432 and stats['plans']==40 and
        all(v<D('1e-80') for k,v in stats.items() if k not in ('roots','plans')),'numeric scope')
    return dict(cases=cases,checks=stats)


def encode(x):
    if isinstance(x,D):return str(x)
    raise TypeError(type(x).__name__)


def main():
    # This proof is evaluated first, with no audit or test facts as inputs.
    with localcontext() as ctx:
        ctx.prec=116
        theory=dict(gate=status(),robust=robust(),synthetic=worlds(),thresholds=thresholds())
        payload=(ROOT/'capture_facts.json').read_bytes()
        d=json.loads(payload)
        evidence=approximate_cases(d)
        return dict(theory=theory,evidence=evidence,facts=sha256(payload).hexdigest(),
                    programs={path:sha256((ROOT/path).read_bytes()).hexdigest() for path in
                    ['capture_gate.py','capture_values.py','capture_readback.py','capture_certificate.py']},
                    historical_execution=False,real_world_calls=0)


if __name__=='__main__':print(json.dumps(main(),default=encode,sort_keys=True,indent=1))
