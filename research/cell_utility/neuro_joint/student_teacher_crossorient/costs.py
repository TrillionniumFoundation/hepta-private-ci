"""Only prior complete visible episodes can be reused in the passive channel."""
from fractions import Fraction as F
from . import policy as p

check=p.check
HORIZONS=(0,1,2,4,5,6,7,8,12,16,24,32,64,128)


def threshold(cost,gap,rate,sequential):
    if sequential and cost>=gap/rate:
        return None
    t=0
    while True:
        gain=gap*((1-(1-rate)**t)/rate if sequential else t)
        if gain>cost:
            return t
        t+=1


def purchase(gap,rate,calls):
    cost=calls/50
    return dict(expected_cost=cost,
        first_profitable_static=threshold(cost,gap,rate,False),
        first_profitable_passive=threshold(cost,gap,rate,True),
        horizon_net_vs_passive={k:gap*(1-(1-rate)**k)/rate-cost for k in HORIZONS},
        max_fixed_surcharge=gap/rate-cost)


def trit():
    for state in p.ORIENTATIONS:
        check(p.merge([p.encode(state)])==state)
    check(p.merge([p.encode(1),p.encode(0)])==p.UNKNOWN)
    return len(p.encode(1))


def peers(episodes,rate,gap):
    device={}
    for k in (1,2,4,8,16):
        # One device combines k-1 messages then sends one reply to each.
        charged=2*(k-1)*trit()
        local=(1-rate)**episodes
        combined=local**k
        same=(1-rate)**(episodes//k)
        gain=gap*(local-combined)
        fixed=gap*(same-local)
        device[k]=dict(bytes=charged,per_device_episodes=episodes,
            total=k*episodes,gain_per_task=gain,duplicated_gain=0,
            fixed_total=episodes,fixed_gain_per_task=fixed,
            net_break_even_per_byte=(k*gain/charged if charged else None),
            fixed_break_even_per_byte=(k*fixed/charged if charged else None))
    return device


def drift(n,h,rate,gap):
    r=1-2*h
    def value(mult):
        return sum(gap*rate*(1-rate)**(j-1)*mult**j for j in range(1,n+1))
    return dict(last_proof=value(r),parity_corrected=value(abs(r)))


def comparisons(stats):
    success=stats["success"]
    prefixes=stats["prefixes"]
    reference=success[0]["oracle"]
    baseline=success[0]["none"]
    rate=prefixes[-1]["certain"]
    gap=reference-baseline
    check(reference==F(67,96) and gap==F(1,24) and rate==F(1,12))
    check(prefixes[-1]["unknown_direction_opt"]==baseline)
    for t,v in enumerate(success):
        check(v["none"]==baseline and v["oracle"]==reference and
              v["map"+str(1-t)]==baseline-gap and v["quantity"]==F(59,96))
        for key,required in (("balanced",F(31,3)),("direct",F(22))):
            check(stats["screen"][key+str(t)]["until"]==required)
    histories={}
    for n in HORIZONS:
        missing=(1-rate)**n
        histories[n]=dict(zero_error_refusal=missing,minimax_direction_error=missing/2,
                          passive_success=reference-gap*missing,net=reference-gap*missing-F(2,25),
                          direct_evidence_success=reference-gap*(1-prefixes[-1]["direct"])**n,
                          reversed_transfer=baseline-gap*(1-missing))
    spending={name:purchase(gap,rate,calls)
              for name,calls in (("all",F(48)),("verbs",F(12)),("early",F(31,3)),("direct",F(22)))}
    switches={str(h):drift(16,h,rate,gap) for h in (F(0),F(1,20),F(1,4),F(1,2),F(3,4),F(1))}
    return dict(histories=histories,calibration=spending,
                sync=peers(16,rate,gap),drift_after_16=switches)
