"""All models receive only the same numeric event matrix. No learning in this file."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from pathlib import Path
import json,sys
import numpy as np
from scipy.stats import binomtest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from intent.route import ROOT,select,state_scores
from intent.weights import TASKS,load,drive,HERE
from intent_control.transformer import transformer

ARMS=('hia48','clock','no_theta','reset','reverse','flat','sum','max','transformer')

def digest(b):
    return sha256(b).hexdigest()


def read(data):
    items=[]
    encodings={}
    for row in json.loads((HERE/'SOURCES.json').read_bytes())['files']:
        raw=(data/Path(row['path']).name).read_bytes()
        h=sha1(b'blob %d\0'%len(raw)+raw).hexdigest()
        if h!=row['sha'] or len(raw)!=row['size']:
            raise ValueError('unexpected validation file')
        try:
            s=raw.decode('utf-8-sig')
            enc='utf8'
        except UnicodeDecodeError:
            s=raw.decode('latin-1')
            enc='latin1'
        encodings[h]=enc
        bundle=json.loads(s)
        name=Path(row['path']).parent.name
        if list(bundle)!=[name]:
            raise ValueError('unexpected outer dictionary')
        for part in bundle[name]:
            query=''.join(fragment['text'] for fragment in part['data'])
            if not query.strip():
                raise ValueError('blank command')
            items.append((query,TASKS.index(name)))
    items.sort(key=lambda pair:digest(b'hepta-intent-order-v1\x00'+pair[0].encode()))
    return items,encodings


def predict(x,m):
    output={}
    calls=0
    for arm in ARMS:
        if arm=='sum':
            score=x.sum(0)
        elif arm=='max':
            score=x.max(0)
        elif arm=='transformer':
            score=transformer(x)
        else:
            score,n=state_scores(x,m,arm)
            calls+=n
        if not np.isfinite(score).all() or score.shape!=(7,):
            raise ValueError('bad scores')
        output[arm]=score
    result=[select(output[arm]) for arm in ARMS]
    return result,calls,float(abs(output['hia48']-output['clock']).max())


def grade(rows,truth):
    result={}
    v=rows[:,0]
    for k,arm in enumerate(ARMS):
        u=rows[:,k]
        cm=np.zeros((7,8),dtype=int)
        np.add.at(cm,(truth,u),1)
        wins=int(((v==truth)&(u!=truth)).sum())
        losses=int(((v!=truth)&(u==truth)).sum())
        p=binomtest(wins,wins+losses,.5,'greater').pvalue if wins+losses else 1.
        result[arm]=dict(correct=int((u==truth).sum()),abstain=int((u==-1).sum()),
          predicted_sha256=digest(u.astype('i1').tobytes()),confusion_last_column_abstain=cm.tolist(),
          by_task=cm.diagonal().tolist(),favors_primary=wins,favors_control=losses,
          differences=int(sum(v!=u)),p_one_sided=p,p_adjusted=min(1.,p*(len(ARMS)-2)))
    primary=result['hia48']
    controls=[result[arm] for arm in ARMS[2:]]
    strongest=max(c['correct'] for c in controls)
    ok=all(primary['correct']>c['correct'] and c['p_adjusted']<.05 for c in controls)
    ok=ok and all((np.array(primary['by_task'])>=c['by_task']).all() for c in controls if c['correct']==strongest)
    return result,ok


def run(data):
    model=load()
    items,codecs=read(data)
    # The input side is determined solely by the first element of each pair.
    all_predictions=[]
    calls=0
    delta=0.
    queries=defaultdict(set)
    evidence=defaultdict(Counter)
    lengths=[]
    for text,_ in items:
        x=drive(text,model)
        pred,n,err=predict(x,model)
        lengths.append(len(x))
        all_predictions.append(pred)
        calls+=n
        delta=max(delta,err)
    y=np.array([item[1] for item in items])
    result,ok=grade(np.array(all_predictions),y)
    for s,j in items:
        queries[s].add(j)
        evidence[drive(s,model).astype('u1').tobytes()][j]+=1
    return dict(tasks=TASKS,rows=len(items),file_encodings=codecs,unique_text=len(queries),
        conflicting_text=sum(len(v)>1 for v in queries.values()),unique_drives=len(evidence),
        ambiguous_drives=sum(len(v)>1 for v in evidence.values()),
        optimistic_deterministic_correct=sum(max(v.values()) for v in evidence.values()),
        weights=digest((HERE/'WEIGHTS.json').read_bytes()),addresses=len(model['lexicon']),
        occupied=sum(sum(n>0 for n in v) for v in model['lexicon'].values()),
        calls=calls,tokens=sum(lengths),max_length=max(lengths),max_abs_score_error=delta,
        strong_advantage=ok,arms=result,executed=False,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
