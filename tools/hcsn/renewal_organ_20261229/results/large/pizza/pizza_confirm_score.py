"""Sealed supplement. Cross-check expected reply count and accept/refuse transitions independently."""
from pathlib import Path
import json,sys
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_ask_score import read,sha,serial,require,ROLE
PLAN='82d71136ba14a8b8afcb09ff2d9435bd89fa9d42dd0e26500b531b3a86d290c3'
SEAL='1b1f9847d836151ffc2a9bb453cc62d8705e27af7755a0ecee15073249eafa19'
def evaluate(d,engine):
    plan=read(d/'pizza_confirm_plan.json',PLAN);seal=read(d/'pizza_confirm_seal.json',SEAL)
    require(seal['plan']==PLAN)
    keys=read(d/'private/confirm_keys.json',plan['keys'])
    q=read(d/'confirm_inputs.json',plan['visible'])
    require(q==[x[0]for x in keys]and len(q)==576)
    pred=read(d/'private/confirm_outputs.json',seal['forecasts'])
    groups=Counter(tuple(sorted(x.items()))for x in q)
    require(Counter(groups.values())=={2:96,4:96})
    result={};checked=0
    for event in plan['modes']:
        counts={'2':Counter(),'4':Counter(),'all':Counter()}
        rows=pred[event];require(len(rows)==len(keys))
        for (x,target,alt,i),(guess,count,capacity)in zip(keys,rows):
            k=x['possible'].bit_count()
            r=1 if event in ('miss1','silent','other_word','stale','vague')or(event=='quarter'and i%4==0)else 2
            require(count==r and capacity==r+int(k==4))
            correct=ROLE[target]
            expected=(correct if event=='clean'or(event=='quarter'and i%4!=0 and (i//4)%4!=0)
                      else ROLE[alt]if event in ('joint','agree_to_wrong')else 0)
            require(guess==expected)
            for group in ('all',str(k)):
                counts[group].update(n=1,good=int(guess==correct),bad=int(guess!=0 and guess!=correct),
                                     blank=int(guess==0),asks=count,returned_bound=capacity)
            checked+=1
        result[event]=counts
    sys.path.insert(0,str(engine))
    import pizza_confirm
    return dict(proof=pizza_confirm.proof(),file=sha(Path(__file__).read_bytes()),checked=checked,seal=SEAL,
                result=result)
if __name__=='__main__':
    d=Path(sys.argv[1]);obj=evaluate(d,Path(sys.argv[2]))
    b=serial(obj)
    with (d/'pizza_confirm_score.json').open('xb')as f:f.write(b)
    print(sha(b),obj['checked'])
    for k,v in obj['result'].items():print(k,dict(v['all']))
