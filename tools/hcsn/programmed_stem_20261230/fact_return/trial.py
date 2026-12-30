"""Blind inference records contain no labels, supports or task ID."""
from pathlib import Path
from collections import Counter
import sys,re,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import source as S
from program import Resolver,Memory,Reject,WORDS
from lookup import Lookup

WEIGHTS=HERE/'WEIGHTS.json'
ARMS=('main','direct','no_writes','carry','history','time','no_coref')
SPLIT='train'


def view(raw):
    """Yield only story boundaries and visible text. Drop everything after tab one."""
    for row in raw.decode('utf-8').splitlines():
        n,message=row.split(' ',1)
        yield int(n)==1,message.split('\t',1)[0].strip()


def gold(raw):
    return [row.split('\t')[1].strip() for row in raw.decode('utf-8').splitlines() if '\t' in row]


def signature(context):
    # Across all selected tasks, discard earlier questions, labels, supports and indices.
    seen={}
    group={w:i for i,words in enumerate(WORDS) for w in words}
    def rename(m):
        w=m[0]
        if w not in group:
            return w
        g=group[w]
        mapping=seen.setdefault(g,{})
        return 'POL'[g]+str(mapping.setdefault(w,len(mapping)))
    text='\n'.join(' '.join(s.lower().split()) for s in context)
    return S.sha(text.encode()),S.sha(re.sub('[a-z]+',rename,text).encode())


class Reader:
    def __init__(self,resolver,arm):
        self.resolver=resolver
        self.arm=arm
        self.reset()

    def reset(self):
        self.memory=Lookup() if self.arm=='direct' else Memory(self.resolver.control,self.arm)
        self.last=()
        self.failed=None

    def feed(self,text):
        ask=text.endswith('?')
        if self.failed:
            return (None,self.failed) if ask else None
        try:
            if ask:
                op=self.resolver.query(text)
                return self.memory.query(op),'ok'
            e=self.resolver.statement(text,() if self.arm=='no_coref' else self.last)
            self.memory.update(e)
            self.last=e[1]
        except Reject as exc:
            if ask:
                return None,str(exc)
            self.failed='context_'+str(exc)
        return None


def predict(messages,resolvers):
    # No file paths, dataset name, task index, labels or supports are arguments.
    readers={a:Reader(resolvers[int(a=='direct')],a) for a in ARMS}
    history=[]
    records=[]
    for reset,sentence in messages:
        if reset:
            for r in readers.values():
                r.reset()
            history=[]
        outputs={arm:r.feed(sentence) for arm,r in readers.items()}
        if sentence.endswith('?'):
            records.append((signature([*history,sentence]),outputs))
        else:
            history.append(sentence)
    return records


def score(rows,answers):
    S.need(len(rows)==len(answers),'labels')
    by_arm={k:Counter() for k in ARMS}
    failures=Counter()
    disagreed=0
    for (_,items),truth in zip(rows,answers,strict=True):
        disagreed+=items['main']!=items['direct']
        for arm,(guess,status) in items.items():
            stats=by_arm[arm]
            stats['n']+=1
            if guess==truth:
                stats['exact']+=1
            elif guess is None:
                stats['rejected']+=1
                if arm=='main':
                    failures[status]+=1
            elif sorted(guess.split(','))==sorted(truth.split(',')):
                stats['only_order']+=1
                if arm=='main':
                    failures['only_order']+=1
            else:
                stats['wrong']+=1
                if arm=='main':
                    failures['wrong_answer']+=1
    return dict(arms=by_arm,failures=failures,disagreed=disagreed)


def run(raw,split):
    shared=Resolver(WEIGHTS)
    direct=Resolver(WEIGHTS,True)
    panels={}
    # Materialize prediction records for the entire split before reading the labels.
    pending=[]
    for i,name,data in S.members(raw,split):
        outputs=predict(view(data),(shared,direct))
        pending.append((i,name,data,outputs))
        print(split,'inferred',i,len(outputs),flush=True)
    train=[set(),set()]
    if split=='test':
        for _,_,data in S.members(raw,'train'):
            ctx=[]
            for reset,s in view(data):
                if reset:
                    ctx=[]
                if s.endswith('?'):
                    for k,sig in enumerate(signature([*ctx,s])):
                        train[k].add(sig)
                else:
                    ctx.append(s)
    seen=[set(),set()]
    for i,name,data,res in pending:
        labels=gold(data)
        full=score(res,labels)
        sets={}
        for k,key in enumerate(('raw_novel','shape_novel')):
            keep=[]
            overlap=rep=0
            for j,(s,_) in enumerate(res):
                t=s[k]
                if t in train[k]:
                    overlap+=1
                elif t in seen[k]:
                    rep+=1
                else:
                    keep.append(j)
                seen[k].add(t)
            sets[key]=dict(train_overlap=overlap,duplicate=rep,
                **score([res[j] for j in keep],[labels[j] for j in keep]))
        key=S.sha(json.dumps(res,sort_keys=True,separators=(',',':')).encode())
        panels[i]=dict(source=S.sha(data),predictions=key,full=full,**sets)
        m=full['arms']['main']
        print(split,i,m,full['failures'],full['disagreed'],flush=True)
    return dict(split=split,tasks=panels,source=S.PIN,weights=S.sha(WEIGHTS.read_bytes()))


if __name__=='__main__':
    S.need(sys.argv[2] in ('train','test'),'split')
    result=run(S.obtain(sys.argv[1]),sys.argv[2])
    with Path(sys.argv[3]).open('x') as out:
        out.write(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n')
