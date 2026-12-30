"""End-to-end request replay with logical fork, restoration, revocation and expiry."""
from collections import Counter
from pathlib import Path
import json,sys
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from slot_replay.score import (HERE,Interpreter,check,samples,digest,tokenize,measure,
                               summary,verify,TASKS,consume)
from slot_memory import route


class Router:
    def __init__(self):
        self.model=Interpreter()

    def read(self,s):
        self.last,count=self.model.route(s)
        return self.last,count


def run(valid,large=None):
    verify()
    rows=samples('intent',valid)
    if large:
        originals={tuple(tokenize(t)) for t,_,_ in rows}
        rows=[x for x in samples('intent_field',large) if tuple(tokenize(x[0])) not in originals]
    prefix=b'new-commands-v1\0' if large else b'hepta-intent-order-v1\0'
    rows.sort(key=lambda x:digest(prefix+x[0].encode()))
    old=json.loads((HERE/('FULL.json' if large else 'VALIDATION.json')).read_bytes())
    model=Router()
    stats={k:Counter() for k in (*TASKS,'total')}
    joint=Counter()
    status=Counter()
    changes=Counter()
    before=sha256()
    after=sha256()
    calls=0
    for text,task,truth in rows:
        out=route(model,text)
        calls+=out['hia_calls']
        pred=model.last[-1]
        old_result=consume(TASKS[pred] if pred>=0 else None,text)
        before.update(json.dumps(old_result,sort_keys=True,separators=(',',':')).encode()+b'\n')
        check(out==route(model,text,mode='dict'))
        after.update(json.dumps(out,sort_keys=True,separators=(',',':')).encode()+b'\n')
        key=out['status']
        status[key]+=1
        if key=='draft':
            check(out['slots'] and out['slots']==old_result['slots'] and out['spans']==old_result['spans'])
        else:
            check(key in ('unresolved_intent','review') and not out['slots'] and not out['spans'])
        value=measure(task,truth,out,text)
        hit=int(key=='draft' and value['exact'])
        value['exact']=hit
        joint['correct' if hit else 'incorrect_or_missing']+=1
        changes['same' if hit==measure(task,truth,old_result,text)['exact'] else
                'gain' if hit else 'loss']+=1
        stats[task].update(value)
        stats['total'].update(value)
    check(before.hexdigest()==old['edited_digest'] and calls==old['hias'])
    return dict(n=len(rows),status=status,changes=changes,joint=joint,hias_per_arm=calls,
      previous=before.hexdigest(),digest=after.hexdigest(),wrong_drafts=status['draft']-joint['correct'],
      results={k:summary(v) for k,v in stats.items()},authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
