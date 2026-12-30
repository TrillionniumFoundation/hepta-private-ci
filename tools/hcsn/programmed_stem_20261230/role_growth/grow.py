"""Deterministic field construction from visible, unlabelled prose only."""
from pathlib import Path
import sys,math,json,re
from collections import Counter,defaultdict
from threading import RLock
from types import MappingProxyType
from dataclasses import dataclass
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.path.insert(0,str(HERE.parent/'span_relation'))
import roles as r
from run import pack,sha,require
from hia_theta import ThetaMemory
from roles import FIELD,Relation,TOK,old,PARENT,np
KNOWN=MappingProxyType(FIELD['entries'].copy())
ARMS=('bare','old','gen1','gen2','gen3','flat','direct','reverse','unscreened','reverted')
PRIMARY='gen3'
def fold(z):return ' '.join(z.casefold().split())

def family(p):
    if not re.fullmatch('[a-z]{3,20}ed',p):return ()
    if p.endswith('ied'):base=p[:-3]+'y'
    elif p.endswith(('ated','ized','ised','ved','ced','ged','sed','uted','ided','osed','ired','oved','ured','osed','amed','nced','aded','uded','ined','ared','eved','eled')):base=p[:-1]
    elif p[-3]==p[-4] and p[-3] in 'bdfgmnprt':base=p[:-3]
    else:base=p[:-2]
    if len(base)<3:return ()
    third=base[:-1]+'ies' if p.endswith('ied') else base+('es' if base.endswith(('z','s','x','sh','ch')) else 's')
    prog=(base[:-1] if base.endswith('e') else p[:-2] if not p.endswith('ied') else base)+'ing'
    row=(p,base,third,prog)
    if any(t in KNOWN or t in old.STOP or t in r.BE or t in r.DO for t in row):return ()
    return tuple(dict.fromkeys(row))

def evidence(paragraphs):
    # Count a candidate once per distinct paragraph. Never inspect title, question or labels.
    counts=Counter()
    for doc in paragraphs:
        vocab=set()
        words=[m.group().lower() for m in TOK.finditer(doc)]
        for i,x in enumerate(words):
            if not i or not x.endswith('ed'):continue
            prev=i-1
            if words[prev].endswith('ly') and prev:prev-=1
            if words[prev] in r.BE and family(x):vocab.add(x)
        counts.update(vocab)
    return counts

@dataclass(frozen=True)
class Field:
    # Each tuple is (past form, assigned address, Q16 gain).
    rows:tuple
    disabled:frozenset=frozenset()
    def __post_init__(self):
        weight={}
        address={}
        for key,index,gain in self.rows:
            require(index==len(KNOWN)+len(weight) and 0<=gain<=65536)
            require(family(key) and not set(family(key))&address.keys())
            weight[index]=gain
            for t in family(key):address[t]=index
        object.__setattr__(self,'address',MappingProxyType(address))
        object.__setattr__(self,'weights',MappingProxyType(weight))
        object.__setattr__(self,'version',sha(pack([self.rows,sorted(self.disabled)])))
    def active(self,w):
        k=KNOWN.get(w,self.address.get(w,-1))
        return -1 if k in self.disabled else k
    def minus(self,i):
        require(i in self.weights or 0<=i<len(FIELD['names']))
        return Field(self.rows,self.disabled|{i})

EMPTY=Field(())
def parse(q,view):
    tokens=[m.group().lower() for m in TOK.finditer(q)]
    # Old event routing, including ambiguities and rejections, is frozen before extension.
    if any(t in KNOWN for t in tokens):return r.parse(q,view)
    hits=[(i,t) for i,t in enumerate(tokens) if t in view.address]
    if not hits:return
    # Earlier assignments keep priority on overlap. Multiple tokens of one event are ambiguous.
    index=min(view.address[t] for _,t in hits)
    viable=[(i,t) for i,t in hits if view.address[t]==index]
    if len(viable)!=1 or index in view.disabled:return
    i,word=viable[0]
    # Reuse exactly the same WH/auxiliary state machine as the 109-column parent.
    tokens[i]='defeated'
    pattern=r.parse(' '.join(tokens),EMPTY)
    if pattern is None:return
    return word,index,pattern[2],pattern[3]

def read(obj,q,view,mode='theta',shared=None):
    kind,scores=obj.scores(q) if shared is None else shared
    if scores is None:return (-1,-1),-1,False
    base=scores[PARENT]
    pick=lambda a:obj.span[int(np.argmax(a))]
    query=parse(q,view)
    if query is None:return pick(base),-1,False
    delta,count=obj.add(query,view)
    k=query[1]
    if k not in view.weights:return pick(base+delta[4]),k,bool(count)
    pos={'theta':4,'flat':4,'direct':3,'reverse':1}[mode]
    gain=1. if mode=='flat' else view.weights[k]/65536.
    return pick(base+gain*delta[pos]),k,bool(count)

def probe(key):
    row=family(key)
    field=Field(((key,len(KNOWN),65536),))
    trials=[(f'Who {key} Miro?','Alba'),(f'Who did Miro {row[1]}?','Dara'),
            (f'Who was Miro {key} by?','Alba'),(f'Who was {key} by Miro?','Dara')]
    score=0
    for doc in (f'Alba {key} Miro. Miro {key} Dara.',f'Miro was {key} by Alba. Dara was {key} by Miro.'):
        obj=Relation(doc)
        for q,target in trials:
            (a,b),_,seen=read(obj,q,field)
            score+=int(seen and doc[a:b]==target)
    return score

class Family:
    def __init__(self):
        self.pending={}
        self.lock=RLock()
        self.events=[]
        self.views=[EMPTY]
        self.epoch=0
    def bind(self):
        with self.lock:return self.epoch,self.views[-1].version
    def draft(self,version):
        with self.lock:
            token=object()
            self.pending[token]=(self.bind(),version)
            return token
    def cancel(self,token):
        with self.lock:return self.pending.pop(token,None) is not None
    def accept(self,token):
        with self.lock:
            require(token in self.pending)
            self._commit(*self.pending.pop(token))
            self.pending.clear()
    def _commit(self,expected,version):
        require(expected==self.bind() and version.disabled==frozenset())
        prev=self.views[-1]
        require(tuple((p,k) for p,k,_ in version.rows[:len(prev.rows)])==tuple((p,k) for p,k,_ in prev.rows))
        self.epoch+=1
        self.views.append(version)
        self.events.append(self.bind())
    def undo(self,expected):
        with self.lock:self._undo(expected)
    def _undo(self,expected):
        require(expected==self.bind() and len(self.views)>1)
        self.pending.clear()
        self.views.pop()
        self.epoch+=1
        self.events.append(self.bind())
    def split(self):
        child=Family()
        with self.lock:child.views=[self.views[-1]]
        return child

def grow(blocks,backend='hia'):
    require(len(blocks)==3)
    home=Family()
    seen=set()
    counts=[]
    report=[]
    status={}
    raw=[]
    assigned=set()
    keys=[]
    snapshots=[]
    for docs in blocks:
        fresh={}
        for d in docs:
            if fold(d) not in seen:fresh.setdefault(fold(d),d)
        seen.update(fresh)
        counts.append(evidence(fresh.values()))
        added=Counter()
        for key in sorted(counts[-1]):
            if key in status:continue
            if assigned.intersection(family(key)):
                status[key]='collision';added['collision']+=1;continue
            raw.append((key,len(KNOWN)+len(raw),65536))
            assigned.update(family(key))
            status[key]=probe(key)
            if status[key]==8:
                keys.append(key);added['passed']+=1
            else:added['failed']+=1
        theta=ThetaMemory(backend=backend)
        levels=[]
        for c in counts if keys else []:
            # One tick per distinct source panel, counts clipped at two paragraphs.
            signal=np.array([min(c[k],2)*.5 for k in keys])
            intensity=theta.step(signal,dt=.27)
            levels=np.rint(np.minimum(1.,intensity*2.)*65536).astype('i8').tolist()
        f=Field(tuple((k,len(KNOWN)+i,s) for i,(k,s) in enumerate(zip(keys,levels,strict=True))))
        before=home.bind()
        hold=home.split()
        x=home.draft(f)
        require(home.cancel(x) and not home.cancel(x))
        try:home.accept(x)
        except ValueError:pass
        else:raise AssertionError('cancelled')
        ticket=home.draft(f)
        try:hold.accept(ticket)
        except ValueError:pass
        else:raise AssertionError('cross-family request')
        home.accept(ticket)
        try:home.accept(ticket)
        except ValueError:pass
        else:raise AssertionError('replay')
        require(hold.views[-1].version==before[1])
        try:home._commit(before,f)
        except ValueError:pass
        else:raise AssertionError('accepted stale proposal')
        snapshots.append(f)
        report.append(dict(fresh=len(fresh),observed=len(counts[-1]),new=dict(added),
            q16_min=min(levels,default=None),q16_max=max(levels,default=None),total=len(keys),rows=len(f.address),
            native_calls=theta.native_calls,version=f.version,epoch=home.epoch,
            support=sha(pack(sorted(counts[-1].items())))))
    for expect in (snapshots[1],snapshots[0],EMPTY):
        home.undo(home.bind())
        require(home.views[-1]==expect)
    require(home.epoch==6)
    return snapshots,Field(tuple(raw)),dict(stages=report,
         withdrawn=home.bind(),status=sha(pack(status)),tests=len(raw)*8)
