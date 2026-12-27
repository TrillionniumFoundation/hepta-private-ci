"""Human-readable comparisons. Positive improvements use 1e-6 units."""
from ENV import *


def u(value):return round(value*1.e6,3)


def show():
    old=read('selected.json')
    for k,r in old.items():
        print(k,r['distinct_bp'],r['bp_selected'],{tag:round(t['delta'],13)for tag,t in r['arms'].items()})
    for group in ('ordinary','pressure'):
        for law in ('learned','independent'):
            d=read('scores_'+group+'_'+law+'.json')
            print(group,law,d['behavior_count'])
            for name,r in d['models'].items():
                for arm,row in r.items():
                    if arm=='base'or not row['tree_changes']:continue
                    g=row['gain']
                    x=row['worlds']
                    print(name,arm,row['tree_changes'],row['joint_changes'],
                      x['joint_regressions'],x['worse'][-1],x['better'][-1],
                      *[u(g[t])for t in ('J','mean','risk_reduction','calls_saved')],
                      [u(y)for y in row['paired95']],u(x['worst'][-1]),
                      u(row['against_bp']['gain']['J'])if 'against_bp'in row else '-')
    print(read('decision.json')['pass_counts'])


if __name__=='__main__':show()
