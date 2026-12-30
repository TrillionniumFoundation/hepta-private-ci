"""Retrospective transport test. Does not materialize or train the full checkpoint."""
from pathlib import Path
from hashlib import sha256
from time import monotonic
import json,gzip,sys
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from depth_transport.batch import score_batch,VERSION,COLUMNS,_project,_pool,_pack,_groups
from intent_field.evaluate import read,full,grade,digest,tokenize
from intent_field.field import features,weights,TASKS,select,drive,load_cached
from bilingual.cell import params,encode,choose
from bilingual.evaluate import grade as bilingual_grade,load as paired
from bilingual.lex import LABELS
from intent_fast.fast import ExactStream

ARMS=('prefix','original','uniform','write_off','mismatch','reset_context')
SOURCE='1673f8ba317e3db86007aadcca0099f15718947d42ebf8d856fb8d9db44c8d85'

def check(ok):
    if not ok:
        raise ValueError('unknown source or observation')

def batch(rows,arm):
    if arm=='prefix':
        return score_batch(rows)
    pieces=[]
    for block in _groups(rows):
        q,counts,inv=_pack(block)
        out=_pool(_project(q,counts,'0.1B',arm=arm),counts)[inv]
        out[[not np.any(a) for a in block]]=0.
        pieces.append(out)
    return np.vstack(pieces)

def heads(x,score):
    cut,mat=weights()
    phi=np.stack([features(row,s,cut) for row,s in zip(x,score,strict=True)])
    return {name:np.array([select(a) for a in phi@mat[i].T],dtype='i1')
            for i,name in [(0,'base'),(3,'both')]}

def snips(old,large):
    keys={tuple(tokenize(s)) for s,_ in read(old)[0]}
    rows=[r for r in full(large) if tuple(tokenize(r[0])) not in keys]
    rows.sort(key=lambda r:digest(b'new-commands-v1\0'+r[0].encode()))
    x=[drive(t,load_cached()) for t,_ in rows]
    y=np.array([i for _,i in rows])
    check(len(x)==13765 and sum(map(len,x))==124587)
    ref=json.loads((ROOT/'intent_field/RESULTS.json').read_bytes())['stats']['outcomes']
    orig=heads(x,np.array([ExactStream().feed_scores(a).scores() for a in x]))
    for k,b in orig.items():
        check(digest(b.tobytes())==ref['hia48'][k]['prediction_digest'])
    out={}
    for arm in ARMS:
        print('snips',arm,file=sys.stderr,flush=True)
        preds=heads(x,batch(x,arm))
        out[arm]={k:grade(y,orig[k],v) for k,v in preds.items()}
    better={}
    for k in orig:
        h=out['prefix'][k]
        base=ref['hia48'][k]
        better[k]=dict(no_class_loss=all(a>=b for a,b in zip(h['by_class'],base['by_class'],strict=True)),
           net=h['correct']>base['correct'],vs_alternates=h['correct']>max(out[v][k]['correct'] for v in ARMS[1:]),
           vs_static_and_transformer=h['correct']>max(ref[v][k]['correct'] for v in ('flat','transformer')))
    return dict(n=len(rows),order=TASKS,arms=out,criteria=better,reference_calls=378*sum(map(len,x)))

def cross(view):
    result={}
    p=params()
    ref=json.loads((ROOT/'bilingual/RESULTS.json').read_bytes())['language']
    for loc,rows in paired(view).items():
        print('paired',loc,file=sys.stderr,flush=True)
        x=[encode(s,p) for _,s,_ in rows]
        y=[LABELS.index(t) if t in LABELS else -1 for _,s,t in rows]
        scores={}
        for arm in ('prefix','original','write_off','mismatch'):
            preds=[choose(a,b,p) for a,b in zip(x,batch(x,arm),strict=True)]
            scores[arm]=bilingual_grade(preds,y)
        criterion=scores['prefix']['macro']>max(ref[loc]['outcomes'][k]['macro'] for k in ('hia48','flat','transformer'))
        result[loc]=dict(arms=scores,beats_reference_macro=criterion,
            preserves_rejections=scores['prefix']['false_positive']<=ref[loc]['outcomes']['hia48']['false_positive'])
    return result

if __name__=='__main__':
    check(sha256((ROOT/'depth_transport/batch.py').read_bytes()).hexdigest()==SOURCE and tuple(TASKS)==tuple(COLUMNS))
    valid,large,view=map(Path,sys.argv[1:])
    a=snips(valid,large)
    b=cross(view)
    passed=all(all(z.values()) for z in a['criteria'].values()) and all(
        v['beats_reference_macro'] and v['preserves_rejections'] for v in b.values())
    print(json.dumps(dict(algorithm=VERSION,source=SOURCE,snips=a,paired=b,passed=passed,
                authority='DENY_ALL',executed=False),sort_keys=True,indent=1,allow_nan=False))
