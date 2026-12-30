"""Roll forward four generations of self-written HIA role weights, without answers."""
import sys,json,time
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_predict as base
from film_graph import mm,key,number
from film_roles import features
from mq_facts import digest,check
HERE=Path(__file__).resolve().parent
PAIRS='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
BODY='755e84ff50a49a58d370d2e0de679135182941cb1024a0a20aa8f509e541a7c4'
OLD='9c921faab7f8a80435cc0859592e732b4cd630d7e0ad1ce0f35cecf80694ebfc'
@lru_cache(maxsize=None)
def keys(t):
    raw=features(t)[5]
    from film_roles import SYN
    seq=tuple(SYN.get(x,x) for x in raw)
    role=tuple(SYN[x] for x in raw if x in SYN and SYN[x] not in ('K','Q','F'))
    return ((0,raw),(1,seq),(2,role))
def unique(bag):
    if len(bag)==1:
        i,n=next(iter(bag.items()))
        if n>=2:return i
    return 0

class Edits:
    def __init__(self,model,engine):
        self.keys={}
        self.used=defaultdict(Counter)
        self.model=model
        self.paths=[None]+sorted(set(model.exact.values()))
        self.codes={s:i for i,s in enumerate(self.paths) if i}
        self.bank=mm.Parent({},engine)
        self.empty=self.bank.fingerprint()
        self.counts=Counter()
        self.loaded={}
        self.stack=[]
    def ref(self,k):
        return key(self.keys[k]),'P'+str(101+k[0])
    def write(self,k,code):
        page,j=mm.address(self.ref(k))
        old=self.bank.lookup(page)
        after=mm.write(old,j,code)
        if after==old:return
        if after==mm.ZERO:self.bank.pages.pop(page,None)
        else:self.bank.pages[page]=after
        self.counts['write' if code else 'erase']+=1
        self.loaded.pop(k,None)
    def get(self,k):
        if k not in self.keys:return 0
        if k not in self.loaded:self.loaded[k]=number(self.bank.get(self.ref(k)))
        return self.loaded[k]
    def apply(self,hist,reverse=False):
        if reverse:
            check(bool(self.stack) and hist==self.stack[-1],'not latest')
        check(bool(hist) and all(src in self.model.exact and type(dst) is str and
              type(n) is int and n>0 for (src,dst),n in hist.items()),'bad batch')
        touched=set()
        for (src,dst),n in hist.items():
            code=self.codes[self.model.exact[src]]
            for k in keys(dst):
                if k not in self.keys:self.keys[k]=1+len(self.keys)
                c=self.used[k]
                c[code]+=(-n if reverse else n)
                check(c[code]>=0,'stale delta')
                if c[code]==0:del c[code]
                touched.add(k)
        for k in touched:self.write(k,unique(self.used[k]))
        if reverse:
            # Undo in LIFO order. Remove the retired suffix from the address book
            # as well as the learned weights. Removing pages alone leaks future keys.
            drop=[k for k in touched if not self.used[k]]
            left=len(self.keys)-len(drop)
            check(all(self.keys[k]>left for k in drop),'requires reverse batch order')
            for k in drop:
                del self.keys[k],self.used[k]
                self.loaded.pop(k,None)
            self.stack.pop()
        else:self.stack.append(hist.copy())
        self.verify()
    def verify(self):
        self.loaded.clear()
        for k,c in self.used.items():
            check(self.get(k)==unique(c),'semantic readback')
    def stats(self):
        return dict(identity=self.bank.fingerprint(),pages=len(self.bank.pages),
            active=[sum(unique(c)!=0 for k,c in self.used.items() if k[0]==i) for i in range(3)],
            conflict=[sum(len(c)>1 for k,c in self.used.items() if k[0]==i) for i in range(3)],
            changes=dict(self.counts),keys=len(self.keys))
    def restore(self,path):
        # Reopen the literal integer weights from disk into a new runtime.
        payload={'pages':[(p,j,list(v)) for (p,j),v in sorted(self.bank.pages.items())],
             'keys':[(list(k),j) for k,j in self.keys.items()],'paths':self.paths}
        pin=base.dump(path,payload)
        check(base.file(path)==pin,'identity')
        data=json.loads(path.read_bytes())
        fresh=mm.Parent({},self.bank.engine)
        fresh.pages={(p,j):tuple(v) for p,j,v in data['pages']}
        mapping={(i,tuple(seq)):j for (i,seq),j in data['keys']}
        check(mapping==self.keys and self.paths==data['paths'] and
              fresh.fingerprint()==self.bank.fingerprint(),'runtime')
        self.bank,self.keys,self.paths=fresh,mapping,data['paths']
        self.verify()
        return pin
    def select(self,form,allowed,previous,limit):
        if form in self.model.exact or not allowed:return previous
        for k in keys(form)[:limit]:
            if k[0]==2 and not any(x in 'ADWGYLTRV' for x in k[1]):continue
            path=self.paths[self.get(k)]
            if path:return path if path[0] in allowed else previous
        return previous
def learn(p):
    check(base.file(p)==PAIRS,'train only')
    thresholds=[329282//k for k in (8,4,2,1)]
    chunks=[]
    bag=Counter()
    with p.open('rb') as f:
        for i,row in enumerate(f,1):
            src,dst=json.loads(row)
            check(src.count('[]')==dst.count('[]')==1,'pair')
            bag[src,dst]+=1
            if i in thresholds:
                chunks.append(bag)
                bag=Counter()
    check(i==thresholds[-1] and not bag and len(chunks)==4,'coverage')
    return chunks

def write_predictions(g,rows,edit,limit,dest):
    count=Counter()
    with dest.open('xb') as f:
        for s,t,plan in rows:
            allowed=g.domain.get(g.code.get(s))
            route=edit.select(t,allowed,plan,limit)
            count['rewritten']+=int(route!=plan)
            names=g.read(s,route)
            count['nonempty']+=int(bool(names))
            count['questions']+=1
            f.write((json.dumps(names,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    return dict(count,identity=base.file(dest))

def experiment(folder,pairs,out):
    t=time.monotonic()
    identity,_=base.body()
    check(identity==BODY,'frozen parent')
    out.mkdir(mode=0o700)
    chunks=learn(pairs)
    engine=mm.CarryNative()
    forms=base.read(folder,'vanilla_train_templates.txt')
    model=base.Roles(forms,(HERE/'film_routes.txt').read_text(),HERE/'weights'/'mq_synapse.json')
    edit=Edits(model,engine)
    reports={}
    states=[edit.empty]
    for i,chunk in enumerate(chunks,1):
        edit.apply(chunk)
        snap=edit.stats()
        snap['checkpoint']=edit.restore(out/f'state{i}.json')
        snap['new_pairs']=sum(chunk.values())
        states.append(snap['identity'])
        reports[i]=snap
    # Before projecting any questions, prove exact rollback to each earlier bank.
    for i in range(4,0,-1):
        edit.apply(chunks[i-1],reverse=True)
        check(edit.bank.fingerprint()==states[i-1],'rollback')
    check(not any(edit.used.values()),'uncleared')
    check(not edit.bank.pages and not edit.keys and not edit.loaded,'empty')
    pre=time.monotonic()
    g=base.Cinema(base.read(folder,'kb.txt'),engine)
    questions=base.read(folder,'blind_questions.jsonl')
    rows=[]
    for item in questions:
        s,form=base.project(json.loads(item))
        idx=g.code.get(s)
        plan=None if idx is None else model.parse(form,g.domain[idx])['pulse']
        rows.append((s,form,plan))
    check(len(rows)==78186,'full')
    outputs={}
    outputs['parent']=write_predictions(g,rows,edit,3,out/'parent.jsonl')
    check(outputs['parent']['identity']==OLD,'parent agreement')
    for i,chunk in enumerate(chunks,1):
        edit.apply(chunk)
        check(edit.bank.fingerprint()==states[i],'reload fingerprint')
        check(edit.restore(out/f'reloaded{i}.json')==reports[i]['checkpoint'],'weight bytes')
        outputs['g'+str(i)]=write_predictions(g,rows,edit,3,out/f'g{i}.jsonl')
    outputs['fine']=write_predictions(g,rows,edit,1,out/'fine.jsonl')
    for i in range(4,0,-1):
        edit.apply(chunks[i-1],reverse=True)
        check(edit.bank.fingerprint()==states[i-1],'second rollback')
    outputs['back']=write_predictions(g,rows,edit,3,out/'back.jsonl')
    check(outputs['back']==outputs['parent'] and g.bank.fingerprint()==g.start,'restore predictions')
    program=base.file(Path(__file__))
    stats=dict(program=program,parent=identity,source=PAIRS,inputs=base.PINS,
               outputs=outputs,snapshots=reports,calls=engine.calls,history=states,
               rollback_replayed=True,graph=g.info,gpu=False,
               seconds=time.monotonic()-t,editor_seconds=pre-t)
    return dict(seal=base.dump(out/'capture.json',stats),capture=stats)
if __name__=='__main__':
    print(json.dumps(experiment(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
