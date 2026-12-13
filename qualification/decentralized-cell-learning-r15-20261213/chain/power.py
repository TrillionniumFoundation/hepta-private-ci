"""Finite-path bounds and a four-latent-source counterexample to task independence."""
from fractions import Fraction as Q
from itertools import product
from math import prod
import sys

from protocol import chain_source, encode, require
from roster import IDS

B = Q(5,4)
THRESHOLD = 40
DOMAINS = ('blocks', 'ferry', 'gripper', 'miconic')


def capital(chain, gains, charge=Q(0)):
    """A fixed extra per-group burden enters the upstream minimum net margin."""
    from dev_clustered_usefulness import advance_mixture_capital, MixtureEvidenceLedger
    require(chain.MixtureEvidenceLedger is MixtureEvidenceLedger, 'wrong upstream graph')
    accounts, total, wealth = (Q(1),)*8, Q(0), Q(1)
    upper = Q(1)
    for j, gain in enumerate(gains):
        score = (gain-charge)/(B+charge)
        accounts, total, wealth = advance_mixture_capital(accounts,j,total,score)
        upper *= 1 + max(score, Q(0))/2
    require(isinstance(upper, Q) and wealth <= upper, 'pathwise capital inequality')
    return wealth, upper


def missing_power(chain):
    # Each domain is an independent fair sign, repeated for every size in that domain.
    # Every group has zero marginal mean. Smaller units are not fresh trials.
    crossed = []
    for signs in product((-1,1),repeat=4):
        by_domain = dict(zip(DOMAINS, signs))
        path = [B*by_domain[k.split('-')[0]] for k in IDS]
        real, bound = capital(chain, [B*s for s in signs])
        require(real <= bound < THRESHOLD, 'four-group envelope')
        if capital(chain, path)[0] >= THRESHOLD:
            crossed.append(list(signs))
    require(len(crossed)*THRESHOLD > 16, 'counterexample requires inflated error')

    # On constant nonnegative paths all stakes and factors are nondecreasing in gain.
    def enough(units):
        return capital(chain, [Q(units, 100000)]*len(IDS))[0] >= THRESHOLD

    low, high = 0, 125000
    require(not enough(low) and enough(high), 'constant gain bracket')
    while high-low>1:
        mid = (low+high)//2
        if enough(mid):
            high = mid
        else:
            low = mid
    return dict(domain_order=DOMAINS, crossed=crossed, marginal_null_count=len(crossed),
                out_of=16, nominal_alpha='1/40', four_unit_capital_bound='81/16',
                constant_gain_grid='1/100000', last_fails=low, first_crosses=high)


def observed(chain, gains):
    require(len(gains)==len(IDS), 'all enrolled groups')
    charges = {}
    for h in [Q(0),Q(1,1000),Q(1,100),Q(1,20),Q(1,10)]:
        value, bound = capital(chain, gains, h)
        charges[str(h)] = dict(net_mean=float(sum(gains)/len(gains)-h),
                               wealth=float(value), upper=float(bound), crossed=value >= THRESHOLD)
    worst = {}
    for domain in DOMAINS:
        block = [g for g,k in zip(gains,IDS,strict=True) if k.split('-')[0]==domain]
        worst[domain] = dict(n=len(block),mean=str(sum(block)/len(block)),peak=str(max(block)))
    # Null includes a point mass on the exact observed vector in each domain.
    atom = prod(B/(B+max(0,Q(v['peak']))) for v in worst.values())
    require(atom >= Q(1,16), 'null lower bound')
    return dict(by_domain=worst, verification_margin=charges, null_atom=str(atom),
                max_randomized_rejection_at_observation=float(Q(1,40)/atom))


if __name__ == '__main__':
    print(encode(missing_power(chain_source(sys.argv[1]))))
