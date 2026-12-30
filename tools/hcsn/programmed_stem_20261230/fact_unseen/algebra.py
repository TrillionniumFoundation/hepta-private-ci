"""Manually assigned relation paths on a finite, typed test vocabulary."""
from pathlib import Path
from functools import lru_cache
import json,re,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from panels import need,sha,Reject
from program import feature

PEOPLE=('bill','fred','julie','mary','emily','gertrude','jessica','winona',
        'bernhard','brian','greg','julius','lily','antoine','jason','sumit','yann')
PLACES=('bathroom','bedroom','garden','hallway','kitchen','office','park','cinema','school')
KINDS=('cat','mouse','wolf','sheep','frog','lion','rhino','swan')
SHADES=('gray','white','green','yellow')
OBJECTS=('box','box of chocolates','container','chocolate','suitcase','chest',
         'pajamas','apple','milk','football')
MOODS=('bored','thirsty','tired','hungry')
WORDS=PEOPLE+PLACES+KINDS+SHADES+OBJECTS+MOODS
N=len(WORDS)
PLURAL={'cats':'cat','mice':'mouse','wolves':'wolf','sheep':'sheep'}
DIR=('north','south','east','west')
REL=DIR+('possible','kind','fears','color','greater','mood','seen','goal','stored')
# These two small tables are manually supplied prior associations, never derived
# from answer or support fields. They are only used by the full prior profile.
PRIOR=(('goal','thirsty','milk'),('goal','hungry','apple'),('goal','bored','football'),
       ('goal','tired','pajamas'),('stored','apple','kitchen'),('stored','milk','kitchen'),
       ('stored','football','garden'),('stored','pajamas','bedroom'))
ROUTES={
 'inherit':['kind','fears'],'analogy':['kind','~kind','color'],
 'observed':['mood','seen'],'prior':['mood','goal','stored']}
PROFILES=('literal','logic','context','full')


def author():
    clauses={k:[(-1 if r.startswith('~') else 1)*(REL.index(r.strip('~'))+1)
                for r in terms] for k,terms in ROUTES.items()}
    return dict(version=1,words=WORDS,keys=[feature(w).tolist() for w in WORDS],
          relations=REL,rules=clauses,prior=[(REL.index(r),WORDS.index(a),WORDS.index(b))
                        for r,a,b in PRIOR],inverse=[1,0,3,2])


class Lexicon:
    def __init__(self,root=HERE):
        spec=json.loads((root/'WEIGHTS.json').read_bytes())
        need(spec['words']==list(WORDS) and spec['relations']==list(REL)
             and len(set(WORDS))==N,'lexicon')
        self.keys=np.array(spec['keys'],dtype='i8')
        need(self.keys.shape==(N,48) and np.max(abs(self.keys))<=2**24,'feature keys')
        self.spec=spec

    @lru_cache(maxsize=256)
    def resolve(self,word,dictionary=False):
        if dictionary:
            if word not in WORDS:
                raise Reject('unknown')
            return WORDS.index(word)
        if not 1<=len(word.encode('utf8'))<=64:
            raise Reject('unknown')
        q=feature(word)
        score=(2*self.keys)@q-np.sum(self.keys*self.keys,axis=1)
        j=int(score.argmax())
        if (score==score[j]).sum()!=1 or word!=WORDS[j]:
            raise Reject('unknown')
        return j


def parse(text,lex,direct=False):
    """Compile a visible clause to typed operands, without task or answer metadata."""
    text=' '.join(text.lower().split())
    def read(s,kind):
        if s not in kind:
            raise Reject('unknown')
        return lex.resolve(s,direct)
    def actor(s): return read(s,PEOPLE)
    def place(s): return read(s,PLACES)
    def item(s): return read(s,OBJECTS)
    def kind(s): return read(PLURAL.get(s,s),KINDS)
    question=text.endswith('?')
    if not question and not text.endswith('.'):
        raise Reject('syntax')
    def m(regex): return re.fullmatch(regex,text[:-1])
    if question:
        if a:=m(r'what is (north|south|west|east) of the (.+)'):
            return 'direction',place(a[2]),DIR.index(a[1]),True
        if a:=m(r'what is the (.+) (north|south|west|east) of'):
            return 'direction',place(a[1]),DIR.index(a[2]),False
        if a:=m(r'is (.+) in the (.+)'):
            return 'possible',actor(a[1]),place(a[2])
        if a:=m(r'what is (.+) afraid of'):
            return 'fear',actor(a[1])
        if a:=m(r'what color is (.+)'):
            return 'shade',actor(a[1])
        if a:=m(r'is the (.+) bigger than the (.+)'):
            return 'size',item(a[1]),item(a[2])
        if a:=m(r'does the (.+) fit in the (.+)'):
            return 'size',item(a[2]),item(a[1])
        if a:=m(r'where will (.+) go'):
            return 'future',actor(a[1])
        if a:=m(r'why did (.+) go to the (.+)'):
            return 'why',actor(a[1]),place(a[2])
        if a:=m(r'why did (.+) get the (.+)'):
            return 'why',actor(a[1]),item(a[2])
    else:
        if a:=m(r'the (.+) is (north|south|west|east) of the (.+)'):
            return 'add',a[2],place(a[1]),place(a[3])
        if a:=m(r'(.+) is either in the (.+) or the (.+)'):
            return 'either',actor(a[1]),place(a[2]),place(a[3])
        if a:=m(r'(.+) (?:is in|went(?: back)? to|journeyed to|travelled to|moved to) the (.+)'):
            return 'move',actor(a[1]),place(a[2])
        if a:=m(r'(.+) are afraid of (.+)'):
            return 'add','fears',kind(a[1]),kind(a[2])
        if a:=m(r'(.+) is a (.+)'):
            return 'add','kind',actor(a[1]),kind(a[2])
        if a:=m(r'the (.+) is bigger than the (.+)'):
            return 'add','greater',item(a[1]),item(a[2])
        if a:=m(r'the (.+) fits inside the (.+)'):
            return 'add','greater',item(a[2]),item(a[1])
        if a:=m(r'(.+) (?:picked up|got|grabbed|took) the (.+?)(?: there)?'):
            return 'acquire',actor(a[1]),item(a[2])
        if a:=m(r'(.+) is (.+)'):
            if a[2] in MOODS:
                return 'mood',actor(a[1]),read(a[2],MOODS)
            return 'add','color',actor(a[1]),read(a[2],SHADES)
    raise Reject('syntax')


def choose(v):
    ii=np.flatnonzero(v)
    if len(ii)!=1:
        raise Reject('ambiguous' if len(ii) else 'missing')
    return WORDS[int(ii[0])]


class Relations:
    """Boolean matrix program. Positive chains limited by finite graph height."""
    def __init__(self,spec):
        self.spec=spec
        self.m=np.zeros((len(REL),N,N),'i8')
        self.unit=np.eye(N,dtype='i8')
        self.why={}
        for r,i,j in spec['prior']:
            self.m[r,i,j]=1

    def rel(self,r):
        return self.m[REL.index(r)]

    def update(self,rec):
        op=rec[0]
        if op=='add':
            _,r,i,j=rec
            self.rel(r)[i,j]=1
            return
        _,i,j,*rest=rec
        if op=='mood':
            self.rel('mood')[i]=self.unit[j]
            return
        if op in ('move','either'):
            self.rel('possible')[i]=self.unit[j]
            if rest:
                self.rel('possible')[i,rest[0]]=1
        if op in ('move','acquire'):
            mood=self.rel('mood')[i]
            self.why[i,j]=mood.copy()
            if op=='move':
                self.rel('seen')[:,j]|=mood

    def apply(self,i,path):
        z=self.unit[i]
        for num in self.spec['rules'][path]:
            layer=self.m[abs(num)-1]
            z=(z@(layer if num>0 else layer.T)>0).astype('i8')
        return z

    def reaches(self,i,j,literal):
        g=self.rel('greater')
        frontier=self.unit[i]
        visited=np.zeros(N,'i8')
        for _ in range(1 if literal else N):
            frontier=((frontier@g)>0).astype('i8') & (1-visited)
            if not frontier.any():
                break
            visited|=frontier
        return bool(visited[j])

    def query(self,req,profile):
        op,i,*rest=req
        literal=profile=='literal'
        induction=profile in ('context','full')
        if op=='possible':
            row=self.rel('possible')[i]
            if not row.any():raise Reject('missing')
            return 'no' if not row[rest[0]] else ('yes' if row.sum()==1 else 'maybe')
        if op=='direction':
            d,rev=rest
            m=self.m[d]
            w=m[:,i] if rev else m[i]
            if not literal:
                opp=self.m[self.spec['inverse'][d]]
                w=w|(opp[i] if rev else opp[:,i])
            return choose(w)
        if op=='size':
            j=rest[0]
            a,b=self.reaches(i,j,literal),self.reaches(j,i,literal)
            if a==b:raise Reject('ambiguous' if a else 'missing')
            return 'yes' if a else 'no'
        if op=='fear':
            if literal:raise Reject('missing')
            return choose(self.apply(i,'inherit'))
        if op=='shade':
            fixed=self.rel('color')[i]
            if fixed.any():return choose(fixed)
            if not induction:raise Reject('not_entailed')
            return choose(self.apply(i,'analogy'))
        if op=='why':
            if not induction:raise Reject('not_entailed')
            return choose(self.why.get((i,rest[0]),np.zeros(N)))
        if op=='future':
            if not induction:raise Reject('not_entailed')
            observed=self.apply(i,'observed')
            if observed.any() or profile!='full':return choose(observed)
            return choose(self.apply(i,'prior'))
        raise Reject('syntax')
