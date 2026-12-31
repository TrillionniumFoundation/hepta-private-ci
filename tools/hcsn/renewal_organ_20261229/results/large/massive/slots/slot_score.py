"""Count ordered exact temporal annotations. No dialog content in outputs."""
from slot_data import get,need,sha,save,norm,json
from slot_clock import *
from mass_prompts import Extension
from mass_partition import dump
from collections import Counter
DIGEST='9c75822d9ba744d9b27b369727a11d1c5e45b1993becbff74e62907870976417'
ARMS=('simple','chart','reset','ewma','hcsn')
def route(X,weight):
    need(sha(weight.read_bytes())==DIGEST,'head')
    lex=Extension()
    bits=lex.batch([x for pair in X for x in pair]).astype('i4')
    with np.load(weight,allow_pickle=False)as f:
        q=f['after']
        p=np.argmax(bits@q.astype('i4'),axis=1)
    return p.reshape(-1,2).tolist()
def predict(d,src,weight):
    X=get(src,'x')
    p=route(X,weight)
    raw={k:[[extract(x,k)for x in pair]for pair in X]for k in ARMS}
    save(d,'slot_predictions.json',dict(route=dump(d,'cmd.json',p),pred=dump(d,'spans.json',raw)))
def score(d,base,infer):
    y=get(base,'y')
    p=json.loads((infer/'cmd.json').read_bytes())
    raw=json.loads((infer/'spans.json').read_bytes())
    stats={}
    def scan(key):
        stat={}
        for j in range(2):
            scope=Counter()
            for i,row in enumerate(y):
                label,fields,ok=row[j]
                if label not in (2,9):continue
                gold=[s for s in fields if s[2]in TAGS]
                guess=raw[key][i][j]
                linked=p[i][j]==label
                scope['total']+=1
                scope['route']+=linked
                scope['exact']+=gold==guess and ok
                scope['linked']+=gold==guess and ok and linked
                if gold:
                    scope['timed']+=1
                    scope['good']+=gold==guess and ok and linked
                if any(s[2]==T for s in gold):
                    scope['clock']+=1
                    scope['clock_ok']+=gold==guess and ok and linked
                for field in TAGS:
                    g=[s for s in gold if s[2]==field];b=[s for s in guess if s[2]==field]
                    scope[field+'_tp']+=sum(s in g for s in b);scope[field+'_n']+=len(g);scope[field+'_given']+=len(b)
            stat[j]=dict(scope)
        return stat
    for k in ARMS:
        stats[k]=scan(k)
        print(k,[(v['timed'],v['good'],v['clock'],v['clock_ok'])for v in stats[k].values()],flush=True)
    save(d,'slot_dev.json',stats)
