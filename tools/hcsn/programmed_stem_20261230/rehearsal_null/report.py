"""Exact finite selection distributions. No probability estimate for future tasks."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
PINS = {'SELECTION.json':'5ca29b27b135e43213b497ce8ab77beec70e118c1ed63c00c558aa238739100c',
        'COUNTS.json':'df857e74c7512a548ece679839a13688cd129d006add42519e524852dfb3d1fc'}


def check(ok,label):
    if not ok:
        raise ValueError(label)


def source(name):
    raw = (HERE/name).read_bytes()
    check(sha256(raw).hexdigest()==PINS[name],name)
    return json.loads(raw)


def metric(row):
    panels,gross,remain,probe,self_ok = row
    gain = [a for a,h,s in panels]
    harm = [v for a,h,s in panels for v in h]
    sensor = [v for a,h,s in panels for v in s]
    check(sum(gain)==gross[0][0]-gross[0][1],'match flow')
    check(sum(harm)==gross[1][0]-gross[1][1],'harm flow')
    check(sum(sensor)==sum(g-l for g,l in gross[2:]),'sensor flow')
    panel = min(gain)>0 and max(harm)<=0 and min(sensor)>=0
    probed = panel and probe==0
    extra = probed and remain[0]>=remain[1]
    passed = extra and self_ok
    gates = dict(self_safe=self_ok,all_aligned=min(gain)>0,control_nonrise=max(harm)<=0,
                 all_sensors=min(sensor)>=0,probe_safe=not probe,nonlower_extra=remain[0]>=remain[1],
                 panels=panel,plus_probes=probed,plus_remainder=extra,final=passed,
                 no_new_false=passed and not gross[1][0],
                 itemwise=passed and not (gross[0][1] or gross[1][0] or gross[2][1]
                                          or gross[3][1] or remain[1]))
    damage = dict(new_harm=gross[1][0]>0,lost_aligned=gross[0][1]>0,
                  lost_sensor=any(x[1] for x in gross[2:]),
                  lost_remainder=remain[1]>0,dropped_panel=min(gain)<0,
                  dropped_remainder=remain[1]>remain[0],worse_total_harm=sum(harm)>0)
    return dict(gates=gates,damage=damage,aligned=sum(gain),harm=sum(harm),additional=remain[0]-remain[1],
                new_harm=gross[1][0],lost_aligned=gross[0][1],lost_remainder=remain[1],
                lost_sensor=sum(v[1] for v in gross[2:]))


def mean(values):
    return str(Fraction(sum(values),len(values)))


def uniform(items,rows):
    if not items:
        return None
    obs = [rows[k] for k in items]
    rates = {field:{g:sum(int(r[field][g]) for r in obs) for g in obs[0][field]}
             for field in ('gates','damage')}
    averages = {z:mean([x[z] for x in obs]) for z in
                ('aligned','harm','additional','new_harm','lost_aligned','lost_sensor','lost_remainder')}
    return dict(n=len(items),**rates,means=averages)


def masks(k):
    a,b = map(int,k.split('-'))
    return ((1<<(a-1)) if a else 0,(1<<(b-1)) if b else 0)


def score_box(name,items,rows,chosen):
    feasible = [k for k in items if rows[k]['gates']['final']]
    safe = [k for k in items if rows[k]['gates']['self_safe']]
    best = max(rows[k]['aligned'] for k in items)
    top = max((rows[k]['aligned'] for k in feasible),default=None)
    prior = min(feasible,key=masks) if feasible else None
    rule = {}
    for c,v in chosen.items():
        k = v['first']
        x = rows[k]
        ties = v['ties']
        check(k in items and k==ties[0] and set(ties)<=set(items),'tie order')
        rule[c] = dict(selected=k,aligned=x['aligned'],harm=x['harm'],extra=x['additional'],
                       passed=x['gates']['final'],ties=len(ties),
                       ties_passing=sum(rows[j]['gates']['final'] for j in ties),
                       ties_mean_aligned=mean([rows[j]['aligned'] for j in ties]),
                       regret_all=best-x['aligned'],
                       best_passing_minus_selected=None if top is None else top-x['aligned'],
                       prior_minus_selected=None if not prior else rows[prior]['aligned']-x['aligned'])
    history = dict(unrestricted_best=best,best_ids=[k for k in items if rows[k]['aligned']==best],
                feasible_best=top,feasible_best_ids=[k for k in feasible if rows[k]['aligned']==top],
                previous_order_minimum=prior,feasible_ids=feasible)
    return dict(uniform=uniform(items,rows),self_safe_uniform=uniform(safe,rows),
                passing_uniform=uniform(feasible,rows),post_selection=history,internal=rule)


def main():
    frozen,table = source('SELECTION.json'),source('COUNTS.json')
    check(frozen['observations_loaded']==0 and table['selection']==PINS['SELECTION.json'],'frozen')
    p = ['%02d-00'%i for i in range(1,19)]
    o = ['00-%02d'%i for i in range(1,12)]
    pair = ['%02d-%02d'%(i,j) for i,j in product(range(1,19),range(1,12))]
    raw = table['cases']
    check(set(raw)==set(p+o+pair+['00-00']),'enumeration')
    rows = {k:metric(v) for k,v in raw.items()}
    sets = dict(pen=p,optical=o,single=p+o,pair=pair)
    result = {name:score_box(name,items,rows,frozen['selection'][name]) for name,items in sets.items()}
    for name,want in (('single','07-00'),('pair','07-05')):
        check(result[name]['post_selection']['previous_order_minimum']==want,'original optimum')
    keys = sorted({v['first'] for choices in frozen['selection'].values() for v in choices.values()}
                  |{'07-00','07-05'})
    def given(k):
        a,b = map(int,k.split('-'))
        return dict(pen=frozen['rows']['pen'][a],optical=frozen['rows']['optical'][b],
                    per_panel=raw[k][0],flow=raw[k][1],remainder_flow=raw[k][2],**rows[k])
    return dict(schema='hepta.rehearsal-null.results.v1',boxes=result,
                uniform_nonempty=uniform(p+o+pair,rows),details={k:given(k) for k in keys},
                parent=table['parent'],real_data_previously_seen=True,external_actions=0,
                source=PINS,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,separators=(',',':')))
