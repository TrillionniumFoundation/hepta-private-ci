"""High-precision direct enumeration, independent of the candidate core.

This reference differentiates the Brownian count probabilities directly.
It imports neither the candidate nor any of its CDF or derivative helpers.
"""

from fractions import Fraction
import itertools

import mpmath as mp


def exact(value):
    value = Fraction(value)
    return mp.mpf(value.numerator)/value.denominator


def cdf(beta, diffusion, distance, time):
    if time <= 0:
        return mp.mpf(0)
    scale = mp.sqrt(2*diffusion*time)
    phi = lambda x: mp.erfc(-x/mp.sqrt(2))/2
    return phi((beta*time-distance)/scale)+mp.exp(beta*distance/diffusion)*phi(
        (-beta*time-distance)/scale)


def enumerate_reference(problem, state, dual):
    with mp.workdps(75):
        temperature, dual = exact(problem["temperature"]), exact(dual)
        horizon = exact(problem["duration"])-exact(state["elapsed"])
        laws, bounds, prior = [], [], []
        for root, now in zip(problem["cells"],state["cells"]):
            beta, diffusion, reset, refractory = [exact(root[k]) for k in
                                                  ("beta","diffusion","reset","refractory")]
            coordinate = exact(now["coordinate"])
            active = now["kind"] == "active"
            available = horizon if active else max(mp.mpf(0),horizon-refractory+coordinate)
            count = 0 if available == 0 else int(mp.floor(available/refractory))+1
            def probability(k, xi, time, beta=beta, diffusion=diffusion,
                            reset=reset, refractory=refractory, active=active):
                delay = mp.mpf(0) if active else refractory-xi
                x = xi if active else reset
                def tail(j):
                    return (mp.mpf(1) if j == 0 else
                            cdf(beta,diffusion,x+(j-1)*reset,time-delay-(j-1)*refractory))
                return tail(k)-tail(k+1)
            p = [probability(k,coordinate,horizon) for k in range(count+1)]
            px = [mp.diff(lambda xi: probability(k,xi,horizon),coordinate) for k in range(count+1)]
            pxx = ([mp.diff(lambda xi: probability(k,xi,horizon),coordinate,2) for k in range(count+1)]
                   if active else [mp.mpf(0)]*(count+1))
            pt = [mp.diff(lambda time: probability(k,coordinate,time),horizon) for k in range(count+1)]
            laws.append((p,px,pxx,pt))
            bounds.append(count)
            prior.append(root["count"]+now["added_count"])
        rows, hs, bs, gs, base_weights = [], [], [], [], []
        derivatives = [[[],[],[]] for _ in laws]
        bad_derivatives = [[[],[],[]] for _ in laws]
        used = problem["resource_initial"]+sum(w*n["added_count"]
            for w,n in zip(problem["resource_weights"],state["cells"]))
        for counts in itertools.product(*(range(k+1) for k in bounds)):
            cost = sum((exact(c)*k for c,k in zip(problem["hit_costs"],counts)),mp.mpf(0))
            for i,j,c in problem["pair_costs"]:
                cost += exact(c)*(prior[i]*counts[j]+prior[j]*counts[i]+counts[i]*counts[j])
            bad = used+sum(w*k for w,k in zip(problem["resource_weights"],counts)) > problem["resource_budget"]
            weight = mp.exp(-(cost+dual*bad)/temperature)
            base_weight = mp.exp(-cost/temperature)
            p = mp.fprod(law[0][k] for law,k in zip(laws,counts))
            base_weights.append(p*base_weight)
            hs.append(p*weight)
            bs.append(p*weight if bad else mp.mpf(0))
            gs.append(mp.mpf(0) if bad else p*weight)
            rows.append((counts,p,p*weight,cost,bad))
            for i in range(len(laws)):
                other = mp.fprod(laws[j][0][counts[j]] for j in range(len(laws)) if j != i)
                for d in range(3):
                    term = other*laws[i][d+1][counts[i]]*weight
                    derivatives[i][d].append(term)
                    bad_derivatives[i][d].append(term if bad else mp.mpf(0))
        h,b = mp.fsum(hs),mp.fsum(bs)
        risk = b/h
        components = []
        for i,now in enumerate(state["cells"]):
            rx,rxx,rt = [mp.fsum(d)/h for d in derivatives[i]]
            bx,bxx,bt = [mp.fsum(d)/h for d in bad_derivatives[i]]
            qx,qt = bx-risk*rx,bt-risk*rt
            qxx = bxx-risk*rxx-2*rx*qx
            active = now["kind"] == "active"
            diffusion = exact(problem["cells"][i]["diffusion"])
            components.append(dict(log_h_x=rx if active else None,h_xx_over_h=rxx if active else None,
                log_h_z=None if active else rx,V_x=-temperature*rx if active else None,
                V_xx=-temperature*(rxx-rx*rx) if active else None,V_z=None if active else -temperature*rx,
                risk_x=qx if active else None,risk_xx=qxx if active else None,
                risk_z=None if active else qx,u_star=2*diffusion*rx if active else mp.mpf(0),
                Z=-mp.sqrt(2*diffusion)*temperature*rx if active else mp.mpf(0)))
        # Remove a structurally certain dual before evaluating the original
        # business value; a 1e200 constant must not erase a 1e-12 terminal fee.
        original_base = exact(problem["terminal_cost"])-temperature*mp.log(mp.fsum(base_weights))
        certain = all(row[4] for row in rows if row[1] > 0)
        penalized = (original_base+dual if certain else
                     exact(problem["terminal_cost"])-temperature*mp.log(h))
        original = original_base if certain else penalized-dual*risk
        return dict(h=h,log_h=mp.log(h),conditional_risk=risk,conditional_feasible=mp.fsum(gs)/h,
            penalized_value=penalized,original_policy_value=original,cells=components,
            joint=[dict(counts=list(n),passive=p,controlled=q/h,overflow=b,cost=c) for n,p,q,c,b in rows],
            h_horizon_over_h=mp.fsum(mp.fsum(d[2]) for d in derivatives)/h)
