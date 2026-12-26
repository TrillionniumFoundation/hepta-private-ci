"""Bounded exact canonical-payoff evaluation of a fixed sealed action table."""
from fractions import Fraction as F
import math

TERMINAL = (0,4,5)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def word(value, work, counts):
    need(type(value) in (int,float) and math.isfinite(value), 'finite original numeric word')
    f = float(value)
    need(type(value) is not int or int(f) == value, 'exact integer to F64')
    counts['numeric_words'] += 1
    return work.value(F(f))


def parse_law(raw, states, masks, work, counts):
    n = len(states)
    need(1 <= n <= 5461 and len(masks) == n, 'bounded complete state axis')
    need(set(raw) == {'posterior','terminal_rewards','edges','probability_sum_error_max'}, 'raw graph schema')
    need(all(len(raw[k]) == n for k in ('posterior','terminal_rewards','edges')), 'raw graph axes')
    max_error = word(raw['probability_sum_error_max'],work,counts)
    need(0 <= max_error < F(2e-11), 'original law_graph probability tolerance')
    posterior, edges = [], []
    for i in range(n):
        work.tick()
        p = word(raw['posterior'][i],work,counts)
        need(0 <= p <= 1, 'terminal posterior domain'); posterior.append(p)
        need(type(states[i]['tick']) is int and 0 <= states[i]['tick'] <= 6, 'original tick')
        need(len(masks[i]) == 6 and all(type(v) is bool for v in masks[i]) and any(masks[i]), 'full mask')
        need(len(raw['terminal_rewards'][i]) == 6 and len(raw['edges'][i]) == 3, 'action axes')
        for v in raw['terminal_rewards'][i]:
            word(v,work,counts)
        decoded = [None]*6
        for a in (1,2,3):
            row = raw['edges'][i][a-1]
            if not masks[i][a]:
                need(not row, 'no illegal continuation edges'); continue
            need(type(row) is list and 1 <= len(row) <= 64, 'bounded complete continuation')
            values = []
            for edge in row:
                need(type(edge) is list and len(edge) == 3, 'edge axis')
                mass,child,fee = edge
                need(type(child) is int and i < child < n and
                     states[child]['tick'] == states[i]['tick']+1, 'strict one-tick DAG')
                mass,fee = word(mass,work,counts),word(fee,work,counts)
                need(mass >= 0 and fee >= 0, 'nonnegative edge values')
                values.append((mass,child,fee))
            total = work.sum(v[0] for v in values)
            need(total > 0 and abs(total-F(1)) < F(2e-11), 'positive original row within fixed tolerance')
            decoded[a] = [(work.div(p,total),j,f) for p,j,f in values]
            need(work.sum(p for p,_,_ in decoded[a]) == 1, 'normalized row')
            counts['normalized_rows'] += 1; counts['normalized_edges'] += len(values)
        edges.append(decoded)
    counts['laws_parsed'] += 1
    return dict(n=n,masks=masks,posterior=posterior,edges=edges)


def cvar95(payoff, work):
    remaining, weighted = F(1,20),F(0)
    for reward in sorted(payoff):
        take = min(remaining,payoff[reward])
        weighted = work.add(weighted,work.mul(take,-reward))
        remaining = work.sub(remaining,take)
        if remaining == 0:
            break
    need(remaining == 0, 'complete exact 5-percent tail')
    return work.mul(F(20),weighted)


def expected_root_brier(p, q, work):
    """Single-probability binary Brier for Y=positive at tick6; no new posterior computation."""
    need(type(p) is F and type(q) is F and 0 <= p <= 1 and 0 <= q <= 1, 'root scoring probabilities')
    one_minus_p = work.sub(F(1),p)
    return work.add(work.mul(q,work.mul(one_minus_p,one_minus_p)),
                    work.mul(work.sub(F(1),q),work.mul(p,p)))


def initial_counts():
    return dict(numeric_words=0,normalized_rows=0,normalized_edges=0,laws_parsed=0,
        root_pmf_started=0,root_pmf_completed=0,forward_state_visits_started=0,forward_state_visits=0,
        positive_state_visits=0,zero_mass_state_skips=0,
        selected_fee_path_edges_started=0,selected_fee_path_edges=0,payoff_atoms=0)


def complete_root(law, actions, parent_actions, work, counts):
    """Forward mass propagation on (state, exact fee); no max/backward DP."""
    counts['root_pmf_started'] += 1
    n = law['n']
    need(type(actions) is bytes and type(parent_actions) is bytes and
         len(actions) == len(parent_actions) == n, 'complete sealed policy bytes')
    need(all(a < 6 and law['masks'][i][a] and parent_actions[i] < 6 and
             law['masks'][i][parent_actions[i]] for i,a in enumerate(actions)), 'all legal actions')
    masses = [{} for _ in range(n)]; masses[0][F(0)] = F(1)
    unhit = [F(0)]*n; unhit[0] = F(1)
    payoff, occupancy, firsthit = {}, [], []
    calls = continuation = fees = completion = terminal_signed = F(0)
    cells, path_edges = 1,0

    def add(mapping, key, value):
        nonlocal cells
        work.value(value)
        if value == 0:
            return
        need(value > 0, 'positive retained path mass')
        if key not in mapping:
            cells += 1; need(cells <= 10000, 'root mass-cell cap; no pruning')
        mapping[key] = work.add(mapping.get(key,F(0)),value)

    for i,a in enumerate(actions):
        work.tick()
        counts['forward_state_visits_started'] += 1
        occ = work.sum(masses[i].values())
        if occ == 0:
            need(unhit[i]==0,'zero occupied mass has zero unhit mass')
            counts['zero_mass_state_skips'] += 1; counts['forward_state_visits'] += 1
            continue
        counts['positive_state_visits'] += 1
        if occ:
            occupancy.append([i,str(occ)])
        calls = work.add(calls,occ)
        if a != parent_actions[i]:
            if unhit[i]:
                firsthit.append([i,str(unhit[i])])
            unhit[i] = F(0)
        if a in TERMINAL:
            if a in (4,5):
                completion = work.add(completion,occ)
            for cost,mass in masses[i].items():
                if a == 0:
                    add(payoff,-cost,mass)
                else:
                    correct = law['posterior'][i] if a == 5 else work.sub(F(1),law['posterior'][i])
                    good = work.mul(mass,correct)
                    bad = work.mul(mass,work.sub(F(1),correct))
                    add(payoff,work.sub(F(1),cost),good)
                    add(payoff,work.sub(F(-1),cost),bad)
                    terminal_signed = work.add(terminal_signed,work.sub(good,bad))
        else:
            continuation = work.add(continuation,occ)
            for probability,child,fee in law['edges'][i][a]:
                if probability == 0:
                    continue
                unhit[child] = work.add(unhit[child],work.mul(unhit[i],probability))
                fees = work.add(fees,work.mul(work.mul(occ,probability),fee))
                for cost,mass in masses[i].items():
                    path_edges += 1; counts['selected_fee_path_edges_started'] += 1
                    need(path_edges <= 640000, 'selected fee-path edge cap')
                    add(masses[child],work.add(cost,fee),work.mul(mass,probability))
                    counts['selected_fee_path_edges'] += 1
        counts['forward_state_visits'] += 1
    need(work.sum(payoff.values()) == 1, 'complete unit root PMF')
    need(calls == work.add(continuation,F(1)) and 1 <= calls <= 7, 'one terminal decision and horizon')
    need(0 <= completion <= 1, 'submission completion probability')
    mean = work.sum(work.mul(r,p) for r,p in payoff.items())
    need(mean == work.sub(terminal_signed,fees), 'binary terminal return minus canonical path fee')
    first_hit = work.sum(F(row[1]) for row in firsthit)
    need(0 <= first_hit <= 1, 'first disagreement probability')
    risk = cvar95(payoff,work)
    counts['root_pmf_completed'] += 1
    counts['payoff_atoms'] += len(payoff)
    return dict(payoff=[dict(payoff=str(r),mass=str(p)) for r,p in sorted(payoff.items())],
        mean=str(mean),cvar95=str(risk),calls=str(calls),continuation=str(continuation),
        completion=str(completion),fees=str(fees),first_hit_vs_parent=str(first_hit),
        occupancy=occupancy,first_hit_nodes=firsthit,mass_cells=cells,selected_fee_path_edges=path_edges,
        canonical_fraction_fee=True,posterior_binary_realization=True,maxDP=0,backward_fixed_policy_DP=0)

