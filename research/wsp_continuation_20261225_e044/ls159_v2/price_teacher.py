"""Fixed-price Bellman targets; never change the true task fee or scoring prices."""
from fractions import Fraction as F
import numpy as np
import worlds as w


def teacher(world, eta, shadow_price, counts):
    assert shadow_price >= 0
    cost = F(1, 100) + shadow_price
    law, posterior = world['law'], world['posterior']
    augmented, phi = world['augmented'], world['phi']
    values, actions = [F(0)]*len(phi), bytearray(len(phi))
    targets = [[None]*3 for _ in phi]
    for n in range(len(phi)-1, -1, -1):
        i, fee = augmented['keys'][n]
        scale, _, baseline = w.risk.terms(fee, eta)
        p = posterior[i]
        d, shift = float(2*p-1), float(phi[n,51])
        selected = (0,4,5)[int(np.argmax([0.,-d-shift,d-shift]))]
        plus = 1-fee-5*max(fee-1-eta,F(0))
        minus = -1-fee-5*max(fee+1-eta,F(0))
        terminal = {0:baseline-cost,4:(1-p)*plus+p*minus-cost,5:p*plus+(1-p)*minus-cost}
        best = terminal[selected]
        for a in (1,2,3):
            if law['masks'][i][a]:
                expected = sum((probability*values[child] for probability,child,_ in augmented['edges'][n][a]),F(0))
                targets[n][a-1] = (expected-baseline)/scale
                value = expected-cost
                if value > best or (value==best and a<selected):
                    selected,best = a,value
        values[n],actions[n] = best,selected
        counts['priced_teacher_states'] += 1
    return bytes(actions),targets,values[0]


def verified_teacher(world, eta, shadow_price, counts):
    actions,targets,root = teacher(world,eta,shadow_price,counts)
    pmf = w.evaluate(world,actions)
    assert w.risk.support_value(pmf,eta)-shadow_price*pmf['calls']==root
    return actions,targets,root,pmf
