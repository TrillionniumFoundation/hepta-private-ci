"""Inference from a sealed label vector, COO coordinates and F32 HCSN head. No task data or grading."""
from pathlib import Path
import base64,sys,json,re,threading,tempfile
from contextlib import contextmanager
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'fact_decision'),str(D.parent/'stem_capacity')]
from features import Basis
from worlds import Weights,Native,Segment,Blind,temporal,pack,sha,Dictionary
from graph import key,words
from model import CUES
from bank import events,request,factors,physical_score
if not __debug__:raise RuntimeError('assertions required')
def need(x):
    if not x:raise ValueError('profile')
def unique(pairs):
    d=dict(pairs)
    need(len(d)==len(pairs))
    return d
def parse(b):
    return json.loads(b.decode('utf8'),object_pairs_hook=unique)
def clean(s,n):
    need(type(s)==str and 0<len(s.encode('utf8'))<=n and s.strip()==s and s.isprintable())
    return s
def named(t):
    need(type(t) in (tuple,list) and len(t)==3)
    a,r,b=t
    for x in (a,b):
        clean(x,256)
        need(0<len(key(x))<=40)
    need(re.fullmatch('P[1-9][0-9]{0,5}',r))
    return a,r,b
def seal(prior,groups,head):
    need(len(prior)<=30000 and len(groups)<=4096 and len(head)==8192)
    p=sorted(set(map(named,prior)))
    gs=[sorted(set(map(named,g))) for g in groups]
    need(all(0<len(g)<=4 for g in gs))
    lex=Dictionary(p+[e for g in gs for e in g])
    def code(part):
        d,drop=lex.encode(part)
        need(not drop)
        return [[x,r,y] for (x,r),ys in sorted(d.items()) for y in ys]
    b=code(p)
    changes=[code(part) for part in gs]
    need(len(set(map(pack,changes)))==len(gs))
    need(all(len({(a,r) for a,r,y in g})==len(g) for g in changes))
    labels=[lex.labels[i] for i in range(1,len(lex.labels)+1)]
    return pack(dict(schema='Hepta.Fact.1',prior=b,groups=changes,labels=labels,lex=lex.digest,
                  head=base64.b64encode(head).decode('ascii')))+b'\n'
class LocalBasis(Basis):
    # Bypass the upstream shared LRU counter, which otherwise retains every retired model.
    def witness(self,path):
        return Basis.witness.__wrapped__(self,path)
def read(blob):
    need(0<len(blob)<=8388608)
    data=parse(blob)
    need(data['schema']=='Hepta.Fact.1')
    head=base64.b64decode(data['head'],validate=True)
    names=['']+data['labels']
    def decode(rows):
        for i,r,j in rows:
            need(all(type(x)==int and x>0 for x in (i,r,j)))
            yield names[i],'P'+str(r),names[j]
    p=list(decode(data['prior']))
    gs=[list(decode(g)) for g in data['groups']]
    need(seal(p,gs,head)==blob)
    basis=LocalBasis(gs,prior=p)
    need(basis.lex.digest==data['lex'])
    return p,gs,head,basis
class Gate:
    def __init__(self,raw):
        self.weights=np.frombuffer(raw,'<f4').reshape((16,128))
        self.x,self.y=events(16)
        self.cache={}
        self.full=physical_score(factors(2048,30,16),self.weights)
        need(np.isfinite(self.full).all() and np.min(np.abs(self.full))>.94 and np.max(np.abs(self.full))<2)
    def sign(self,event):
        if event is None:return False
        i,j=event
        if (i,j) not in self.cache:
            v=request(2048,30,16,self.weights,self.x[i],self.y[j])
            assert abs(v)>.94 and (v>0)==(self.full[i,j]>0)
            self.cache[i,j]=bool(v>0)
        return self.cache[i,j]
class Stop(Exception):pass

ZH={'作者':(50,'author'),'开发者':(178,'developer'),'雇主':(108,'employer'),
    '首席执行官':(169,'CEO'),'总部':(159,'headquarters'),'所在国':(17,'country'),
    '首都':(36,'capital'),'国籍':(27,'citizenship'),'货币':(38,'currency'),
    '官方语言':(37,'official language'),'所在洲':(30,'continent')}
def question(s):
    if not s.startswith('「'):return s,None,None
    m=re.fullmatch(r'「([^「」]+)」((?:的[^的是？?]+){2,4})是(?:谁|什么|哪里)[？?]',s)
    if not m:raise Stop()
    subject,items=m.groups()
    names=items.split('的')[1:]
    if not all(n in ZH for n in names):raise Stop()
    seq=[ZH[n] for n in names]
    english='What is the '+' of the '.join(word for r,word in reversed(seq))+' of '+subject+'?'
    return english,tuple(r for r,word in seq),subject

# Estimate a conservative upper bound on path enumeration without populating the trace cache.
def limit(reader,q):
    tokens=words(q)
    need(0<len(tokens)<=96)
    anchors=reader.lex.locate(tokens)
    if len(anchors)>8:raise Stop()
    cache={}
    def count(a,k):
        if (a,k) not in cache:
            total=0
            for r,b,*_ in reader.cell.by.get(a,()):
                total+=1+(count(b,k-1) if k>1 else 0)
                if total>8192:raise Stop()
            cache[a,k]=total
        return cache[a,k]
    if sum(count(a,4) for j,h,a in anchors)>8192:raise Stop()
    hits={}
    total=0
    for j,h,a in anchors:
        for t in reader.cell.trace(a):
            n=1
            for x,r,y in t:
                if r not in hits:
                    hits[r]=1+len({i for cue,w in CUES.get(r,()) for i in range(len(tokens)) if tokens[i:i+len(cue)]==cue})
                n*=hits[r]
            total+=n
            if total>80000:raise Stop()

class Image:
    def __init__(self,blob,env):
        self.blob=blob
        self.id=sha(blob)
        self.prior,self.gs,self.head,self.b=read(blob)
        self.env=env
        self.gate=Gate(self.head)
        if not self.gs:return
        op,seg,k=env
        self.cell=Weights(self.b.lex,self.gs,op,seg,prior=self.prior)
        self.reader=Blind(self.b.lex,self.cell,k)
    def consult(self,text,guard=True):
        need(type(text)==str and len(text.encode('utf8'))<=1024)
        text=text.strip()
        clean(text,1024)
        if not self.gs:return None,'inactive',None
        try:
            text,signature,subject=question(text)
            limit(self.reader,text)
        except Stop:return None,'budget',None
        p,d=self.reader.respond(text)
        e=self.b.encode(text,p,d)
        win=d['winner']
        if not self.gate.sign(e):return None,'declined',None
        # Do not use a target as a discriminator. Require all worlds with the same typed
        # program on any recognised anchor to agree on its endpoint.
        if guard:
            rel=tuple(y for x,y,z in win)
            if signature is not None and (signature!=rel or self.b.lex.ids.get(key(subject))!=win[0][0]):
                return None,'signature',None
            targets={t[-1][2] for _,_,a in self.b.lex.locate(words(text))
                     for t in self.reader.lookup(a) if tuple(y for x,y,z in t)==rel}
            if targets!={win[-1][2]}:return None,'conflict',None
        return p['agree'],'hypothesis',win

class Cell:
    def __init__(self,image,lock=None):
        self.lock=lock or threading.RLock()
        self.image=image
        self.epoch=0
        self.history=[]
    def state(self):
        with self.lock:
            return dict(id=self.image.id,epoch=self.epoch)
    def daughter(self):
        with self.lock:return Cell(self.image,self.lock)
    def require(self,expected):
        need(type(expected)==dict and type(expected.get('epoch'))==int and self.state()==expected)
    def change(self,expected,*,append=None,drop=None,undo=False):
        with self.lock:
            self.require(expected)
            need(len(self.history)<32 or undo)
            need(sum([append is not None,drop is not None,bool(undo)])==1)
            current=self.image
            if undo:
                need(undo is True and self.history)
                fresh=self.history.pop()
            else:
                groups=list(current.gs)
                if append is not None:
                    need(type(append)==list and 0<len(append)<=4)
                    groups.append(append)
                else:
                    need(type(drop)==int and 0<=drop<len(groups))
                    groups.pop(drop)
                blob=seal(current.prior,groups,current.head)
                fresh=Image(blob,current.env)
                self.history.append(current)
            self.epoch+=1
            self.image=fresh
            return self.state()
    def answer(self,s,expected=None):
        with self.lock:
            if expected is not None:self.require(expected)
            label,why,t=self.image.consult(s)
            return dict(state=self.state(),answer=label,status=why,authority='DENY_ALL',
                        relations=[r for a,r,b in t] if t else [],external_actions=0)
@contextmanager
def open_image(deps,blob):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp)
        op=Native(deps,t)
        seg=Segment(deps,t)
        assert seg.identity==json.loads((D.parent/'fact_world'/'NATIVE.json').read_bytes())['identity']
        env=(op,seg,temporal())
        yield Cell(Image(blob,env))
