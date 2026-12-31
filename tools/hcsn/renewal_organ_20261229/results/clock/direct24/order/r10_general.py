"""Fixed post-edit stress panel and immediate and two-step comparisons."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_release import a,c,f,lift,event,edge,original,source,next_table,need,sha,RATE,ALL
from r10_load import DATA,receipt
SHIFT=(('low_signal',64,11,1,()),('mid_signal',64,14,2,()),
       ('noisy_static',64,14,0,()),('high_hazard',64,18,3,()),
       ('anti',64,14,7,()),('no_signal',64,10,0,()),
       ('penult_short',64,17,0,(62,)),('spring',64,15,0,(49,56,62)),
       ('mixed96',96,14,2,()),('stationary96',96,12,0,()),
       ('burst96',96,17,0,(22,47,64,79,90)),('one96',96,16,0,(61,)),
       ('iid128',128,15,4,()),('anti128',128,17,7,()),
       ('weak128',128,13,1,()),('run128',128,15,0,(51,69,91)))
def compact(x):
    return dict(net=x['net'],harm=x['conditional'],robust=x['net_floor'],harm_upper=x['harm_limit'])
def main():
    q=receipt()
    rows=[source()['picks']]
    rows.append(next_table(rows[-1],q['changed']))
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    prior={};extra={}
    need(len({l[1:]for l in ALL+SHIFT})==len(ALL)+len(SHIFT),'distinct')
    for k,law in enumerate(ALL+SHIFT):
        name=law[0]
        D,A,B,(X,Y)=lift(law,blocks,rows)
        e=lambda v:compact(event(v,law,RATE))
        old=e(edge(D,B,Y))
        now=e(edge(D,X,Y))
        if k<len(ALL):
            need(now==compact(q['results'][name]['predecessor']),'episode match')
            prior[name]=old
        else:
            extra[name]=dict(law=law,vs_r9=now,vs_r8=old,vs_r6=e(edge(D,A,Y)),original=e(original(D,Y)))
        print(name,old['net'],now['net'],file=sys.stderr,flush=True)
    return dict(lock=DATA,vs_r8=prior,shifted=extra)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
