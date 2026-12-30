"""Replay protocol, never use sample ids or labels to determine primary predictions."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json,math
from pathlib import Path
from field import HERE, LABELS, N,E,C, Machine,sensor,opposite,project,tokens

PINS={'train':(250,'19b55166f736e87ce7f5b2f965ff110b72c2287c'),
      'dev':(103,'176ecfd1732dc8639f38161418b1fef9b23a6882')}
REPO='https://github.com/nytud/HuCommitmentBank'
COMMIT='792ee3e552345b96ad12d58da73d5c37969b8d63'
ARMS=['majority','any_negative','nearest_negative','nearest_scope','old_binary',
      'lexical_only','nearest_lexical','train_token_vote','train_state_vote',
      'remove_negation','remove_modal','remove_question','remove_projection',
      'without_inversion','projection','selective_backoff']
PRIMARY='projection'
def digest(data):
    return sha256(data).hexdigest()

def dump(z):
    return (json.dumps(z,sort_keys=True,ensure_ascii=False,indent=1)+'\n').encode()

def seal():
    files=['evaluate.py','field.py','FIELD.json','PROTOCOL_ZH.md',
        '../role_scope/FIELD.json','../hia_theta.py']
    return dict(repo=REPO,commit=COMMIT,blobs=PINS,files={n:digest((HERE/n).read_bytes()) for n in files},
                primary=PRIMARY,arms=ARMS,restricted='covered')

def read(data,split):
    n,id_=PINS[split]
    buf=(data/f'hucb_{split}.json').read_bytes()
    assert sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==id_
    rows=json.loads(buf.decode('utf-8-sig'))
    assert len(rows)==n and all(r['label'] in LABELS for r in rows)
    return rows,digest(buf)

def vote(scores):
    return max(range(3),key=lambda y:scores[y])

def index(row):
    return tuple(tuple(tokens(row[name])) for name in ('premise','hypothesis'))

def prepare(rows,m):
    return [(s,*m.evaluate(s)) for x in rows for s in [sensor(x['premise'],x['hypothesis'])]]

class Comparators:
    def __init__(self,rows,train):
        self.words=defaultdict(Counter)
        self.modes=defaultdict(Counter)
        y=[LABELS.index(x['label']) for x in rows]
        self.majority=vote(Counter(y))
        for (s,mode,_),truth in zip(train,y,strict=True):
            self.words[s['word']][truth]+=1
            self.modes[s['kind'],mode][truth]+=1

    def predict(self,s,mode,y):
        k=s['kind']
        neg,q,m=(bool(mode&mask) for mask in (1,2,4))
        def oriented(v):
            return opposite(v) if s['flip'] else v
        local=s['local_neg']
        chosen=vote(self.words[s['word']]) if s['word'] and s['word'] in self.words else self.majority
        by_mode=vote(self.modes[k,mode]) if (k,mode) in self.modes else self.majority
        out=dict(majority=self.majority,any_negative=C if s['neg'] else E,
            nearest_negative=C if local else E,
            nearest_scope=oriented(N if q or m else (C if local else E)),
            # Old scope has no distinction between refutation and lack of commitment.
            old_binary=N if mode else E,
            lexical_only=oriented(project(k,False,False,False)),
            nearest_lexical=oriented(project(k,local,q,m)),
            train_token_vote=chosen,train_state_vote=by_mode,
            remove_negation=oriented(project(k,False,q,m)),
            remove_modal=oriented(project(k,neg,q,False)),
            remove_question=oriented(project(k,neg,False,m)),
            remove_projection=oriented(project('commit' if k=='project' else k,neg,q,m)),
            without_inversion=project(k,neg,q,m),projection=y,
            selective_backoff=y if s['covered'] else self.majority)
        assert list(out)==ARMS and all(0<=i<3 for i in out.values())
        return out

def score(y,v,parent):
    cm=[[0]*3 for _ in range(3)]
    for a,b in zip(y,v,strict=True):cm[a][b]+=1
    f1=[]
    for i in range(3):
        z=sum(cm[i])+sum(x[i] for x in cm)
        f1.append(2*cm[i][i]/z if z else 0.)
    exact=sum(cm[i][i] for i in range(3))
    wins=sum(a==p and b!=a for a,b,p in zip(y,v,parent,strict=True))
    losses=sum(a!=p and b==a for a,b,p in zip(y,v,parent,strict=True))
    n=wins+losses
    # A descriptive two-sided sign test on correctness changes, not corrected for multiple arms.
    tail=min(1.,2*sum(math.comb(n,k) for k in range(min(wins,losses)+1))/2**n)
    return dict(n=len(y),exact=exact,accuracy=exact/len(y) if y else None,
        macro_f1=sum(f1)/3 if y else None,per_class_f1=f1,confusion_gold_rows=cm,
        projection_gain=wins,projection_loss=losses,paired_two_sided=tail)

def sizes(xs):
    z=Counter(xs)
    return dict(keys=len(z),examples_in_repeated_keys=sum(n for n in z.values() if n>1))

def inspect(rows,prep,train,cmp):
    groups=defaultdict(list)
    def take(group,idx):
        groups[group].append(idx)
    tr={index(x) for x in train}
    pr={key[0] for key in tr}
    hy={key[1] for key in tr}
    pairs=[index(x) for x in rows]
    pred=[]
    for i,((s,mode,y),key) in enumerate(zip(prep,pairs,strict=True)):
        out=cmp.predict(s,mode,y)
        pred.append(out)
        take('all',i)
        take('covered' if s['covered'] else 'outside',i)
        take('unknown_form' if s['word'] and s['word'] not in cmp.words else
             'seen_form' if s['word'] else 'no_form',i)
        if key not in tr:take('fresh_pair',i)
        if key[0] not in pr and key[1] not in hy:take('both_texts_fresh',i)
        if mode&1:take('odd_negative',i)
        if mode&2:take('question',i)
        if mode&4:take('conditional_modal',i)
        if s['neg']:take('any_negation',i)
        if s['flip']:take('content_inversion',i)
        if s['aligned']:take('aligned',i)
        if s['marker']:take('complementizer',i)
        if s['covered'] and y!=N:take('covered_committed',i)
        take('semantic/'+s['kind'],i)
    y=[LABELS.index(r['label']) for r in rows]
    ceilings={}
    for key in ('state_only','state_with_form'):
        buckets=defaultdict(Counter)
        for (s,v,_),label in zip(prep,y,strict=True):
            base=(s['kind'],v,s['flip'])
            if key=='state_with_form':base+=(s['word'],)
            buckets[base][label]+=1
        ceilings[key]=dict(buckets=len(buckets),
            mixed=sum(len(f)>1 for f in buckets.values()),
            exact_oracle=sum(max(f.values()) for f in buckets.values()))
    result={}
    for name,ids in sorted(groups.items()):
        gold=[y[i] for i in ids]
        ref=[pred[i][PRIMARY] for i in ids]
        main=name in ('all','covered','outside','unknown_form','both_texts_fresh')
        arms=ARMS if main else ['majority','nearest_scope','nearest_lexical',PRIMARY]
        result[name]={arm:score(gold,[pred[i][arm] for i in ids],ref) for arm in arms}
    return dict(oracle=ceilings,labels=LABELS,gold_counts=[y.count(i) for i in range(3)],scores=result,
        overlap_train=dict(pairs=sum(k in tr for k in pairs),premises=sum(k[0] in pr for k in pairs),
             hypotheses=sum(k[1] in hy for k in pairs)),within=sizes(pairs),
        decisions_aggregate_sha256=digest(dump(pred)),
        covered=len(groups['covered']),n=len(y),abstain=len(y)-len(groups['covered']))

def run(data,split):
    m=Machine(json.loads((HERE/'FIELD.json').read_bytes()))
    tests=m.check()
    rows,train_digest=read(data,'train')
    start=m.calls
    vec=prepare(rows,m)
    trained=Comparators(rows,vec)
    if split=='dev':
        test,obs_digest=read(data,split)
        start=m.calls
        prep=prepare(test,m)
    else:test,obs_digest,prep=rows,train_digest,vec
    out=inspect(test,prep,rows,trained)
    out.update(split=split,train_digest=train_digest,file_digest=obs_digest,
        hia_calls_for_this_split=m.calls-start,state_checks=tests,lock=digest(dump(seal())))
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('mode',choices=['train','dev','lock'])
    a=p.parse_args()
    if a.mode=='lock':print(dump(seal()).decode(),end='')
    else:
        if a.mode=='dev':assert (HERE/'LOCK.json').read_bytes()==dump(seal())
        print(dump(run(a.data,a.mode)).decode(),end='')
