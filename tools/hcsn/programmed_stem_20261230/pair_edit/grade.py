"""Read test labels only after a selected child has been serialized."""
from collections import Counter
from select_fields import *
from bilingual.evaluate import grade
from bilingual.lex import tokens

def evaluate(inputs,grading,lock):
    p=load()
    patches=frozen()
    child=field(p,patches,lock['accepted'])
    require(lock['origin']==digest(p) and lock['child']==digest(child) and not lock['production'])
    every=field(p,patches,list(patches))
    arms={'raw':(p,False,'hia48'),'script':(p,True,'hia48'),
          'selected':(child,True,'hia48'),'all':(every,True,'hia48'),
          'no_theta':(child,True,'no_theta'),'flat':(child,True,'flat'),
          'transformer':(child,True,'transformer')}
    for i in range(1,len(lock['accepted'])):
        arms['generation_'+str(i)]=(field(p,patches,lock['accepted'][:i]),True,'hia48')
    dev=[(index,s,t) for (index,_,s),(k,t) in zip(inputs,grading['dev'],strict=True) if index==k]
    require(len(dev)==len(inputs))
    result={}
    for key,rows in (('reused_dev',dev),('tw_test',grading['held'])):
        gold=[LABELS.index(t) if t in LABELS else -1 for i,s,t in rows]
        predictions={}
        counts={}
        for name,(program,convert,arm) in arms.items():
            prediction=[]
            words=0
            for i,s,t in rows:
                x=encode(fold(s) if convert else s,program)
                prediction.append(predict(x,program,arm))
                words+=len(x)
            predictions[name]=prediction
            counts[name]=grade(prediction,gold)
            counts[name]['hia_calls']=words*378 if arm in ('hia48','no_theta') else 0
        movement={}
        for name,b in predictions.items():
            stats=Counter()
            for a,c,y in zip(predictions['script'],b,gold,strict=True):
                stats['gain' if c==y and a!=y else 'loss' if c!=y and a==y else
                      'same' if a==c else 'other_wrong']+=1
            movement[name]=dict(stats)
        old,o,full=[counts[k] for k in ('script','selected','all')]
        tests=dict(nonzero=bool(lock['accepted']),net=o['correct']>old['correct'],
          false_positives=o['false_positive']<=old['false_positive'],
          macro=o['macro']>old['macro'],selection=o['macro']>full['macro'],
          kernel=o['macro']>max(counts[k]['macro'] for k in ('flat','transformer','no_theta')))
        result[key]=dict(n=len(rows),arms=counts,vs_script=movement,criteria=tests)
    originals={tuple(tokens(fold(s))) for i,s,t in dev}
    return dict(order=[*LABELS,'unsupported_or_rejected'],child=lock['child'],
        shared_token_rows=sum(tuple(tokens(fold(s))) in originals for i,s,t in grading['held']),
        data=result,passed=all(result['tw_test']['criteria'].values()),authority='DENY_ALL',executed=False)

if __name__=='__main__':
    from pathlib import Path
    u=read(sys.argv[1],'inputs')
    l=json.loads((HERE/'CHILD.json').read_bytes())
    require(evolve(u)==l)
    result=evaluate(u,read(sys.argv[2],'grading'),l)
    print(json.dumps(result,sort_keys=True,indent=1,allow_nan=False))
