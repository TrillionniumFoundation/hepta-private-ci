"""Cross-partition evaluation only. Return counts and hashes, no input strings."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json,gzip,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.lex import tokens,encode,load,LABELS
from bilingual.evaluate import grade,load as old_view
from bilingual_slots import TASKS,parse
from calendar_eval.score import require,gold,report
from clock_spans import extract
from clock_spans.evaluate import readout,check_lock
from semantic_transport.semantic import predict_batch
from pair_edit.edits import fold
ARMS=('clock','full','transformer','static','no_theta','write_off','reset_pair','reset_source','mismatch')
PIN={'../semantic_transport/semantic.py':'210c2a23baba8c6778464b6264b06a44d3e554d7a67387bca315ccd978c741ac',
     '../semantic_transport/WEIGHTS.json':'46a4b59c4423f4da53be115f5188df982b0ed88e626d32c27e7b0e7c5a67a2f7',
     '../clock_spans/LOCK.json':'120d832b638e24630b0307cb8ca732d80ce55c3eb356c6a45c107ff422cc9f73'}

def views(path):
    check_lock()
    for key,expect in PIN.items():
        require(sha256((HERE/key).read_bytes()).hexdigest()==expect)
    d=json.loads((HERE/'SOURCE.json').read_bytes())
    data={}
    for tag,m in sorted(d['views'].items()):
        raw=gzip.decompress((path/(tag+'.gz')).read_bytes())
        require(sha256(raw).hexdigest()==m['sha256'])
        rows=json.loads(raw)
        require(len({r[0] for r in rows})==len(rows)==m['n'])
        if tag.startswith('zh-TW'):
            require(all(len(fold(s))==len(s) for i,s,t,a in rows))
            rows=[[i,fold(s),t,fold(a) if a else a] for i,s,t,a in rows]
        data[tag]=rows
    prev=old_view(path/'massive-view.gz')
    old=[(i,s,t) for rc in prev.values() for i,s,t in rc]
    old.extend((i,s,t) for k,v in data.items() if not k.endswith('train') for i,s,t,a in v)
    old_keys={i for i,s,t in old}
    old_lex={tuple(tokens(s)) for i,s,t in old}
    pairs=[[(i,t) for i,s,t,a in rows] for k,rows in data.items() if k.endswith('train')]
    require(len(pairs)==3 and pairs[0]==pairs[1]==pairs[2])
    require(not {i for i,t in pairs[0]}&old_keys)
    return data,old_lex

def predict(rows):
    p=load()
    lookup={}
    xs=[]
    inverse=[]
    words=0
    for _,s,_,_ in rows:
        x=encode(s,p)
        words+=len(x)
        key=x.astype('u1').tobytes()
        if key not in lookup:
            require(np.array_equal(x,np.frombuffer(key,dtype='u1').reshape((-1,7))))
            lookup[key]=len(xs)
            xs.append(x)
        inverse.append(lookup[key])
    pred={name:predict_batch(xs,name)[inverse].astype(int).tolist() for name in ARMS}
    return pred,dict(words=words,distinct_matrices=len(xs),clock_calls=sum(map(len,xs))*378)

def changes(old,new):
    return dict(gain=sum(b and not a for a,b in zip(old,new,strict=True)),
                loss=sum(a and not b for a,b in zip(old,new,strict=True)))

def classify(rows,pred):
    y=[LABELS.index(t) if t in LABELS else -1 for _,_,t,_ in rows]
    c={arm:grade(a,y) for arm,a in pred.items()}
    hits={arm:[b==a and b>=0 for b,a in zip(y,q,strict=True)] for arm,q in pred.items()}
    f,ref=c['full'],c['clock']
    tests=dict(benefit=f['correct']>ref['correct'] and f['macro']>ref['macro']
                       and f['false_positive']<=ref['false_positive'],
               mechanism=f['macro']>max(c[j]['macro'] for j in ARMS if j!='full'))
    return dict(scores=c,positive_vs_clock={k:changes(hits['clock'],v) for k,v in hits.items()},
                tests=tests)

def spans(rows,pred,loc):
    context=(dict(now='2027-01-04T10:00:00-05:00',timezone='America/New_York') if loc=='en-US'
             else dict(now='2027-01-04T10:00:00+08:00',timezone='Asia/Shanghai'))
    counts={k+'_'+e:Counter() for k in ('named','clock','full') for e in ('old','new')}
    exact={k:[] for k in counts}
    for i,(_,s,t,annot) in enumerate(rows):
        supported=t in TASKS
        require(supported==bool(annot))
        aligned,truth=gold(s,annot) if supported else (True,Counter())
        temp={}
        for policy in ('named','clock','full'):
            tid=pred[policy][i] if policy!='named' else -1
            routed=t if policy=='named' and supported else LABELS[tid] if tid>=0 else None
            if routed in TASKS and routed not in temp:
                legacy=parse(routed,s,**context)
                require(not legacy['executed'] and legacy['authority']=='DENY_ALL')
                temp[routed]=[readout(legacy['spans'],s,legacy=True),readout(extract(routed,s),s)]
            for mode,z in zip(('old','new'),temp.get(routed,[Counter(),Counter()]),strict=True):
                k=policy+'_'+mode
                if not supported:
                    counts[k].update(negative=1,off_domain=int(bool(z)),off_domain_spans=z.total())
                    continue
                correct=aligned and t==routed
                good=correct and truth==z
                if truth:
                    exact[k].append(good)
                counts[k].update(n=1,unaligned=int(not aligned),tagged=int(bool(truth)),
                    labels=truth.total(),extracted=z.total(),matched=(truth&z).total() if correct else 0,
                    untagged_fp=int(bool(z) and not truth),task_correct=int(t==routed),
                    complete=int(good),complete_nonempty=int(good and bool(truth)))
    scores={k:report(c) for k,c in counts.items()}
    contrasts={}
    for a,b in (('named_old','named_new'),('clock_old','clock_new'),('full_old','full_new'),
                ('clock_old','full_new'),('clock_new','full_new')):
        x,y=scores[a],scores[b]
        tests=dict(positive=y['complete_nonempty']>x['complete_nonempty'],f1=y['f1']>x['f1'],
                   untagged=y['untagged_fp']<=x['untagged_fp'],outside=y['off_domain']<=x['off_domain'])
        contrasts[a+'_to_'+b]=dict(**changes(exact[a],exact[b]),tests=tests,passed=all(tests.values()))
    return dict(scores=scores,comparisons=contrasts)

def run(path):
    data,seen=views(path)
    out={}
    for name,rows in data.items():
        print(name,file=sys.stderr,flush=True)
        pred,cost=predict(rows)
        task=classify(rows,pred)
        if name=='zh-TW-test':
            old=json.loads((HERE.parent/'pair_edit/RESULTS.json').read_bytes())
            require(old['data']['tw_test']['arms']['script']['digest']==task['scores']['clock']['digest'])
        common=sum(tuple(tokens(s)) in seen for _,s,_,_ in rows) if name.endswith('train') else None
        out[name]=dict(n=len(rows),old_surface=common,compute=cost,
                       intent=task,spans=spans(rows,pred,name[:5]))
    return dict(authority='DENY_ALL',executed=False,views=out,
                passed=all(all(v['intent']['tests'].values()) and
                  all(v['spans']['comparisons'][k]['passed'] for k in
                     ('named_old_to_named_new','clock_old_to_clock_new',
                      'full_old_to_full_new','clock_old_to_full_new')) for v in out.values()))
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
