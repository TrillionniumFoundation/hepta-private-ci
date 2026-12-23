"""Directed integer envelopes for a finite uniform mixture of saved payoff PMFs."""
from fractions import Fraction as F
import hashlib
import json
import re

Q128 = 1 << 128
MAX_BITS = 16384
PRE_BITS = 32770


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def bounded(value):
    need(type(value) is F and max(abs(value.numerator).bit_length(),
         value.denominator.bit_length()) <= MAX_BITS, 'rational bit bound')
    return value


def parse(text):
    need(type(text) is str and len(text) <= 10000 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?', text), 'rational encoding')
    need(all(len(x.lstrip('-')) <= 4933 for x in text.split('/')), 'integer lexical bound')
    value = bounded(F(text))
    need(str(value) == text, 'canonical rational encoding')
    return value


def add(a, b):
    bounded(a); bounded(b)
    size = max(abs(a.numerator).bit_length()+b.denominator.bit_length(),
               abs(b.numerator).bit_length()+a.denominator.bit_length())+1
    need(size <= PRE_BITS and a.denominator.bit_length()+b.denominator.bit_length()
         <= PRE_BITS, 'addition preoperation bound')
    return bounded(a+b)


def floor_scaled(value, scale, divisor=1):
    bounded(value)
    need(type(scale) is int and 0 < scale <= Q128 and type(divisor) is int and
         1 <= divisor <= 512, 'fixed scale and world-count bound')
    need(abs(value.numerator).bit_length()+scale.bit_length() <= PRE_BITS and
         value.denominator.bit_length()+divisor.bit_length() <= PRE_BITS,
         'integer preoperation bound')
    return (value.numerator*scale)//(value.denominator*divisor)


def pmf_values(atoms):
    need(type(atoms) is list and 1 <= len(atoms) <= 10000, 'saved atom count')
    values = []
    seen = set()
    total = F(0)
    for row in atoms:
        loss, mass = -parse(row['payoff']), parse(row['mass'])
        need(loss not in seen and mass > 0, 'unique positive-mass payoff atoms')
        need(abs(loss) <= 1 << 32, 'fixed support-magnitude bound')
        seen.add(loss)
        total = add(total, mass)
        values.append((loss, mass))
    need(total == 1, 'exact per-world PMF mass one')
    return values


def measure_integer(pmf, scale):
    need(sum(pmf.values()) == scale and all(type(x) is int and x > 0 for x in pmf.values()),
         'complete positive integer measure')
    mean_numerator = sum(loss*mass for loss,mass in pmf.items())
    remaining, tail_numerator, used = scale, 0, 0
    last_loss = None
    digest = hashlib.sha256()
    for loss in sorted(pmf, reverse=True):
        mass = pmf[loss]
        digest.update((str(loss)+':'+str(mass)+'\n').encode('ascii'))
        if remaining:
            take = min(20*mass, remaining)
            tail_numerator += take*loss
            remaining -= take
            used += 1
            last_loss = loss
    need(remaining == 0, 'complete exact partial-atom tail')
    return dict(mean=F(mean_numerator,scale*scale),
                cvar95=F(tail_numerator,scale*scale),
                support_atoms=len(pmf),support_sha256=digest.hexdigest(),
                tail_support_atoms=used,tail_cutoff_loss_integer=last_loss,
                total_mass_integer=scale)

def envelopes(pmfs, world_ids, scale=Q128):
    need(type(pmfs) is list and 1 <= len(pmfs) <= 512, 'uniform finite world axis')
    need(type(world_ids) is list and len(world_ids) == len(pmfs) and
         all(type(x) is str and 1 <= len(x) <= 128 for x in world_ids) and
         len(set(world_ids)) == len(world_ids), 'complete unique ordered world identities')
    axis = hashlib.sha256(json.dumps(world_ids,ensure_ascii=False,separators=(',', ':')).encode()).hexdigest()
    need(type(scale) is int and 1 <= scale <= Q128 and scale & (scale-1) == 0,
         'power-of-two scale')
    worlds = len(pmfs)
    lower, upper = {}, {}
    minimum, maximum, retained, count = None, None, 0, 0
    for pmf in pmfs:
        for loss, mass in pmf_values(pmf):
            z = floor_scaled(mass,scale,worlds)
            lo = floor_scaled(loss,scale)
            hi = -floor_scaled(-loss,scale)
            need(lo <= hi <= lo+1 and z >= 0, 'directed atom brackets')
            minimum = lo if minimum is None else min(minimum,lo)
            maximum = hi if maximum is None else max(maximum,hi)
            if z:
                lower[lo] = lower.get(lo,0)+z
                upper[hi] = upper.get(hi,0)+z
            retained += z
            count += 1
    deficit = scale-retained
    need(0 <= deficit < count and retained <= scale, 'exact residual mass bound')
    if deficit:
        lower[minimum] = lower.get(minimum,0)+deficit
        upper[maximum] = upper.get(maximum,0)+deficit
    low = measure_integer(lower,scale)
    high = measure_integer(upper,scale)
    width_mean = high['mean']-low['mean']
    width_risk = high['cvar95']-low['cvar95']
    support_range = F(maximum-minimum,scale)
    mean_bound = F(1,scale)+support_range*F(deficit,scale)
    risk_bound = min(support_range,20*mean_bound)
    need(0 <= width_mean <= mean_bound and 0 <= width_risk <= risk_bound,
         'coupled envelope-width theorem')
    def serial(record):
        return {k:str(v) if type(v) is F else v for k,v in record.items()}
    return dict(worlds=worlds,world_axis_sha256=axis,original_atoms=count,scale=str(scale),
                retained_mass_integer=str(retained),residual_mass_integer=str(deficit),
                reward_mean_interval=[str(-high['mean']),str(-low['mean'])],
                cvar95_interval=[str(low['cvar95']),str(high['cvar95'])],
                reward_mean_width=str(width_mean),cvar95_width=str(width_risk),
                mean_width_bound=str(mean_bound),cvar95_width_bound=str(risk_bound),
                support_loss_interval=[str(F(minimum,scale)),str(F(maximum,scale))],
                lower_loss_measure=serial(low),upper_loss_measure=serial(high),
                directed_bounds_for_original_rational_distribution=True,
                no_cross_world_probability_common_denominator=True)


def compare(candidate, baseline):
    cm, bm = [F(x) for x in candidate['reward_mean_interval']], [F(x) for x in baseline['reward_mean_interval']]
    cr, br = [F(x) for x in candidate['cvar95_interval']], [F(x) for x in baseline['cvar95_interval']]
    mean = [cm[0]-bm[1],cm[1]-bm[0]]
    risk = [cr[0]-br[1],cr[1]-br[0]]
    need(candidate['worlds'] == baseline['worlds'] and
         candidate['world_axis_sha256'] == baseline['world_axis_sha256'], 'same exact ordered world axis')
    mean_status = 'proved_nonregression' if mean[0] >= 0 else 'proved_regression' if mean[1] < 0 else 'unresolved'
    risk_status = 'proved_nonregression' if risk[1] <= 0 else 'proved_regression' if risk[0] > 0 else 'unresolved'
    # This grid is fixed before actual inputs; no candidate is selected from it.
    grid = []
    for kappa in (F(0),F(1,4),F(1),F(4)):
        lo,hi = mean[0]-kappa*risk[1],mean[1]-kappa*risk[0]
        grid.append(dict(kappa=str(kappa),gain_interval=[str(lo),str(hi)],
                         status='proved_positive' if lo > 0 else 'proved_negative' if hi < 0 else 'unresolved_or_equal'))
    return dict(mean_delta_interval=[str(v) for v in mean],cvar95_delta_interval=[str(v) for v in risk],
                mean_status=mean_status,risk_status=risk_status,
                joint_nonregression_proved=mean[0] >= 0 and risk[1] <= 0,
                fixed_risk_utility_grid=grid,production_NDU_claimed=False)

