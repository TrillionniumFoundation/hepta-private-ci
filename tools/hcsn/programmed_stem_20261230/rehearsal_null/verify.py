"""Read only the saved aggregate counts. All finite randomization here is exact."""
from fractions import Fraction
from math import comb
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise AssertionError('counterexample')


def read(name):
    return json.loads((HERE/name).read_bytes())


def tail(n,s,k):
    # One hypothetical uniform sample of k distinct IDs, without replacement.
    return str(1-Fraction(comb(n-s,k),comb(n,k)))


def run():
    choices = read('SELECTION.json')
    counts = read('COUNTS.json')
    report = read('RESULTS.json')
    cases = counts['cases']
    p = ['%02d-00'%i for i in range(1,19)]
    o = ['00-%02d'%i for i in range(1,12)]
    def quality(code):
        pi,oi = map(int,code.split('-'))
        values = []
        count = 0
        for m,i in zip(('pen','optical','voice'),(pi,oi,0)):
            record = choices['profiles'][m][i]
            sizes = choices['counts'][m]
            base = choices['profiles'][m][0]
            count += sum(record['counts'])-sum(base['counts'])
            values.extend(Fraction(a,n) for a,n in zip(record['counts'],sizes))
        return dict(net=count,macro=sum(values)/30,worst=min(values))

    checks = {}
    for name,pool in [('single',p+o),('pair',[a[:3]+b[3:] for a in p for b in o])]:
        box = report['boxes'][name]
        passed,damage,eligible = [],[],[]
        for k in pool:
            deltas,flows,rest,probe,history = cases[k]
            if history:
                eligible.append(k)
            if any(a<=0 or any(j>0 for j in h) or any(j<0 for j in s)
                   for a,h,s in deltas):
                continue
            if history and not probe and rest[0]>=rest[1]:
                passed.append(k)
                damage.append(dict(id=k,alignment_losses=flows[0][1],new_false=flows[1][0],
                                   single_losses=flows[2][1]+flows[3][1],extra_losses=rest[1]))
        check(passed==box['post_selection']['feasible_ids'])
        check(len(eligible)==box['self_safe_uniform']['n'])
        check(sum(cases[k][2][1]>cases[k][2][0] for k in pool)
              ==box['uniform']['damage']['dropped_remainder'])
        for key,idx in (('aligned',0),('harm',1)):
            total = sum(cases[k][1][idx][0]-cases[k][1][idx][1] for k in pool)
            check(str(Fraction(total,len(pool)))==box['uniform']['means'][key])
        actual = box['post_selection']['previous_order_minimum']
        positions = {}
        scores = {k:quality(k) for k in pool}
        for criterion in ('net','macro','worst'):
            best = max(s[criterion] for s in scores.values())
            ties = [k for k,s in scores.items() if s[criterion]==best]
            tie = choices['selection'][name][criterion]
            check(ties==tie['ties'] and ties[0]==tie['first'])
            check(not set(ties)&set(passed))
            value = scores[actual][criterion]
            positions[criterion] = dict(value=str(value),
                better=sum(v[criterion]>value for v in scores.values()),
                tied=sum(v[criterion]==value for v in scores.values()),
                ties_at_top=len(ties),successes_at_top=len(set(ties)&set(passed)))
        checks[name] = dict(uniform_one=str(Fraction(len(passed),len(pool))),
                eligible_one=str(Fraction(len(passed),len(eligible))),
                uniform_three_distinct_at_least_one=tail(len(pool),len(passed),3),
                probability_at_least_one_in_all=tail(len(pool),len(passed),len(pool)),
                prior_rank=positions,passing_damage=damage)
    return dict(boxes=checks,self_score_columns_recomputed=True,external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
