from pathlib import Path
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from intent_fast.fast import ExactStream
from intent_field.field import TASKS,drive,features,load_cached,select,weights
from slot_expansion import consume,LABELS


def check(ok):
    if not ok:
        raise ValueError('bad query or version evidence')


class Interpreter:
    def __init__(self):
        self.model=load_cached()
        self.cut,self.w=weights()

    def route(self,text):
        check(type(text) is str and 1<=len(text)<=4096)
        x=drive(text,self.model)
        model=ExactStream().feed_scores(x)
        s=model.scores()
        phi=features(x,s,self.cut)
        indices=[select(v) for v in self.w@phi]
        return indices,model.calls

    def __call__(self,text,version='both'):
        check(version in ('base','both'))
        ids,n=self.route(text)
        idx=ids[-1] if version=='both' else ids[0]
        task=TASKS[idx] if idx>=0 else None
        result=consume(task,text)
        check(result['authority']=='DENY_ALL' and not result['executed'])
        return dict(**result,hia_calls=n,version=version)

if __name__=='__main__':
    print(json.dumps(Interpreter()(*sys.argv[1:]),sort_keys=True,ensure_ascii=False))
