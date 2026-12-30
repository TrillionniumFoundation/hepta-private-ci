from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_future_input import prepare,b,p
from mq_future import Common
from collections import Counter

def profile(scores):
    out={}
    for k in ('signatures','branches','entry_floor','entries','gap'):
        col=sorted(s[k] for s in scores)
        out[k]=dict(low=col[0],median=col[len(col)//2],high=col[-1],total=sum(col))
        if k in ('branches','gap'):out[k]['histogram']=dict(Counter(col))
    out['joint_exact']=sum(s['gap']==0 for s in scores)
    return out

def run(source,sealed):
    D,E,base,env,starts,old,colors=prepare(source,sealed)
    comp=Common(env,old,colors)
    anchors=sorted(set(starts))
    result=dict(anchors=len(anchors),actions=len({k[1] for k in base}),cases=len(starts),old_colors=len(set(colors)))
    for H in (2,3,4):
        scores=[]
        for s in anchors:
            y=comp.solve(s,H)
            y.pop('assignment')
            scores.append(dict(**y,gap=y['entries']-y['entry_floor']))
        result[str(H)]=profile(scores)
    return result

if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),separators=(',',':')))
