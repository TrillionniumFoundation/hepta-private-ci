"""Finite arithmetic check. These grids test the formulas, never stand in for host samples."""
from pathlib import Path
from itertools import product
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from clock_math import calibrate,projection,seconds,need
def all_rows():
    # Two independent command events with a single unknown integer offset.
    for base in (-1,0,1):
        for a,b,c,d in product((0,1),repeat=4):
            for gap in (0,1,2):
                for drift in (-1,0,1):
                    w=base+gap
                    yield [
                        dict(i=1,before=(0,base,a),after=(a+gap,w,b+a+gap)),
                        dict(i=2,before=(3+gap,w+3,3+gap+c),after=(4+gap+c,w+4+drift,4+gap+c+d))]
def finite():
    count=feasible=0
    for rows in all_rows():
        for first,second in product((None,-1,0,1,2,3),repeat=2):
            returned={i:v for i,v in enumerate([first,second],1)if v is not None}
            _,joint=calibrate(rows,returned,3)
            support=set();cs=[set(),set()];ts=[set(),set()]
            for delta in range(-8,9):
                # Each wall reading determines a possible monotonic reading exactly.
                if not all(a<=w-delta<=b for r in rows for a,w,b in (r['before'],r['after'])):continue
                events=[range(r['before'][2],r['after'][0]+1)for r in rows]
                for ticks in product(*events):
                    samples=[(t+delta)//3 for t in ticks]
                    if any(samples[i-1]!=s for i,s in returned.items()):continue
                    support.add(delta)
                    for i in range(2):cs[i].add(samples[i]);ts[i].add(ticks[i])
            def expand(z):return set()if z is None else set(range(z[0],z[1]+1))
            need(expand(joint)==support,'offset set')
            for i,r in enumerate(rows):
                need(ts[i]==expand(projection(r,joint,returned.get(i+1),3)),'event time set')
                # The unconditioned command second is checked only if no second was returned for that event.
                if i+1 not in returned:need(cs[i]==expand(seconds(r,joint,3)),'event second set')
            count+=1;feasible+=int(bool(support))
    print('arithmetic:',count,'systems;',feasible,'feasible;',count-feasible,'empty')
if __name__=='__main__':finite()
