"""Research bridge: native exp/D intervals to the existing Q24 renewal ELF."""
from fractions import Fraction as F
import importlib.util
from pathlib import Path
import mpmath as mp
from core import EXP, INPUT_Q, Q, SYMBOL
from runtime import save

RENEWAL_DIR = Path(__file__).parent.parent/'direct_stem_20261227/hia_renewal'
SPEC = importlib.util.spec_from_file_location('retained_hcsn_renewal', RENEWAL_DIR/'native_renewal.py')
RENEWAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RENEWAL)
S = INPUT_Q


def coefficients(call, put, hit, duration, native):
    if not all(F(0) <= x <= 1 for x in (call, put, hit)) or not F(1,20) <= duration <= 1:
        raise ValueError('channel/duration outside the proved bridge domain')
    lam, beta = F(1,2)+hit, F(3,4)
    equilibrium = F(1,2)/lam
    steady = (3*call+9*put+4*equilibrium*hit)/16
    a, b = beta*duration, lam*duration
    def enclose(name, values):
        words = tuple((x*S+F(1,2)).numerator//(x*S+F(1,2)).denominator for x in values)
        displacement = max(abs(x-F(w,S)) for x,w in zip(values,words))
        lower, upper = native.call(name, words)
        return max(F(0), F(lower,Q)-displacement), min(F(1), F(upper,Q)+displacement)
    db, da = enclose(EXP.SYMBOL, (a,)), enclose(EXP.SYMBOL, (b,))
    difference = enclose(SYMBOL, (a,b))
    g = tuple(beta*F(1,4)*hit*duration*x for x in difference)
    rb = max(F(0),(1-db[1])*steady-g[1]*equilibrium), min(F(1),(1-db[0])*steady-g[0]*equilibrium)
    ra = (1-da[1])*equilibrium, (1-da[0])*equilibrium
    intervals = db,g,rb,da,ra
    if any(not 0 <= lo <= hi <= 1 for lo,hi in intervals):
        raise ArithmeticError('invalid conservative coefficient enclosure')
    words = tuple((lo*S).numerator//(lo*S).denominator for lo,_ in intervals)
    deficit = [hi-F(word,S) for (_,hi),word in zip(intervals,words)]
    epsilon = max(sum(deficit[:3]),sum(deficit[3:]))+F(1,2*S)
    return words, intervals, epsilon


def check(native, output):
    output.mkdir(exist_ok=False)
    retention = RENEWAL.NativeReturnPrefix(output)
    renewal = RENEWAL.NativeRenewal(RENEWAL_DIR,retention)
    rows, max_error, max_bound = [], mp.mpf(0), F(0)
    outcome = 'failed'
    try:
        for scenario in ('equal_rates','adjacent_rates','original_channels'):
            state = (S//3,2*S//3)
            reference = tuple(mp.mpf(x)/S for x in state)
            bound = F(0)
            for step in range(64):
                if scenario == 'original_channels':
                    original = RENEWAL.prepare((step%17-8)/2,(step%13-6)/2)
                    call,put,hit,duration = (F(original[k]) for k in ('call','put','hit','duration'))
                else:
                    call,put = F(step%7,6),F(step%5,4)
                    hit = F(1,4)+(F((-1,0,1)[step%3],S) if scenario == 'adjacent_rates' else 0)
                    duration = (F(1,20),F(1,16),F(1,2),F(1))[step%4]
                words, intervals, epsilon = coefficients(call,put,hit,duration,native)
                if epsilon > F(3473,4*Q):
                    raise ArithmeticError('coefficient deficit exceeds the all-input bound')
                before = state
                state = renewal.step(state,words,location=dict(scenario=scenario,step=step))
                db,g,rb,da,ra = words
                integer_expected = ((db*before[0]+g*before[1]+rb*S+S//2)//S,
                                    (da*before[1]+ra*S+S//2)//S)
                if state != integer_expected:
                    raise ArithmeticError('renewal native integer transition differs')
                c,p,h,dt = (mp.mpf(x.numerator)/x.denominator for x in (call,put,hit,duration))
                lam = mp.mpf('.5')+h
                eq, beta = mp.mpf('.5')/lam,mp.mpf('.75')
                eb,ea = mp.exp(-beta*dt),mp.exp(-lam*dt)
                integral = dt*eb if lam == beta else (eb-ea)/(lam-beta)
                coupling = beta*mp.mpf('.25')*h*integral
                offset = (1-eb)*(3*c+9*p+4*eq*h)/16-coupling*eq
                exact = eb,coupling,offset,ea,(1-ea)*eq
                for (lo,hi),value in zip(intervals,exact):
                    if not mp.mpf(lo.numerator)/lo.denominator <= value <= mp.mpf(hi.numerator)/hi.denominator:
                        raise ArithmeticError('high precision coefficient escaped enclosure')
                reference = eb*reference[0]+coupling*reference[1]+offset,ea*reference[1]+(1-ea)*eq
                bound = F(122,125)*bound+epsilon
                error = max(abs(mp.mpf(x)/S-y) for x,y in zip(state,reference))
                if error > mp.mpf(bound.numerator)/bound.denominator:
                    raise ArithmeticError('renewal trajectory escaped proved bound')
                max_error,max_bound = max(max_error,error),max(max_bound,bound)
                rows.append(dict(scenario=scenario,step=step,inputs=[str(x) for x in (call,put,hit,duration)],
                    before=before,after=state,coefficients=words,
                    intervals=[[str(x) for x in pair] for pair in intervals],
                    reference=[mp.nstr(x,82) for x in reference],error=mp.nstr(error,82),bound=str(bound)))
        outcome = 'scientific_checks_completed'
    finally:
        retention.finish(outcome)
        renewal.temporary.cleanup()
        save(output/'TRAJECTORIES.json',rows)
    result = dict(status='passed',state_pairs=len(rows),actual_renewal_returns=renewal.calls,
        actual_primitive_returns=3*len(rows),maximum_error=mp.nstr(max_error,82),maximum_bound=str(max_bound),
        uniform_infinite_horizon_bound=str(F(434125,12*Q)),retained_native_image_sha256=RENEWAL.NATIVE_SHA,
        coefficient_preparation='Python exact rational intervals using actual HIA exp/D returns',
        channels='two diagnostic profiles; one uses unchanged original Float64 channel preparation',
        production_model_changed=False)
    save(output/'BRIDGE.json',result)
    return result
