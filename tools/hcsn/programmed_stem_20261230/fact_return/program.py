"""A small, manually written event vocabulary. No training labels or task IDs."""
import json,re,sys
from pathlib import Path
from functools import lru_cache
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from source import need,sha

CELL='662c9469dc0c2cb4165b320b0e208d58f183ce824e3ddf516814ee9be8940c8b'
need(sha((HERE.parent/'fact_cell/cell.py').read_bytes())==CELL,'alias operator')
from fact_cell.cell import feature

WORDS=(
 ('daniel','mary','john','sandra','bill','fred','jeff','julie'),
 ('apple','football','milk'),
 ('bathroom','bedroom','hallway','garden','office','kitchen','cinema','park','school'))
P,O,L=map(len,WORDS)
TIMES=('yesterday','this morning','this afternoon','this evening')
ACTIONS=('move','take','drop','give','deny','dated')
# Positive location, carry effect, subject ownership, release,
# destination ownership, transfer log, negative row, dated row.
CONTROL=[[1,1,0,0,0,0,0,0],[0,0,1,0,0,0,0,0],[0,0,0,1,0,0,0,0],
         [0,0,0,0,1,1,0,0],[0,0,0,0,0,0,1,0],[0,0,0,0,0,0,0,1]]
# Grammar is intentionally separate from the numerical address and state.
MOTION=r'(.+?) (?:went(?: back)? to|journeyed to|moved to|travelled to|is in) the ([a-z]+)'
ACT=(
 ('deny',r'([a-z]+) is (?:not|no longer) in the ([a-z]+)','pl'),
 ('take',r'([a-z]+) (?:grabbed|got|picked up|took) the ([a-z]+)(?: there)?','po'),
 ('drop',r'([a-z]+) (?:put down|left|discarded|dropped) the ([a-z]+)(?: there)?','po'),
 ('give',r'([a-z]+) (?:gave|handed|passed) the ([a-z]+) to ([a-z]+)','pop'))
QUERY=(
 ('locp',r'where is ([a-z]+)','p'),
 ('loco',r'where is the ([a-z]+)','o'),
 ('beforeo',r'where was the ([a-z]+) before the ([a-z]+)','ol'),
 ('beforep',r'where was ([a-z]+) before the ([a-z]+)','pl'),
 ('yes',r'is ([a-z]+) in the ([a-z]+)','pl'),
 ('count',r'how many objects is ([a-z]+) carrying','p'),
 ('list',r'what is ([a-z]+) carrying','p'),
 ('giver',r'who gave the ([a-z]+)','o'),
 ('receiver',r'who received the ([a-z]+)','o'),
 ('to',r'who did ([a-z]+) give the ([a-z]+) to','po'),
 ('from',r'who gave the ([a-z]+) to ([a-z]+)','op'),
 ('gift',r'what did ([a-z]+) give to ([a-z]+)','pp'))


def author():
    words=sum(WORDS,())
    return dict(version='workshop.return.v1',terms=words,keys=[feature(w).tolist() for w in words],
                codes=ACTIONS,control=CONTROL,times=TIMES,cell=CELL)


class Reject(Exception):
    pass


class Resolver:
    def __init__(self,path,table=False):
        doc=json.loads(Path(path).read_bytes())
        self.keys=np.array(doc['keys'],dtype='i8')
        self.words=doc['terms']
        self.control=np.array(doc['control'],dtype='i8')
        need(self.words==list(sum(WORDS,())) and self.control.tolist()==CONTROL
             and self.keys.shape==(P+O+L,48),'fixed schema')
        self.table=table

    @lru_cache(maxsize=128)
    def word(self,kind,w):
        i='pol'.index(kind)
        if self.table:
            if w not in WORDS[i]:
                raise Reject('unknown_token')
            return WORDS[i].index(w)
        q=feature(w)
        scores=(2*self.keys)@q-np.sum(self.keys*self.keys,axis=1)
        j=int(scores.argmax())
        if (scores==scores[j]).sum()!=1 or self.words[j]!=w or w not in WORDS[i]:
            raise Reject('unknown_token')
        return j-(0,P,P+O)[i]

    def statement(self,line,last):
        s=line.lower().strip()
        if not s.endswith('.'):
            raise Reject('syntax')
        s=s[:-1]
        when=None
        for j,time in enumerate(TIMES):
            if s.startswith(time+' '):
                s=s[len(time)+1:]
                when=j
                break
            if s.endswith(' '+time):
                s=s[:-len(time)-1]
                when=j
                break
        s=re.sub(r'^(?:afterwards|after that|following that|then) ','',s)
        mt=re.fullmatch(MOTION,s)
        if mt:
            actors,room=mt.groups()
            if actors in ('he','she','they'):
                if not last or (actors=='they')!=(len(last)>1):
                    raise Reject('reference')
                persons=last
            else:
                persons=tuple(self.word('p',w) for w in actors.split(' and '))
            if len(persons)>2 or len(set(persons))!=len(persons):
                raise Reject('reference')
            return ('move' if when is None else 'dated',persons,self.word('l',room),when)
        for op,form,kinds in ACT:
            m=re.fullmatch(form,s)
            if m:
                values=[self.word(k,v) for k,v in zip(kinds,m.groups(),strict=True)]
                return op,(values[0],),values[1],values[2] if len(values)==3 else None
        raise Reject('syntax')

    def query(self,line):
        t=line.lower().strip()
        if not t.endswith('?'):
            raise Reject('syntax')
        for op,form,kinds in QUERY:
            m=re.fullmatch(form,t[:-1])
            if m:
                return op,tuple(self.word(k,v) for k,v in zip(kinds,m.groups(),strict=True))
        raise Reject('syntax')


def answer(kind,i):
    if i is None:
        raise Reject('missing')
    v=WORDS['pol'.index(kind)][int(i)]
    return v.capitalize() if kind=='p' else v


def inventory(op,objects):
    if op=='count':
        return ('none','one','two','three')[len(objects)]
    return ','.join(sorted(WORDS[1][int(i)] for i in objects)) or 'nothing'


def single(z):
    indices=np.flatnonzero(z)
    if len(indices)!=1:
        raise Reject('missing' if not len(indices) else 'ambiguous')
    return int(indices[0])


class Memory:
    """Single-story working relations are integer weights cleared on reset."""
    def __init__(self,control,ablate=''):
        self.control=control
        self.ablate=ablate
        self.loc=np.zeros((P+O,L),dtype='i8')
        self.before=np.zeros((P+O,L,L),dtype='i8')
        self.carry=np.zeros((O,P),dtype='i8')
        self.negative=np.zeros((P,L),dtype='i8')
        self.gift=np.zeros((P,O,P),dtype='i8')
        self.dated=np.zeros((P,len(TIMES),L),dtype='i8')
        self.t=0

    def relocate(self,mask,dest):
        if not np.any(dest):
            return
        new=mask[:,None]*dest[None,:]
        moved=(mask==1)&(np.sum(self.loc*new,1)==0)
        eligible=moved & (self.loc.sum(1)>0)
        if self.ablate!='history':
            e=single(dest)
            self.before[eligible,e,:]=self.loc[eligible]
        self.loc[mask>0]=new[mask>0]

    def update(self,event):
        op,people,k,other=event
        self.t+=1
        if self.ablate=='no_writes':
            return
        # One-hot event code multiplies a fixed local control matrix.
        gate=np.eye(len(ACTIONS),dtype='i8')[ACTIONS.index(op)]@self.control
        if self.ablate=='time' and op=='dated':
            gate=self.control[0]
        move,carry,take,drop,give,log,deny,dated=gate
        actors=np.zeros(P,dtype='i8')
        actors[list(people)]=1
        p=people[0]
        if dated:
            self.dated[p,other].fill(0)
            self.dated[p,other,k]=1
        if move:
            affected=self.carry@actors if carry and self.ablate!='carry' else np.zeros(O,dtype='i8')
            self.relocate(np.r_[actors,affected],np.eye(L,dtype='i8')[k])
            self.negative[actors>0]=0
        if deny:
            self.negative[p,k]=1
            self.loc[p,k]=0
        if take or give or drop:
            self.carry[k].fill(0)
            if not drop:
                self.carry[k,other if give else p]=1
            index=np.zeros(P+O,dtype='i8')
            index[P+k]=1
            self.relocate(index,self.loc[other if give else p])
        if log:
            self.gift[p,k,other]=self.t

    def query(self,item):
        op,args=item
        i=args[0]
        j=args[-1]
        if op in ('locp','loco'):
            return answer('l',single(self.loc[i+(P if op=='loco' else 0)]))
        if op=='beforeo' or (op=='beforep' and self.ablate=='time'):
            return answer('l',single(self.before[i+(P if op=='beforeo' else 0),j]))
        if op=='beforep':
            x=self.dated[i]
            visits=np.flatnonzero(x[:,j])
            if not len(visits):
                raise Reject('missing')
            prior=x[:visits[-1]]
            rows=np.flatnonzero(prior.sum(1))
            if not len(rows):
                raise Reject('missing')
            return answer('l',single(prior[rows[-1]]))
        if op=='yes':
            if self.negative[i,j]:
                return 'no'
            return 'yes' if single(self.loc[i])==j else 'no'
        if op in ('count','list'):
            return inventory(op,np.flatnonzero(self.carry[:,i]))
        v=self.gift
        if op=='giver':
            r=v[:,i,:].max(1)
        elif op=='receiver':
            r=v[:,i,:].max(0)
        elif op=='to':
            r=v[i,j,:]
        elif op=='from':
            r=v[:,i,j]
        elif op=='gift':
            r=v[i,:,j]
        else:
            raise Reject('syntax')
        if r.max()==0:
            raise Reject('missing')
        return answer('o' if op=='gift' else 'p',single(r==r.max()))
