"""After the run, compare ex-post tariff assumptions in units of one actual query.
Retain all generations, including the first cold process and negative prefixes.
"""
from pathlib import Path
from itertools import accumulate
from fractions import Fraction as F
from hashlib import sha256
import json,sys,os
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_cases as env
from av_app_reference import live,need


def encode(n):
    n=F(n)
    return [n.numerator,n.denominator]


def prefix(gains):
    end=list(accumulate(gains))
    minimum=min(end)
    last=max((t for t,v in enumerate(end,1) if v<0),default=0)
    return dict(total=sum(gains),minimum=minimum,first_minimum=end.index(minimum)+1,
      stop_robust_nonnegative=minimum>=0,initial_reserve=max(0,-minimum),
      nonnegative_from=last+1 if last<len(end) else None,
      number_negative=sum(v<0 for v in end),increments=gains)


def tariff(delta,base_us,policy_us):
    gap=base_us-policy_us
    if gap==0:
        rule='all' if delta>0 else 'none'
        cutoff=None
    elif gap>0:
        rule='all' if delta>0 else 'above'
        cutoff=None if delta>0 else encode(F(-delta*10**6,gap))
    else:
        rule='below' if delta>0 else 'none'
        cutoff=encode(F(delta*10**6,-gap)) if delta>0 else None
    return dict(saved_us=encode(gap),strict_positive_for_nonnegative_rates=rule,
                threshold_queries_per_second=cutoff)


def main(src,payload):
    os.environ['AV_PERIOD_DEPS']=str(src)
    app=json.loads(payload.read_bytes())
    ref=app['reference']
    y={}
    by={m:[0]*env.N for m in env.MODES}
    difference=[]
    for i,(k,mode) in enumerate(env.names()):
        old,new=(live(k,mode,z) for z in ['prior','posterior'])
        for key,x in [('prior',old),('posterior',new)]:
            need(env.pin(x)==ref['experiments'][i]['observed'][key]['stable'],'observed path')
        gains=[a['cost']-b['cost'] for a,b in zip(old,new,strict=True)]
        y[env.FAMILIES[k]+'_'+mode]=prefix(gains)
        by[mode]=[x+v for x,v in zip(by[mode],gains,strict=True)]
    for m,seq in by.items():
        cost=ref['aggregated'][m]['costs']
        need(sum(seq)==cost['prior']-cost['posterior'],'aggregated query delta')
    total=[x+y for x,y in zip(*by.values(),strict=True)]
    classical={}
    for family,measure in [('cpu',lambda v:v[1]+v[2]),('wall',lambda v:v[0])]:
        a=[measure(r[0]) for r in app['times']]
        b=[measure(r[1]) for r in app['times']]
        need(len(a)==len(total)==len(b),'batches')
        by_error={}
        for er in (0,1,5,10):
            # Robust to independent multiplicative perturbations of both recorded totals.
            by_error[er]=tariff(sum(total),F(sum(a)*(100-er),100),F(sum(b)*(100+er),100))
        stopping={}
        for rate in (0,1,10,100):
            costs=[x*10**6+rate*(a0-b0) for x,a0,b0 in zip(total,a,b,strict=True)]
            p=prefix(costs)
            p.pop('increments')
            stopping[rate]=p
        classical[family]=dict(aggregate_rate_tests=by_error,stop_values_microqueries=stopping,
               relative_error_break_even=encode(F(sum(a)-sum(b),sum(a)+sum(b))))
    return dict(application_sha256=sha256(payload.read_bytes()).hexdigest(),by_lane=y,
       by_mode={k:prefix(v) for k,v in by.items()},all=prefix(total),resources=classical,
       compare='prior-minus-posterior',clock_model='separate CPU and wall rates')


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]).resolve(),Path(sys.argv[2])),sort_keys=True,indent=1))
