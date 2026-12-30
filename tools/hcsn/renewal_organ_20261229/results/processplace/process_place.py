"""Handwritten location proposals. stdlib only, no labels, corpus or mutable caches.
Use only predict(row, mode), with row['sentence_texts'] and row['participants'].
Reads the whole paragraph, including first and last mention and initial source.
"""
import re

# Static/destination/source prep weights. Distinct slots even under alias ties.
SITE=dict(in_=17,at=17,on=16,inside=18,within=18,under=16,above=16,below=16,
          outside=16,over=13,around=13,through=14,across=14,into=21,onto=20,
          to=16,toward=12,towards=12)
SITE['from']=16
SITE['in']=SITE.pop('in_')
SKIP=set('a the an some another their its his her our these this that those'.split())
STOP=set('and or but so then there now where which who when while until as if before after that is are was were am be been being do does did will would can could may might must should has have had later also here again up down out away back off about between by along for with it they them causing making forming becoming made called and not more very new each'.split())
FORMS=re.compile(r'\b(?:creat\w*|produc\w*|form(?:s|ed|ing)?|mak(?:e|es|ing)|made|generat\w*|releas\w*|build\w*|built|develop\w*|yield\w*|appear\w*|result\w*)\b')
GONE=re.compile(r'\b(?:destroy\w*|eliminat\w*|remov\w*|consum\w*|use[ds]? up|break\w* down|broken down|disappear\w*|discard\w*|vanish\w*|ceas\w*|dissolv\w*|decompos\w*)\b')
CHANGE=re.compile(r'\b(?:becom\w*|became|turn\w* into|convert\w* (?:to|into)|transform\w* into|chang\w* into)\b')
JOIN=re.compile(r'\b(?:and|with|togeth\w*|mix\w*|combin\w*|join\w*|merg\w*|touch\w*|attach\w*)\b')
HOLD=re.compile(r'\b(?:contain\w*|hold\w*|held|store[sd]?|receive[sd]?|collect[sd]?|surround\w*)\b')
ENTER=re.compile(r'\b(?:enter\w*|reach\w*|fill\w*|penetrat\w*|occup\w*)\b')
SHIFT=re.compile(r'\b(?:leav\w*|left|exit\w*|depart\w*|escap\w*)\b')
HERE=re.compile(r'\b(?:there|here|then|also|next|same|this|these)\b')
CUT=re.compile(r'[.;:!?]|\b(?:but|while|whereas)\b')
W=dict(explicit=27,container=21,own=16,origin=14,conversion=13,join=12,
       continuity=10,minimum=9)
MODES=('local','memory','linked','swap','container','transfer','strict')
def clean(x):
    return ' '.join(x.casefold().split())

def places(s):
    words=list(re.finditer(r"[^\W_]+(?:[-'][^\W_]+)*|[^\w\s]",s))
    for j,m in enumerate(words):
        prep=m.group()
        if prep not in SITE:continue
        v=[]
        for a in words[j+1:j+8]:
            q=a.group()
            if not v and q in SKIP:continue
            if (not q[0].isalpha() or q in SITE or q in STOP or q in SKIP or
                (v and (q.endswith('ing') or q.endswith('ed') or
                         re.fullmatch(r'(?:flow|move|turn|become|take|enter|start|cause|begin|form|create|produce|grow|make|go|come|pass|fall)s?',q)))):break
            v.append(q)
            if len(v)==4:break
        if v and v[0] not in ('of','get','become','form','make','create','produce','cause','move','go','allow','help','begin','start'):
            yield m.start(),prep,' '.join(v)

def facts(s,names):
    hits={}
    for j,N in enumerate(names):
        for x in N:
            for m in re.finditer(r'(?<!\w)'+re.escape(x)+r'(?!\w)',s):
                hits.setdefault(m.span(),set()).add(j)
    spans=[(i,k,j)for (i,k),J in sorted(hits.items())for j in sorted(J)
           if not any(b<=i and k<=e and e-b>k-i for b,e in hits)]
    clear={j for _,_,j in spans}-{j for i,k,j in spans if len(hits[i,k])>1}
    sites=list(places(s))
    local={}
    for i,k,j in spans:
        left=' '.join(CUT.split(s[:i])[-1].split()[-4:])
        right=' '.join(CUT.split(s[k:])[0].split()[:5])
        passive=bool(re.match(r'(?:is|are|was|were|gets?|has been|will be|can be|be)\b',right))
        born=bool(FORMS.search(left) or CHANGE.search(left) or
                  (passive and FORMS.search(right)) or re.match(r'(?:forms?|appears?)\b',right))
        lost=bool(CHANGE.match(right) or GONE.match(right) or (passive and (GONE.search(right) or CHANGE.search(right))))
        leave=bool(SHIFT.match(right))
        loc={};src={}
        for a,p,y in sites:
            if y in names[j] or a==i:continue
            mid=s[k:a] if a>=k else s[a:i]
            if CUT.search(mid):continue
            n=sum(a<b<i or k<=b<a for b,e,h in spans if h!=j)
            w=SITE[p]-min(8,len(mid.split()))-4*n-(3 if a<i else 0)
            if w>=W['minimum']:
                tab=src if p=='from' else loc
                tab[y]=max(w,tab.get(y,0))
        def best(tab):
            return max(tab,key=tab.get,default=None)
        local[j]=(born,lost,leave,best(loc),best(src))
    # Ordered recipient, donor and edge type. Raw span must be unambiguous.
    edges=[]
    for (i,k,j),(b,e,h) in zip(spans,spans[1:]):
        if k>b or j==h or j not in clear or h not in clear:continue
        z=s[k:b]
        if len(z.split())>9 or CUT.search(z):continue
        if HOLD.search(z):edges.append((h,j,'container',s[i:k]))
        elif ENTER.search(z):edges.append((j,h,'container',s[b:e]))
        if CHANGE.search(z) or FORMS.search(z):edges.append((h,j,'conversion',None))
        if JOIN.search(z):
            edges.extend([(h,j,'join',None),(j,h,'join',None)])
    return local,edges,clear,bool(HERE.search(s))

def predict(row,mode='linked'):
    if mode not in MODES:raise ValueError('mode')
    names=[set(clean(v)for v in x.split(';')if clean(v))for x in row['participants']]
    F=[facts(clean(s),names)for s in row['sentence_texts']]
    J=range(len(names));seen=[[t for t,(D,*_)in enumerate(F)if j in D]for j in J]
    first=[min(v,default=len(F))for v in seen];last=[max(v,default=-1)for v in seen]
    out=[]
    for j,t in enumerate(first):
        start='-'
        if t<len(F):
            born,_,_,_,src=F[t][0][j]
            start=src or ('-' if born or t>0 else '?')
        out.append([start])
    interactions=mode not in ('memory','local')
    for t,(D,edges,clear,here) in enumerate(F):
        old=[v[-1] for v in out]
        bids=[{}for j in J]
        default=['-' if t<first[j] or t>last[j] else '?' for j in J]
        def put(j,location,w):
            if not location or location in ('?','-')or location in names[j]:return
            b=bids[j];b[location]=max(b.get(location,0),w)
        for j in J:
            born,lost,leave,dest,src=D.get(j,(False,False,False,None,None))
            if lost:
                default[j]='-';continue
            if mode!='local' and not(leave or born or src):
                put(j,old[j],W['own'])
            if dest:put(j,dest,W['explicit'])
            if j in D and src and not (dest or leave or born):put(j,src,W['origin'])
        if interactions:
            if t and mode not in ('container','strict'):
                prev=F[t-1][2]
                if len(prev)==1:
                    donor=next(iter(prev))
                    for j in clear:
                        if j!=donor and (here or D[j][0]):
                            edges=edges+[(j,donor,'continuity',None)]
            for j,h,kind,literal in edges:
                if D[j][1] or mode=='container' and not literal or mode=='transfer' and literal:continue
                if mode=='strict' and kind=='join':continue
                key=(h+1)%len(names) if mode=='swap' else h
                if key==j:continue
                if literal:
                    q=literal if mode!='swap' else min(names[key],default='')
                else:
                    q=old[key] if kind in ('conversion','continuity') else (D.get(key,(0,0,0,None))[3] or old[key])
                put(j,q,W[kind])
        for j,B in enumerate(bids):
            win=[x for x,v in B.items()if v==max(B.values())]
            out[j].append(win[0] if len(win)==1 else default[j])
    return out
