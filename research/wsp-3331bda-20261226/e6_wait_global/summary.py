"""Aggregate display. No world IDs, state keys, absolute parameters or activations."""
from pathlib import Path
import json
from collections import Counter
BASE=Path(__file__).resolve().parent


def load(group,arm):return json.loads((BASE/(group+'_'+arm+'.json')).read_bytes())


def short(x):return round(1.e6*x,4)


def display():
    for k in ('E6','Q46','B17','sum'):
        c=load('choices',k)
        print(k,'origin',c['baseline'],'curve',c['pareto'])
        seen={}
        for label,t in c['best'].items():
            if t is None:
                print(label,'none')
                continue
            if t['index']in seen:
                print(label,'same',seen[t['index']],t['feasible'])
                continue
            seen[t['index']]=label
            f=t['flags']
            print(label,t['index'],t['feasible'],t['tied'],round(t['lo'],13),round(t['hi'],13),
                  *[short(t[x])for x in ('J','mean','risk','calls','worst','first','last')],
                  *[f[x]for x in ('J_worse','J_better','more','removed','worlds','switches','plan','lost_anchors')])
        print('grid',[(v,short(t['gain']),t['distinct'],t['worse'])for v,t in c['grids'].items()])
        for name,rows in c['robust'].items():
            print(name,[short(t['worst'])if t['feasible']else None for t in rows])
        print(k,'complete')


if __name__=='__main__':display()
