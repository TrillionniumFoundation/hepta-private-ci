"""ID-renaming-invariant path images with explicit local edit-consumption assumptions.
No labels, parser, corpus or external facts. A state ID is opaque and hashable.
"""
from itertools import permutations
import unicodedata,re

OPEN=object()
EMPTY=frozenset()

def normal(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ' '.join(re.findall(r'[^\W_]+',''.join(x for x in s if not unicodedata.combining(x))))

def check(v,message):
    if not v:raise ValueError(message)

def only(v):return frozenset((v,))

def join(sets):
    values=set()
    for s in sets:
        if s is OPEN:return OPEN
        values.update(s)
    return frozenset(values)

def classify(image):
    if image is OPEN:return 'open'
    if not image:return 'incompatible'
    if len(image)>1:return 'disagree'
    return 'single'

def terminal(image):
    return next(iter(image)) if classify(image)=='single' else None

def ordered_tail(D,E,gap,t,need):
    """Image for one possible order. Requires |t|<=2 and >=2 fresh states.
    gap=(x,p) missing in D and E. Need is a list of not-yet-consumed keys.
    """
    if not need:return OPEN
    if len(need)>len(t):return EMPTY
    if len(need)==len(t):
        x=need[0][0]
        for r,key in zip(t,need,strict=True):
            if (x,r)!=key:return EMPTY
            x=E[key]
        return only(x)
    check(len(t)==2 and len(need)==1,'suffix arity')
    a,p=need[0]
    b=E[a,p]
    u,v=t
    choices=set()
    if p==v:
        # The missing action can target a fresh state z, then (z,u) can target a.
        choices.add(b)
    if p==u:
        last=b,v
        if last in E:pass          # consumed twice or an already consumed edit
        elif last==gap:choices.add(a)  # consistency of the same unknown key
        elif D.get(last) is not None:choices.add(D.get(last))
        else:return OPEN
    return frozenset(choices)

def image(D,E,task,mode='cover'):
    """Endpoint image over all extensions of D, with child E taking precedence.
    Use free for no edit-consumption contract, cover for each once in any order,
    or ordered for each once in insertion order. E must have distinct keys.
    """
    check(mode in ('free','cover','ordered'),'mode')
    x,path=task
    seen=[]
    for j,p in enumerate(path):
        key=(x,p)
        if key in E:
            if mode!='free':
                if key in seen:return EMPTY
                if mode=='ordered' and key!=tuple(E)[len(seen)]:return EMPTY
                seen.append(key)
            x=E[key]
        elif D.get(key) is not None:x=D.get(key)
        else:
            if mode=='free':return OPEN
            tail=path[j+1:]
            if len(tail)>2:return OPEN  # fail closed outside prior-parser support
            left=tuple(k for k in E if k not in seen)
            if len(left)>len(tail):return EMPTY
            orders=(left,) if mode=='ordered' else permutations(left)
            return join(ordered_tail(D,E,key,tail,z) for z in orders)
    return only(x) if mode=='free' or len(E)==len(seen) else EMPTY

def decide(pool,images,choice='highest'):
    """pool maps task to lexical score. highest keeps original top set only,
    all ignores the scores, feasible reranks after incompatible tasks are removed.
    """
    check(choice in ('highest','all','feasible'),'choice')
    if not pool:return None,'no_parse'
    use=list(pool)
    if choice=='feasible':
        use=[t for t in use if images[t] is OPEN or images[t]]
        if not use:return None,'incompatible'
    if choice!='all':
        m=max(pool[t] for t in use)
        use=[t for t in use if pool[t]==m]
    answer=join(images[t] for t in use)
    return terminal(answer),classify(answer)

def ranked(q,parser):
    tokens=normal(q).split()
    eligible={}
    for i in range(len(tokens)):
        for j in range(i+1,min(len(tokens),i+parser.longest)+1):
            key=' '.join(tokens[i:j])
            for src in parser.alias.get(key,()):
                if len(key)>eligible.get(src,(0,))[0]:eligible[src]=len(key),i,j
    if not eligible:return {}
    ranked=[]
    for src,(n,i,j) in eligible.items():
        if n!=max(x[0] for x in eligible.values()):continue
        line=' '+' '.join(tokens[:i]+['entity']+tokens[j:])+' '
        active={}
        for k,words in parser.lex.items():
            hits=[(w,line.index(' '+t+' ')) for t,w in words if ' '+t+' ' in line]
            if hits:
                v=max(a for a,b in hits)
                active[k]=v,min(b for a,b in hits if a==v)
        for path in parser.options(src):
            score=-5*(len(path)-2)+sum(active.get(p,(0,0))[0] for p in set(path))
            score-=8*(len(path)-len(set(path)))
            if path[-1] in active and active[path[-1]][1]<24:score+=4
            if path[-1]=='P495' and ' country ' in line:score+=1
            ranked.append((score,src,path))
    return {(node,path):score for score,node,path in ranked}

class _Local:
    """Immutable parent.get(key) -> single ID or None. Cache lives for just one call."""
    def __init__(self,parent):
        self.cache={}
        self.parent=parent
    def get(self,key):
        if key not in self.cache:
            self.cache[key]=self.parent.get(key)
        return self.cache[key]

def predict(question,actions,parent,parser):
    """Return four ID-or-None decisions for exactly one question.
    actions is {(subject,relation): new_object}, a conflict-free child map.
    parent.get((subject,relation)) returns an ID or None; no set-valued rows.
    parser is the original Parser, options of length 2..4 supported by parent.
    Requires at least two unused states. Never reads any benchmark identifier,
    reference, alias list for scoring, prior predictions, or companion questions.
    """
    D=_Local(parent)
    E=dict(actions)
    pool=ranked(question,parser)
    free={q:image(D,E,q,'free') for q in pool}
    covered={q:image(D,E,q,'cover') for q in pool}
    return dict(agree=decide(pool,free)[0],
                locked_cover=decide(pool,covered)[0],
                all_cover=decide(pool,covered,'all')[0],
                rank_cover=decide(pool,covered,'feasible')[0])

def consensus(question,actions,parent,parser):
    """Require all compatible options (all lexical scores) to force one ID."""
    return predict(question,actions,parent,parser)['all_cover']

def filtered(question,actions,parent,parser):
    """First drop incompatible options, then require unanimity at the highest score."""
    return predict(question,actions,parent,parser)['rank_cover']
