"""Post-run arithmetic review of public aggregates only. No additional classification."""
from collections import Counter
from decimal import Decimal, localcontext
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINS = {
    'PROTOCOL_ZH.md':'8f156e271ff74645b4df9bcb210d4dff15e073b45119c96d9deb16209a68266d',
    'ledger.py':'faefbe9ed828e50e9acd33aeb186d7188e5fd4808304bc6153da055cca45db4b',
    'route.py':'dc0ec625b2197f0b45a95dcc5206aee1a9e040c5cc8f1e99abf05e4261b14ee7',
    'verify.py':'1a2b8060a5a15a13241f9b25c2be019cec92010d456974652ab494b86444fde8',
    'workers.py':'a1c56a76c61a0dbfa2e4d70f5a16aab954b5686b0c145790e7e5dcc55de63a9b',
    'evidence.json':'a7821019ad45670c4ca15dbe144c3de998c6da7b539181446fa575e6592c4447',
}
FEES = dict(A=1,B=2,C=3,D=6)


def outcomes(steps):
    # Distribution of final (completion, ticks spent) reconstructed from a prefix.
    live = steps[0]['entered']
    fees = 0
    out = Counter()
    for x in steps:
        assert x['entered']==live and x['success']+x['failed']==live
        fees += FEES[x['stage']]
        out[1,fees] += x['success']
        live = x['failed']
    out[0,fees] += live
    return out


def rounded(x):
    return float(round(x,10))


def metrics(terminal):
    n = sum(terminal.values())
    wins = sum(y*c for (y,k),c in terminal.items())
    ticks = sum(k*c for (y,k),c in terminal.items())
    moment = sum((Decimal(k)/16-y).exp()*c for (y,k),c in terminal.items())/n
    return dict(tasks=n,completed=wins,ticks=ticks,mean_net=rounded((wins-Decimal(ticks)/16)/n),
                certainty_equivalent=rounded(-moment.ln()))


def review(report):
    rows = report['reports']
    for key,entry in rows.items():
        totals = metrics(outcomes(entry['steps']))
        assert all(x==entry[k] for k,x in totals.items()),key
        assert entry['calls']==sum(x['entered'] for x in entry['steps'])
        assert sum(x['entered']*FEES[x['stage']] for x in entry['steps'])==entry['ticks']
        assert sum(FEES[x['stage']] for x in entry['steps'])+1<=entry['budget']
    hist = rows['history']['steps']
    full = rows['always_13']['steps']
    gates = rows['ordered_13']['routing']
    assert rows['ordered_13']['steps']==full[:2]==rows['always_4']['steps']
    assert rows['ordered_7']['steps']==rows['ordered_4']['steps']==full[:2]
    assert rows['always_7']['steps']==full[:3]
    assert rows['unbound_13']['steps']==rows['missing_13']['steps']==full[:1]
    calculus = {}
    for i in range(1,4):
        price = Decimal(FEES[hist[i]['stage']])/16
        threshold = (1-(-price).exp())/(1-Decimal(-1).exp())
        past = Decimal(hist[i]['success'])/hist[i]['entered']
        observed = Decimal(full[i]['success'])/full[i]['entered']
        gain = -(1-observed*(1-Decimal(-1).exp())).ln()-price
        if i<len(gates):
            assert gates[i]['conditional']['offer']==int(past>threshold)
        calculus[hist[i]['stage']] = dict(cost=rounded(price),threshold=rounded(threshold),
                history=rounded(past),evaluation_always=rounded(observed),
                conditional_mean_gain=rounded(observed-price),
                conditional_certainty_equivalent_gain=rounded(gain))
    assert full[2]['success']*16>full[2]['entered']*FEES['C']
    assert calculus['C']['conditional_certainty_equivalent_gain']<0
    include_collection = metrics(outcomes(hist)+outcomes(rows['ordered_13']['steps']))
    prefixes = {''.join('ABCD'[:i]):metrics(outcomes(hist[:i])+outcomes(full[:i])) for i in range(1,5)}
    assert include_collection['tasks']==3080
    return dict(checked_published_tables=len(rows),post_hoc_conditional_gains=calculus,
                charge_history_then_ordered=include_collection,
                fixed_prefix_over_both_cohorts_from_complete_runs=prefixes)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    for name,pin in PINS.items():
        assert sha256((HERE/name).read_bytes()).hexdigest()==pin
    with localcontext() as context:
        context.prec = 60
        print(json.dumps(review(json.loads((HERE/'evidence.json').read_bytes())),
                         sort_keys=True,indent=2,allow_nan=False))
