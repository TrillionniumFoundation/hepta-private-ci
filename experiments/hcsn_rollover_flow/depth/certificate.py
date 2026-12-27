"""Exact rational implications of the moving/transport.jsonl interval certificate."""
import json
from fractions import Fraction as F
from math import factorial
from pathlib import Path


def certify():
    path=Path(__file__).resolve().parent.parent/'moving'/'transport.jsonl'
    rows=[json.loads(t) for t in path.read_text().splitlines()]
    def key(k):
        return next(a for a in rows if k in a)
    def endpoints(p):
        return [F(v,10**15) for v in p]
    d=next(t for t in rows if t.get('power')==8)
    eta=F('.0005')
    assert endpoints(d['relative_quote_error'])[0]<=eta<=endpoints(d['relative_quote_error'])[1]
    eps=F('.145')
    assert endpoints(d['quiet_write_upper'])[1]<=F('.06')*eps
    assert endpoints(d['firing_write_lower'])[0]>=F('.06')*(1-eps)
    assert endpoints(key('quiet_time')['quiet_time'])[1]<959
    assert endpoints(key('gap')['gap'])[0]<16<endpoints(key('gap')['gap'])[1]
    ql,qh=endpoints(key('rest_quote')['rest_quote'])
    bl,bh=endpoints(key('quoted_scale')['quoted_scale'])
    assert F('63.584')<ql<qh<F('63.585')
    assert F('3.972')<ql-bh<=qh-bl<F('3.973')
    for entry in rows:
        if entry.get('zone') in ('quiet invariant','fire invariant'):
            assert endpoints(entry['low_x_box'])[0]-F('.05')>-F('.224')
            assert endpoints(entry['high_x_box'])[1]-F('.05')<F('.164')
    exp_sum=lambda x,n:sum(x**k/factorial(k) for k in range(n+1))
    assert exp_sum(-F('.224'),11)>1-F('.201')
    x=F('.164')
    assert exp_sum(x,11)+3*x**12/factorial(12)<1+F('.179')
    low=F('63.584')-F('3.973')*F('.201')
    high=F('63.585')+F('3.973')*F('.179')
    analog=F('.00024')
    assert low*(1-analog)>F('62.625') and high*(1+analog)<F('62.625')+F(63,32)
    quantized=analog+F(1,64)/low
    assert quantized<eta
    # Leaky cell. Raw quote deviation before error is .04 times its code.
    assert (F('.004')+F('.00002'))/F('.045')<F('.09')
    assert F('.04')*F('1.09')<F('.179') and F('.04')*F('.09')<F('.201')
    obs_err=eta*(F('63.585')/F('3.972')+F('.04')*F('1.09'))
    a,b=F('.01175'),F('.02825')
    assert F('.04')*F('.09')+obs_err<a<F('.020')<b<F('.04')*F('.91')-obs_err
    threshold=F('.017')
    phi=lambda m:m**8/(m**8+threshold**8)
    assert phi(a)<eps and 1-phi(b)<eps
    # XOR score = (1-(1-2a)(1-2b))/2.
    clearance=(1-2*eps)**2/2-F('.05')
    assert 20*clearance>4 and exp_sum(F(4),10)>54
    quiet_upper=F('.010')+F('.045')/55+F('.003')
    high_lower=F('.055')-F('.045')/55-F('.003')
    assert quiet_upper<F('.014') and high_lower>F('.051')
    # The ordinary continuous control contracts the derivative w.r.t. the
    # incoming pulse, even though the two reachable sets remain separated.
    assert a**8<7*threshold**8
    slope=8*max(phi(a)/a,(1-phi(b))/b)
    contraction=F('.9')/55*slope*(1+eta)*F(40,45)
    assert contraction<F(1,2)
    return {name:float(x) for name,x in dict(quote_min=low,quote_max=high,
        effective_relative=quantized,control_low_probability=phi(a),
        control_high_probability=phi(b),threshold_margin=clearance,
        next_low=quiet_upper,next_high=high_lower,leaky_derivative=contraction).items()}


if __name__=='__main__':
    print(json.dumps(certify(),indent=2))
