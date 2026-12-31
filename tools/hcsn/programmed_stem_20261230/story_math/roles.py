"""Hand-specified local signatures. A single ordered pair of amounts, without an answer or a type."""
import re
from collections import Counter
from dataclasses import dataclass
import numpy as np
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D)]
from hia_theta import _native_lerp,Q,positive_grid
ITEM=re.compile(r"\d+(?:\.\d+)?|[a-z]+|[.,;!?]")
STOP=set("""a an of on and in into at the was is for some from that if or my there had has have be were are did in to she he his her many how do does it by with as then they you him our this their them much their these so after before other who added add put gets get give total all more less fewer now left together rest already only about gave later still each than taken took came joined got will make may what while went yet day days initially new need total sold remaining first same another would cost altogether""".split())
UNITS=set("cup piece bottle pack pair box bag group number amount hour minute".split())
def tok(s):return ITEM.findall(s.lower())
def match(s,p):return re.search(r'\b(?:'+p+r')\b',s) is not None
def singular(w):
    if w in ('men','women','children','people'):return {'men':'man','women':'woman','children':'child','people':'person'}[w]
    if w.endswith('ies'):return w[:-3]+'y'
    if w.endswith(('xes','ches','shes')):return w[:-2]
    return w[:-1] if w.endswith('s') and len(w)>3 and not w.endswith(('ss','us')) else w
def content(xs):return {singular(x) for x in xs if x.isalpha() and x not in STOP}
@dataclass(frozen=True)
class Cue:
    row:int
    col:int
    pair:tuple
    count:int
    reason:str
class Roles:
    def __init__(self,native=True):
        self.native=_native_lerp() if native else lambda a,b,c:(a*(Q-c)+b*c)//Q
        self.calls=0
        rates,w,_=positive_grid()
        self.clock=[Q]
        state=[Q]*len(rates)
        rates_q=[round(Q*(-np.expm1(-x/6))) for x in rates]
        self.modes=len(rates_q)
        self.error=0.
        for i in range(1,10):
            state=[self.native(v,0,d) for v,d in zip(state,rates_q,strict=True)]
            self.calls+=len(rates_q)
            self.clock.append(round(float(np.dot(w,state))))
            actual=float(np.dot(w,np.exp(-rates*i/6)))
            self.error=max(self.error,abs(self.clock[-1]/Q-actual))
        assert self.error<15/Q
    def recent(self,dist):return self.clock[min(9,dist)]
    def anchors(self,t,at,j):
        part={}
        for n in range(at[j]+1,min(len(t),at[j]+11)):
            v=t[n]
            if v[0].isdigit() or v in '.,;!?':break
            if v.isalpha() and v not in STOP:
                key=singular(v)
                if key not in part:part[key]=self.recent(n-at[j]-1)
        return part
    def choose(self,body,question,flat=False,guard=True):
        b=body.lower();q=question.lower()
        t=tok(b)+['.']+tok(q)
        at=[i for i,w in enumerate(t) if w[0].isdigit()]
        amounts=[t[i].lstrip('0') or '0' for i in at]
        n=len(at)
        bad=Cue(0,0,(),n,'unbound')
        if n<2 or any('.' in x or len(x)>31 for x in amounts):return bad
        focus=content(tok(q))
        tags=[self.anchors(t,at,j) for j in range(n)]
        freq=Counter(k for row in tags for k in row)
        linked=False;reason='two'
        pair=(0,1)
        if n>2:
            shared=focus & freq.keys()
            def raw(j):
                return sum(((Q if flat else tags[j][k])*(2 if k in UNITS else 5)) for k in shared&tags[j].keys() if freq[k]<n)
            scores=[raw(u) for u in range(n)]
            order=sorted(range(n),key=lambda j:-scores[j])
            if scores[order[1]]<=scores[order[2]]:return bad
            pair=sorted(order[:2]);reason='focused'
            linked=True
        x,y=[amounts[i] for i in pair]

        together=match(q,'in all|altogether|together|in total|sum|combined|and')
        target=match(q,'more|fewer|less|longer|taller|farther|higher|difference|shorter|greater|larger|smaller|older|younger|extra')
        initial=match(q,'first|start|initially|beginning|originally|before')
        unitq=match(q,'each|per|equally|average|cost of one|every')
        israte=match(b,'each|per|every|equally|groups of|rows of|packs of|packages of|times as|same number')
        outflow=match(b,'gave|gives|giving|spent|spend|sold|sell|selling|ate|lost|lose|taken|took away|uses|used|died|cut off|bought|picked|flew away|away|lost|removed|remove|broke|decreased')
        inflow=match(b,'received|gain|gained|grew|added|add|found|join|joined|got|picked up|increased|collected|came|more')
        seen=match(b,'total|in all|together|altogether|in total|combined')
        start=match(b,'some|a few')
        remaining=match(q,'left|remain|still|now|remaining|yet|need|rest|stayed|already')
        change=match(q,'find|add|spend|receive|lost|lose|bought|give|gave|pick|sell|use|cut|gain|cost|join|ate|collected')
        geometry=match(b,'square|area') and match(q,'width|length|long|wide')
        if geometry:row=9
        elif israte:
            # rates with a stated total and unknown number of groups
            if seen or match(b,'equally|each day|same number|each week|each month'):row=5
            elif match(b,'per|each|every|groups of|rows of|packs of|packages of'):
                # what is asked for: container, time unit, or object?
                r=re.search(r'\b(?:each|per|every)\s+([a-z]+)',b)
                if r and singular(r[1]) in focus and not unitq:row=5
                else:row=4
            else:row=6
        elif seen:row=7
        elif outflow and not inflow:row=2
        elif inflow and not outflow:row=1
        elif inflow and outflow:row=3
        elif match(b,'left|rest|still|remaining'):row=8
        elif match(b,'more than|less than|fewer than|longer than|larger than'):row=10
        else:row=0
        if guard:
            if row==4 and (match(q,'how many (?:days|weeks|hours|minutes|seconds|groups|packs|packages|bags|rows|boxes|sets|grades)') or match(q,'how long')):row=5
            if linked:
                counts={w:freq[w] for w in shared if freq[w]<n}
                anchors={i for i in range(n) if any(w in tags[i] for w in counts)}
                # Require two and only two supported addresses. No arbitrary tie-breaking.
                if len(anchors)!=2 or set(pair)!=anchors:return Cue(0,0,(),n,'ambiguous')
                if any(w in counts and counts[w]==2 for w in ('farther','longer','away','taller','friend','park','day','place','school','found','later')):return Cue(0,0,(),n,'context')
        kind=(1 if target else 2 if initial else 5 if unitq else 6 if together else
              3 if change else 4 if remaining else 0)
        flags=[linked,start,match(b,'left|now|still|remaining|rest|at first'),match(q,'than')]
        col=kind+sum((8<<i)*int(bv) for i,bv in enumerate(flags))
        return Cue(row,col,(x,y),n,reason)
