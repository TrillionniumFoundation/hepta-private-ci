"""Synthetic and TRAIN controls for the scoring function only."""
import sys,json,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_metric import *
def assess(root):
    report={}
    for g in TYPES:
        seq=list(group_rows(root,g,'train'))
        p={name:[]for name in ('positive','negative')}
        for s in seq:
            true=[];bad=[];t=[];u=[]
            for q in s['steps']:
                a=q['gold'];i=a['slot'];j=(i+1)%len(s['initial'])
                x=[i,*a['point']];y=[j,*q['rows'][0]['board'][j]]
                true.extend([x]*len(q['rows']));bad.extend([y]*len(q['rows']))
                if s['complete']:t.append(x);u.append(y)
            p['positive'].append(dict(independent=true,chain=t))
            p['negative'].append(dict(independent=bad,chain=u))
        r=score(seq,p,['positive/negative'])
        stats=r['results']['positive']['independent']['all']
        check(stats['joint']==stats['valid']and r['results']['negative']['independent']['all']['joint']==0,'control')
        report[g]=dict(**stats,rollout=r['results']['positive']['replay'])
    n=0
    for x in [[-3,2,0,6,-1],[-4,7,4],[0],[1,1,1,-1]]:
        y=Counter(won=sum(i for i in x if i>0),lost=-sum(i for i in x if i<0))
        got=pair(x,y)
        direct=sum(abs(sum(a*b for a,b in zip(x,t)))>=abs(sum(x)) for t in itertools.product((-1,1),repeat=len(x)))/2**len(x)
        check(got['sign_p']==direct,'probability');n+=1
    fails=0
    for v in ([False,0,1,1],[-1,0,0,0],[3,0,0,0],[1,0,float('nan'),0],[1,1,0,20],[]):
        try:readout(v,3)
        except ValueError:fails+=1
    check(fails==6,'negative')
    return dict(oracle=report,sign_checks=n,bad=fails)
if __name__=='__main__':print(json.dumps(assess(Path(sys.argv[1])),indent=1,sort_keys=True))
