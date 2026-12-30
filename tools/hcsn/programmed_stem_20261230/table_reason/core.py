"""Explicit event bank and bounded relation operators. No label or dataset access."""
from pathlib import Path
from hashlib import sha256
from collections import Counter,defaultdict
from fractions import Fraction
from datetime import date
import json,re,sys,tempfile
import numpy as np

ROOT=Path(__file__).resolve().parent
LOCK=(ROOT/'FROZEN.json').read_bytes()
for filename,pin in json.loads(LOCK).items():
    if sha256((ROOT/filename).read_bytes()).hexdigest()!=pin:
        raise ValueError('unrecognized reasoning artifact')
sys.path.insert(0,str(ROOT.parent/'table_transfer'))
from infer import (need,Visible,Values,Joint,compute,infer_types,cast,Ineligible,
                   digest,exact_set,canon_set,loose,synthetic,selftest)
from table_cell.model import Table,lemma
from where import normalize,terms
tempfile.tempdir=str(ROOT)

WEIGHTS=(ROOT/'WEIGHTS.json').read_bytes()
W=json.loads(WEIGHTS)
CHANNELS=W['channels']
CAL=set(W['date_hint'].split())
ORDTIME=set(W['time_order'].split())
PERSON=set(W['ask_person'].split())
NAMES=set(W['names'].split())
NUMERIC=set(W['numeric'].split())
GEO=set(W['geo'].split())
TEXT=set(W['text'].split())
STOP=set(W['stop'].split())
RANK=W['rank']
SYN=defaultdict(set)
for line in W['synonyms']:
    values={lemma(t) for t in line.split()}
    for x in values:SYN[x]|=values
MONTHS='january february march april may june july august september october november december'.split()
MONTH={name:m for m,x in enumerate(MONTHS,1) for name in (x,x[:3])}
MONTH['sept']=9
HEADS=('parent','static_old','edit','clock','static','no_theta','direct','raw_filters',
       'no_filters','wrong_filters','inverted','rollback')


class Skip(Exception):
    pass


def check(ok,why):
    if not ok:raise Skip(why)


class Router:
    def __init__(self,config):
        self.cell=Table()
        self.w=config
        self.entries=[]
        for k,n,words in config['events']:
            self.entries.extend((CHANNELS.index(k),n,(t,)) for t in words.split())
        for k,n,s in config['phrases']:
            self.entries.append((CHANNELS.index(k),n,tuple(s.split())))
        self.identity=digest([config['baseline'],self.entries])

    def encode(self,q):
        a=np.zeros((len(q),len(CHANNELS)),dtype=int)
        a[0,0]=self.w['baseline']
        for k,n,p in self.entries:
            for i,t in enumerate(q):
                if t==p[0] and q[i:i+len(p)]==p:
                    end=i+len(p)-1
                    a[end,k]=max(a[end,k],n)
        return a

    def route(self,a,mode):
        if mode=='direct':
            i=next((CHANNELS.index(k) for k in W['direct_priority'] if np.any(a[:,CHANNELS.index(k)])),0)
            j=next(k for k,x in enumerate(a[:,i]) if x)
        else:
            i=self.cell.read(a,mode)
            j=int(np.argmax(a[:,i]))
        return CHANNELS[i],j


def routers():
    fresh=Router(json.loads(WEIGHTS))
    bad=json.loads(WEIGHTS)
    for row in bad['events']+bad['phrases']:
        row[0]={'max':'min','min':'max'}.get(row[0],row[0])
    inverted=Router(bad)
    recovered=Router(json.loads(WEIGHTS))
    need(fresh.identity!=inverted.identity and fresh.identity==recovered.identity)
    return fresh,inverted,recovered


def calendar_key(text):
    x=text.lower().replace(',',' ').replace('.',' ')
    parts=x.split()
    if re.fullmatch(r'\d{4}-\d{1,2}-\d{1,2}',text):
        y,m,d=map(int,text.split('-'))
        if not d:return None
    elif len(parts)==2 and parts[0] in MONTH and re.fullmatch(r'\d{4}',parts[1]):
        y,m,d=int(parts[1]),MONTH[parts[0]],0
    elif len(parts)==3 and re.fullmatch(r'\d{4}',parts[2]):
        y=int(parts[2])
        if parts[0] in MONTH and parts[1].isdecimal():m,d=MONTH[parts[0]],int(parts[1])
        elif parts[1] in MONTH and parts[0].isdecimal():m,d=MONTH[parts[1]],int(parts[0])
        else:return None
        if not d:return None
    else:return None
    try:
        date(y,m,d if d else 1)
        return ('date' if d else 'period',(y,m,d))
    except (ValueError,OverflowError):
        return None


def sortable(raw):
    s=normalize(raw).strip().replace('−','-')
    if not s or len(s)>100:return None
    stamp=calendar_key(s)
    if stamp:return stamp
    unit='number'
    if s.endswith('%'):
        unit='percent'
        s=s[:-1]
    if s[:1] in ('£','$','€'):
        unit=s[0]
        s=s[1:]
    try:return unit,cast(s,'real')
    except Ineligible:return None


class Grid:
    def __init__(self,h,rows):
        self.h=h
        self.rows=rows
        self.types=infer_types(rows)
        self.index=Visible(h,self.types,rows)
        self.values=Values(self.types,rows)
        self.words=[set(map(lemma,terms(x))) for x in h]
        self.keys={}
        self.locations=defaultdict(set)
        self.data=[]
        for j,col in enumerate(zip(*rows,strict=True)):
            entries=[sortable(x) for x in col]
            types=Counter(k[0] for k in entries if k)
            if len(types)==1:
                unit,count=types.most_common(1)[0]
                lo,hi=W['minimum_coverage']
                if hi*count>=lo*len(rows):
                    self.keys[j]=(unit,{i:x[1] for i,x in enumerate(entries) if x})
            self.data.append(tuple(cast(x,'text') for x in col))
            for i,x in enumerate(col):
                key=terms(x)
                if key:self.locations[key].add(i)

    def filter(self,conditions):
        chosen=set(range(len(self.rows)))
        for j,direction,x in conditions:
            if direction==0:
                target=cast(x,'text')
                kept={i for i,u in enumerate(self.data[j]) if u==target}
            else:
                target=sortable(x)
                check(target and j in self.keys and self.keys[j][0]==target[0],'untyped_filter')
                kept={i for i,u in self.keys[j][1].items()
                      if (direction==1 and u>target[1]) or (direction==2 and u<target[1])}
            chosen&=kept
        check(chosen,'empty_filter')
        return sorted(chosen)

    def anchors(self,q):
        candidates=[]
        for a,b,support in self.index.spans(q):
            key=q[a:b]
            if len(self.locations[key])!=1 or not any(t not in STOP for t in key):continue
            if any(set(map(lemma,key))==u for u in self.words):continue
            candidates.append((a-b,a,b,next(iter(self.locations[key]))))
        used=set()
        results=[]
        for _,a,b,r in sorted(candidates):
            slots=set(range(a,b))
            if slots&used:continue
            used|=slots
            results.append((a,r,q[a:b]))
        return sorted(results)


class Request:
    def __init__(self,q,grid,baseline):
        self.q=terms(q)
        self.stems=list(map(lemma,self.q))
        self.grid=grid
        self.op,self.col,self.conditions=baseline
        self.hits=[]
        self.related=[]
        self.anchors=grid.anchors(self.q)
        for words in grid.words:
            self.hits.append([i for i,v in enumerate(self.stems) if v in words and v not in ('a','of','the','in','for')])
            self.related.append([i for i,v in enumerate(self.stems) if SYN.get(v,set())&words])
        self.who=bool(set(self.q[:3])&PERSON)
        self.when='when' in self.q[:3] or any(x in self.q[:3] for x in ('year','date','month','day'))
        self.where='where' in self.q[:3]
        self.noun=next((i for i,u in enumerate(self.q[:5]) if u in ('which','what','whose','name')),None)

    def projection(self,role,at,direct):
        g=self.grid
        if direct:
            literal=[(x,j) for j,t in enumerate(self.hits) for x in t if x<at]
            if literal:return min(literal)[1]
            if self.who or self.where:
                return next((j for j,w in enumerate(g.words) if w&(NAMES if self.who else GEO)),0)
            return self.col if self.col>=0 else 0
        w=W['projection']
        scores=[]
        for j,words in enumerate(g.words):
            pos=self.hits[j]
            text=j not in g.keys
            early=bool(pos and pos[0]<at)
            score=w['base']*(self.col==j)+w['first_text']*(text and j==0)
            score+=w['name']*bool(words&NAMES)+w['earlier']*early
            if self.who:score+=w['person']*(text+bool(words&{'name','player','person','athlete','driver','rider'}))
            if self.where:score+=w['geo']*bool(words&GEO)
            if self.when:score+=w['time']*bool(words&CAL)
            score+=w['heading']*bool(pos)+w['related']*bool(self.related[j] and not pos)
            if self.noun is not None and any(self.noun<x<=self.noun+3 for x in pos):
                score+=w['front']
            if role in ('max','min') and j in g.keys and not early and (self.who or self.where or self.when or self.noun is not None):
                score-=w['ordered_penalty']
            if self.who and j in g.keys:score-=w['ordered_penalty']
            scores.append(score)
        return max(range(len(scores)),key=lambda j:scores[j])

    def sortkey(self,role,at,projection,direct):
        g=self.grid
        check(g.keys,'no_key')
        if direct:
            return min(g.keys,key=lambda j:(not bool(self.hits[j]),min((abs(x-at) for x in self.hits[j]),default=1000),j))
        w=W['sorting']
        calendar=bool(set(self.q)&ORDTIME or (role=='difference' and set(self.stems)&{'year','day','month'}))
        scores={}
        for j,(kind,data) in g.keys.items():
            words=g.words[j]
            score=w['density']*len(data)/len(g.rows)+w['prior']*(self.col==j)
            score+=w['heading']*bool(self.hits[j])+w['related']*bool(self.related[j] and not self.hits[j])
            if self.hits[j]:
                score+=w['near']/(1+min(abs(x-at) for x in self.hits[j]))
            temporal=bool(words&CAL) or kind in ('date','period')
            if calendar:score+=w['calendar']*temporal
            elif temporal and len(g.keys)>1:score-=w['record']
            score+=w['numeric']*bool(words&NUMERIC)
            if j==projection and role!='difference' and len(g.keys)>1:score-=w['key_penalty']
            scores[j]=score
        return max(scores,key=scores.get)

    def filter_terms(self,role,mode):
        if mode=='no_filters':return ()
        if mode=='raw_filters':return self.conditions
        anchor={s for _,r,s in self.anchors} if role in ('next','previous','difference') else set()
        result=[]
        for j,c,x in self.conditions:
            key=terms(x)
            if key in anchor or (len(key)==1 and key[0] in RANK):continue
            if mode=='wrong_filters':
                j=(j+1)%len(self.grid.h)
            result.append((j,c,x))
        return tuple(result)

    def render(self,j,indices):
        check(indices,'no_row')
        replies=[]
        for i in indices:
            cell=self.grid.rows[i][j]
            check(cell.strip(),'blank_cell')
            t=sortable(cell)
            if t and t[0] in ('date','period'):
                y,m,d=t[1]
                if 'year' in self.stems[:4]:cell=Fraction(y)
                elif 'month' in self.stems[:4]:cell=MONTHS[m-1]
                elif 'day' in self.stems[:4] and d:cell=Fraction(d)
            replies.append(cell)
        return replies

    def difference(self,key,rows):
        kind,data=self.grid.keys[key]
        anchors=list(dict.fromkeys(r for a,r,term in self.anchors if r in rows))
        if len(anchors)==2:
            check(all(i in data for i in anchors),'missing_endpoint')
            a,b=[data[i] for i in anchors]
        else:
            check(not anchors and set(self.q)&{'highest','lowest','largest','smallest','range','spread','maximum','minimum'},'ambiguous_endpoint')
            vals=[data[i] for i in rows if i in data]
            check(len(vals)>=2,'missing_endpoint')
            a,b=min(vals),max(vals)
        if kind in ('date','period'):
            if 'year' in self.stems:return [Fraction(abs(a[0]-b[0]))]
            if 'month' in self.stems:return [Fraction(abs(12*(a[0]-b[0])+a[1]-b[1]))]
            check(kind=='date' and 'day' in self.stems,'date_unit')
            return [Fraction(abs((date(*a)-date(*b)).days))]
        return [abs(a-b)]

    def resolve(self,signal,mode):
        role,at=signal
        q=self.q
        check(role!='keep','no_trigger')
        check(not (q[:2] in (('how','many'),('how','much')) and role!='difference'),'count_question')
        direct=mode=='direct'
        j=self.projection(role,at,direct)
        rows=self.grid.filter(self.filter_terms(role,mode))
        rank=next((RANK[t] for t in q if t in RANK),1)
        check(1<=rank<=W['maximum_rank'],'rank')
        if role in ('first','last'):
            check(len(rows)>=rank,'rank')
            return self.render(j,[rows[rank-1] if role=='first' else rows[-rank]])
        if role in ('next','previous'):
            check(len(self.anchors)==1,'ambiguous_anchor')
            start,r,key=self.anchors[0]
            check(r in rows,'missing_anchor')
            if q[at] in ('after','before'):
                check(start>at and (not any(t.isdigit() for t in key) or bool(set(q)&{'right','immediately','directly','just'})),'temporal_filter')
            k=rows.index(r)+(1 if role=='next' else -1)
            check(0<=k<len(rows),'edge')
            return self.render(j,[rows[k]])
        key=self.sortkey(role,at,j,direct)
        if role=='difference':return self.difference(key,rows)
        check(key!=j or rank>1 or self.when,'scalar_extreme')
        entries=self.grid.keys[key][1]
        present=[i for i in rows if i in entries]
        check(len(present)==len(rows),'missing_key')
        ranks=sorted({entries[i] for i in present},reverse=role=='max')
        check(len(ranks)>=rank,'rank')
        return self.render(j,[i for i in present if entries[i]==ranks[rank-1]])


def fallback(grid,z):
    if z[0]<0 or z[1]<0:return None
    v,err=grid.values.attempt(z)
    if err:return None
    out=[v[1]] if v[0]=='scalar' else list(v[2])
    return out if out and all(x!='' for x in out) else None


class Engine:
    def __init__(self):
        self.joint=Joint()
        self.router,self.bad,self.restored=routers()

    def predict(self,q,g):
        old,_,_=compute(self.joint,q,g.h,g.types,g.index)
        decisions={k:fallback(g,old['static' if k=='static_old' else k])
                   for k in HEADS[:3]}
        task=Request(q,g,old['edit'])
        need(1<=len(task.q)<=120)
        raw=self.router.encode(task.q)
        inverted=self.bad.encode(task.q)
        copied=self.restored.encode(task.q)
        need(np.array_equal(raw,copied))
        signs=dict(clock=self.router.route(raw,'hia48'),static=self.router.route(raw,'static'),
                   no_theta=self.router.route(raw,'no_theta'),direct=self.router.route(raw,'direct'),
                   inverted=self.bad.route(inverted,'hia48'),rollback=self.restored.route(copied,'hia48'))
        need(signs['rollback']==signs['clock'])
        records={}
        for k in HEADS[3:]:
            signal=signs.get(k,signs['clock'])
            n=len(task.filter_terms(signal[0],k))
            try:
                decisions[k]=task.resolve(signal,k)
                reason=None
            except Skip as skip:
                reason=skip.args[0]
                decisions[k]=decisions['edit']
            records[k]=(signal,n,reason)
        need(decisions['clock']==decisions['rollback'] and records['clock']==records['rollback'])
        return decisions,records

    def identity(self):
        branches=(self.router,self.bad,self.restored)
        return dict(events=[r.identity for r in branches],calls=[r.cell.calls for r in branches],
                    base_calls=self.joint.reader.base.calls,alignment_calls=self.joint.reader.calls)


def synthetic_reason():
    m=Engine()
    h=['Name','Team','Score','Date']
    rows=[['Ana','Red','43','2011-03-01'],['Bea','Blue','61','2010-02-28'],
          ['Cam','Red','61','2012-01-11'],['Dan','Blue','38','2009-12-10']]
    g=Grid(h,rows)
    trials=[
        ('Who had the highest score?',['Bea','Cam']),
        ('Who had the lowest score?',['Dan']),
        ('Who had the second highest score?',['Ana']),
        ('Who came immediately after Bea?',['Cam']),
        ('Who came before Dan?',['Cam']),
        ('Who had the earliest date?',['Dan']),
        ('What is the difference in score between Ana and Bea?',[Fraction(18)]),
        ('How many years between Ana and Cam?',[Fraction(1)]),
        ('Who was last?',['Dan']),
        ('Who had the highest score in team Red?',['Cam']),
        ('What year was the earliest date?',[Fraction(2009)]),
        ('Who had the latest date?',['Cam']),
        ('How many days between Bea and Ana?',[Fraction(366)])
    ]
    for q,expected in trials:
        outputs,records=m.predict(q,g)
        need(records['clock'][-1] is None and outputs['clock']==expected)
    high=trials[0][0]
    need(m.predict(high,g)[0]['inverted']==['Dan'])
    limited=Request('Who had the highest score in team Red?',g,(0,0,[(1,0,'Red')]))
    s=m.router.route(m.router.encode(limited.q),'hia48')
    need(limited.resolve(s,'clock')==['Cam'] and limited.resolve(s,'no_filters')==['Bea','Cam'])
    for q,expected in [('Who came before Ana?','edge'),('Who was fifth?','rank')]:
        out,rec=m.predict(q,g)
        need(rec['clock'][-1]==expected and out['clock']==out['edit'])
    need(calendar_key('2012-02-29')==calendar_key('29 February 2012') and calendar_key('2011-02-29') is None)
    need(calendar_key('2012-02-00') is None and sortable('£2,750.50')==('£',Fraction(5501,2)))
    return len(trials)+6
