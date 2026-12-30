"""Observation writer and fixed retrieval head. No supervision or generated summaries."""
from pathlib import Path
from collections import defaultdict,Counter
import re,math,sys,json
from acquire import check,digest
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'long_read'))
from field import TOK,lemma,words,STOP,ALIAS,PULSE,CALLS
P=json.loads((D/'WEIGHTS.json').read_bytes())
ARMS=P['w']
def encode(x):
    return json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def visible(c):
    # Numeric order, but no calendar stamps, names of files or image annotations.
    ids=sorted(int(k.split('_')[1]) for k in c if re.fullmatch(r'session_[0-9]+',k))
    names=[c['speaker_a'],c['speaker_b']]
    return names,[(i,m['speaker'],m['text']) for i in ids for m in c['session_'+str(i)]]
SURFACE=re.compile(TOK.pattern,re.ASCII|re.IGNORECASE)
def tokens(s):return SURFACE.findall(s.replace('’',"'"))
def legal(x):return len(x)>1 and x not in STOP
def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))

class Matrix:
    def __init__(self,names,rows):
        self.rows=rows
        self.n=len(rows)
        check(self.n>0)
        self.names={name.lower():set(map(lemma,words(name))) for name in names}
        self.tokens=[]
        self.addr=defaultdict(list)
        self.actor=[]
        self.session=[]
        self.ask=[]
        self.sizes=[]
        self.df=Counter()
        for i,(ses,person,text) in enumerate(rows):
            w=tokens(text)
            terms=[lemma(t.lower()) for t in w]
            self.tokens.append(w)
            self.sizes.append(len(w))
            self.session.append(ses)
            self.actor.append(person.lower())
            self.ask.append(int('?' in text and len(text.split('?')[0])>.4*len(text)))
            self.df.update(set(terms))
            for j,t in enumerate(terms):self.addr[t].append((i,j))
        self.avg=max(1.,sum(self.sizes)/self.n)
        self.slots=sum(self.sizes)
        self.signature=digest(encode([self.actor,self.session,self.tokens,dict(self.addr),self.ask]))
    def query(self,q):
        qw=words(q)
        qkeys=set(map(lemma,qw))
        people={p for p,alias in self.names.items() if alias&qkeys}
        subjects=set().union(*self.names.values())
        names=tuple(dict.fromkeys(lemma(t) for t in qw if legal(t) and lemma(t) not in subjects))
        if not names:names=tuple(dict.fromkeys(lemma(t) for t in qw if len(t)>1))
        lex={t:(j,1.) for j,t in enumerate(names)}
        # Freeze tie handling independent of hash randomization.
        for j,t in enumerate(names):
            for alt in sorted(ALIAS[t]) if t in ALIAS else ():lex.setdefault(alt,(j,.38))
        w=[max(.25,math.log((self.n+1)/(self.df[t]+.5))) for t in names]
        total=max(1e-9,sum(w))
        ev=defaultdict(list)
        for t,(j,f) in lex.items():
            for i,pos in self.addr.get(t,()):ev[i].append((pos,j,f))
        prefs=[1. if len(people)==1 and t in people else 0. for t in self.actor]
        heads={k:[0.]*self.n for k in ARMS}
        cover=[0.]*self.n
        peaks=[0.]*self.n
        for i,events in ev.items():
            events.sort()
            peaks[i]=sum(max(z for _,a,z in events if a==j)*w[j] for j in sorted({a for _,a,_ in events}))
        for i in range(self.n):
            bonus={'flow':{},'unit':{},'exp':{},'wide':{}}
            count=Counter()
            prev=None
            for pos,j,z in ev.get(i,()):
                if z==1.:count[j]+=1
                if prev is not None:
                    start,k,h=prev
                    gap=pos-start-1
                    if k!=j:
                        for key,deltas in bonus.items():
                            coeff=1. if key=='wide' else PULSE[key][gap] if gap<=24 else 0.
                            deltas[j]=max(deltas.get(j,0.),min(w[j]*z,w[k]*h)*coeff)
                prev=(pos,j,z)
            cover[i]=sum(w[j] for j in count)/total
            bm=sum(w[j]*2.2*c/(c+1.2*(.25+.75*self.sizes[i]/self.avg)) for j,c in count.items())
            exact=cover[i]*total
            if not peaks[i]:continue
            near=[j for j in range(max(0,i-P['near_turn']),min(self.n,i+P['near_turn']+1)) if j!=i and self.session[j]==self.session[i] and peaks[j]>0]
            def context(mode):
                return max((peaks[j]*PULSE[mode][abs(j-i)-1] for j in near),default=0.)
            actor=prefs[i]*peaks[i]
            ask=self.ask[i]*peaks[i]
            heads['bm25'][i]=bm
            heads['author'][i]=bm*(1.+.45*prefs[i]-.35*self.ask[i])
            heads['literal'][i]=exact
            for arm,mode in (('field','flow'),('static','flow'),('no_actor','flow'),('unit','unit'),('exp','exp'),('wide','wide')):
                around=0. if arm=='static' else context('flow' if mode=='wide' else mode)
                row=(bm,peaks[i],sum(bonus[mode].values()),0. if arm=='no_actor' else actor,around,ask,exact)
                heads[arm][i]=dot(P['W'],row)
        result={}
        for arm,v in heads.items():
            order=sorted(range(self.n),key=lambda i:(-v[i],i))[:5]
            result[arm]=order
        return result,cover,lex
