"""Question-conditioned addresses into the passage. No target or article ID is accepted."""
import re,json,math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parent
B=json.loads((ROOT/'BASIS.json').read_bytes())
PULSE=np.array(B['basis'],dtype='f8')/B['scale']
ARMS=('shape','sentence','flow','fast','theta','distance','attention')
TOK=re.compile(r"(?:[A-Za-z]\.){2,}|[0-9]+(?:[.,][0-9]+)*(?:st|nd|rd|th|s)?|[^\W\d_]+(?:['’\-][^\W\d_]+)*|[^\s]")
STOP=set("""the a an its this that those these their it his her i he she him they them you your our we us
been being be are is was were can could may has have had do does did will would must might should get
there who whom which when where why whose how many much what name called known named
at by or in to on out of and not with if through than before for from into as about also then more
any each some so no other one after during all first last""".split())
MONTH=set('january february march april may june july august september october november december'.split())
UNIT=set('million billion trillion thousand hundred percent percentage miles feet km kilometers metres meters years days people months tons pounds dollars minutes'.split())
CONNECT=set('of de da van di du von la del'.split())
CUE=set('named called known entitled titled included includes include termed aka nicknamed'.split())
NUMBER=set('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion trillion zero'.split())

def root(s):
    z=s.lower().replace('’',"'")
    if z.endswith("'s"):z=z[:-2]
    if len(z)>5 and z.endswith('ies'):return z[:-3]+'y'
    if len(z)>6 and z.endswith('ing'):return z[:-3]
    if len(z)>5 and z.endswith('ed'):return z[:-2]
    if len(z)>4 and z.endswith('s') and not z.endswith(('ss','us','is')):return z[:-1]
    return z

def useful(s):return s[0].isalnum() and s.lower() not in STOP

def intent(q):
    t=' '+q.lower()+' '
    if re.search(r'\b(?:percent|percentage|proportion|fraction|ratio)\b',t):return 'ratio'
    if re.search(r'\b(?:how many|how much|how old|how long|how high|how far|how large|what number|what amount|what size)\b',t):return 'number'
    if re.search(r'\b(?:when|which year|what year|what decade|what century|which century|what date|what time|what day|what month)\b',t):return 'time'
    if re.search(r'\b(?:where|which country|what country|what city|what state|what region)\b',t):return 'place'
    if re.search(r'\b(?:who|whose|whom|what person|which person)\b',t):return 'who'
    if re.search(r'\b(?:why|what reason)\b',t):return 'why'
    return 'other'

def split(doc):
    m=list(TOK.finditer(doc))
    raw=[a.group() for a in m]
    lo=[z.lower() for z in raw]
    lemma=[root(z) for z in raw]
    sent=[]
    s=0
    for i,z in enumerate(raw):
        sent.append(s)
        if z in ('?','!',';') or (z=='.' and (not i or lo[i-1] not in {'dr','mr','mrs','st','prof','vs'})):s+=1
    return m,raw,lo,lemma,sent

def propose(raw,lo,sent):
    n=len(raw)
    spans={}
    def addr(i,j,t):
        if not (0<=i<j<=n and j-i<=14 and sent[i]==sent[j-1]):return
        if (i,j) not in spans:spans[i,j]=set()
        spans[i,j].add(t)
    def title(i):
        return i<n and raw[i][0].isupper() and lo[i] not in ('a','an','the','he','she','this','these','it','they','its','his','her','their','in','on','by','from','after','there','as','for','although','when','but','during','at')
    for i,w in enumerate(lo):
        if not w[0].isalnum():continue
        if w[0].isdigit() or w in NUMBER:
            addr(i,i+1,'num')
            if re.fullmatch(r'(?:1[0-9]{3}|20[0-9]{2})s?',w):addr(i,i+1,'year')
            if i+1<n and lo[i+1] in ('%','percent'):addr(i,i+2,'ratio')
            if i+1<n and lo[i+1] in UNIT:
                addr(i,i+2,'unit')
                if i+2<n and lo[i+2] in UNIT:addr(i,i+3,'unit')
            if i and lo[i-1] in ('$','£','€'):
                addr(i-1,i+1,'cash')
                if i+1<n and lo[i+1] in UNIT:addr(i-1,i+2,'cash')
        if w in MONTH:
            addr(i,i+1,'month')
            if i+1<n and lo[i+1][0].isdigit():
                addr(i,i+2,'date')
                j=i+2+int(i+2<n and lo[i+2]==',')
                if j<n and lo[j].isdigit():addr(i,j+1,'date')
        if title(i):
            j=i+1
            while j<n and j-i<8:
                if title(j) or raw[j] in ('&',):j+=1
                elif lo[j] in CONNECT and title(j+1):j+=2
                elif lo[j:j+2]==['of','the'] and title(j+2):j+=3
                else:break
            addr(i,j,'title' if not i or not title(i-1) else 'tail')
            addr(i,i+1,'cap')
        if i and lo[i-1] in ('"','“','‘'):
            for j in range(i+1,min(n,i+13)):
                if lo[j] in ('"','”','’'):
                    addr(i,j,'quote')
                    break
        if w in ('because','since','to'):
            j=i+1
            while j<n and j-i<13 and raw[j][0].isalnum():j+=1
            if j>=i+3:addr(i,j,'reason')
        if not useful(raw[i]):continue
        addr(i,i+1,'word')
        if raw[i][0].isalpha():
            for k in range(1,4):
                j=i+k
                if j>=n or not useful(raw[j]) or raw[j][0].isdigit():break
                addr(i,j+1,'phrase')
    return sorted(spans.items())

class Passage:
    def __init__(self,doc):
        self.doc=doc
        self.matches,self.w,self.l,self.r,self.s=split(doc)
        items=propose(self.w,self.l,self.s)
        self.parts=items
        if not items:return
        self.i,self.j=np.asarray([k for k,_ in items]).T
        self.sent=np.asarray(self.s)[self.i]
        self.span=[(self.matches[i].start(),self.matches[j-1].end()) for (i,j),t in items]
        self.df=Counter(self.r)
        self.types={}
        for (i,j),ts in items:
            if i and self.l[i-1] in CUE:ts.add('cue')
            if i and self.l[i-1] in {'at','in','from','near','to','outside'}:ts.add('prep')
            if i and self.l[i-1]=='by':ts.add('agent')
            if j<len(self.l) and self.l[j] in ('was','is','are','were',',',')'):ts.add('subject')
    def prior(self,kind):
        if kind in self.types:return self.types[kind]
        y=[]
        for (i,j),s in self.parts:
            name='title' in s
            num='num' in s
            v=-.1*(j-i-1)+.24*('subject' in s)+.36*('cue' in s)
            if kind=='ratio':
                v+=3.9*('ratio' in s)+1.25*num
            elif kind=='time':
                v+=3.4*('year' in s)+3.55*('date' in s)+1.0*('month' in s)+.36*num
            elif kind=='number':
                v+=2.9*num+2.55*('unit' in s)+2.8*('cash' in s)-1.4*('year' in s)
            elif kind in ('place','who'):
                v+=2.4*name+.6*('tail' in s)+.35*('cap' in s)+.3*(name and j-i>1)
                v+=.72*('prep' in s) if kind=='place' else .53*('agent' in s)
            elif kind=='why':
                v+=2.6*('reason' in s)
            else:
                v+=1.02*name+.22*('cap' in s)+1.1*('quote' in s)+.15*('phrase' in s)+.4*num
                v+=.52*('cue' in s)
            y.append(v)
        self.types[kind]=np.array(y)
        return self.types[kind]

    def predict(self,q):
        kind=intent(q)
        qw=[z.group() for z in TOK.finditer(q)]
        terms=set(root(s) for s in qw if useful(s))
        hits=[i for i,u in enumerate(self.r) if u in terms]
        if not hits or not self.parts:return kind,[(-1,-1)]*len(ARMS)
        hit=np.array(hits)
        weights=np.array([(1.18 if self.w[i][0].isupper() else 1.)/math.sqrt(self.df[self.r[i]]) for i in hits])
        overlap=np.isin(np.asarray(self.r),sorted(terms))
        counts=np.r_[0,np.cumsum(overlap)]
        prior=self.prior(kind)-2.5*(counts[self.j]-counts[self.i])
        if kind=='other':
            # A candidate directly followed by a content word from the question may be a modifier.
            prior=prior+.35*np.r_[overlap,False][self.j]
        # exclude the candidate's own tokens, independent events on either side
        left=self.i[:,None]-hit
        right=hit-self.j[:,None]+1
        gap=np.maximum(left,right)
        keep=(gap>0)&(np.asarray(self.s)[hit]==self.sent[:,None])
        d=np.maximum(0,gap-1)
        support=keep*weights
        total=support.sum(1)
        pulse=(PULSE[:,np.minimum(d,128)]*support*(d<=128)).sum(2)
        direct=(support/(1+.20*d)).sum(1)
        # Per-address query, one key and weighted binary feature per token. Softmax within a sentence.
        # A zero-value self key of logit zero ensures an empty neighborhood also has a denominator.
        idx=np.arange(len(self.w))
        g=np.maximum(self.i[:,None]-idx,idx-self.j[:,None]+1)
        valid=(g>0)&(self.sent[:,None]==np.asarray(self.s))
        logits=-.20*np.maximum(g-1,0)+2.*overlap
        a=np.exp(logits)*valid
        attention=(a[:,hit]*weights).sum(1)/(1.+a.sum(1))
        scores=[prior,prior+1.55*total]
        scores+=[prior+.85*total+1.85*x for x in pulse]
        scores+=[prior+.85*total+1.85*direct,prior+.85*total+4.6*attention]
        return kind,[self.span[int(np.argmax(x))] for x in scores]
