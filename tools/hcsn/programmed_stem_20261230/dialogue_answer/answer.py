"""Frozen sparse linear short-span readout."""
from observe import *
MONTH=set('january february march april may june july august september october november december'.split())
DATES=MONTH|set('yesterday tomorrow today monday tuesday wednesday thursday friday saturday sunday day days week weeks month months year years recently summer spring winter fall autumn tonight weekend weekends christmas halloween'.split())
NUM=set('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty hundred thousand first second third fourth half couple several many few'.split())
BREAK=set('to and so of for the on in at from as is am are be was were been it me us we my i you they he she her him his our their your if that this then which an a but have has had would will can might with about by just really though also into while here there when where why what yes no how did do does not or like been very too all who some any thank thanks wow hey hi such out up got went go going get want wonderful great see good love think know'.split())
START=set('in to at near from for like called named as is am are the with my a an read of was were went about play playing got into his her by on'.split())
PLACES=set('in to at from near around into outside inside visiting visited'.split())
HELP=set('told said asked mention mentioned recommend recommended suggestion discussed'.split())
def how(q):
    a=words(q)
    x=set(a[:6])
    if 'when' in x or x&{'date','year','month','day','long','time'}:return 'when'
    if x&{'many','often','old','much','number'}:return 'number'
    if x&{'where','place','location','city','country','state'}:return 'where'
    if x&{'who','whose','name'}:return 'who'
    return 'default'

def candidate(matrix,ind,kind,lex):
    t=matrix.tokens[ind]
    low=[x.lower() for x in t]
    lem=[lemma(x) for x in low]
    match=[lex.get(x,(0,0.))[1] for x in lem]
    quoted=set()
    for m in re.finditer(r'["“]([^"”]+)["”]',matrix.rows[ind][2]):quoted.update(words(m[1]))
    left=[]
    last=0.
    for z in match:left.append(last);last=max(z,last*.75)
    right=[]
    last=0.
    for z in reversed(match):right.append(last);last=max(z,last*.75)
    right=right[::-1]
    best=(-1000.,0,0)
    for a in range(len(low)):
        if low[a] in BREAK or low[a] in HELP:continue
        prev=low[a-1] if a else ''
        cap=number=date=copied=rare=0
        for b in range(a,min(a+6,len(low))):
            x=low[b]
            if x in BREAK or (kind!='when' and x in {'last','next','yesterday','tomorrow','earlier','later'}):break
            n=b-a+1
            number+=int(x in NUM or x[0].isdigit())
            date+=int(x in DATES or re.fullmatch('(?:19|20)[0-9]{2}',x)!=None)
            cap+=int(t[b][0].isupper() and b!=0)
            copied+=match[b]
            rare+=int(matrix.df[lem[b]]<=3)
            nxt=low[b+1] if b+1<len(low) else ''
            edge=int(b+1==len(low) or nxt in BREAK or nxt in HELP or match[b+1]>0)
            proper=cap/n
            typed={'who':proper,'when':float(date>0),'where':.6*int(prev in PLACES)+.4*proper,'number':float(number>0),
                     'default':.30*proper+.30*rare/n}[kind]
            row=(0.,0.,left[a],right[b],proper,typed,int(prev in START or (a>0 and match[a-1]>0)),edge,
                 int(date>0 and kind=='when'),int(number>0 and kind in ('when','number')),copied,
                 int(prev in ('no','not','never','without')),n,int(x in quoted and low[a] in quoted))
            score=dot(P['U'],row)
            if score>best[0]:best=score,a,b+1
    return best

def outputs(matrix,q):
    ranks,cov,lex=matrix.query(q)
    kind=how(q)
    spans={i:candidate(matrix,i,kind,lex) for i in sorted(set().union(*ranks.values()))}
    result=[]
    for arm in ARMS:
        order=ranks[arm]
        ranked=[]
        for pos,i in enumerate(order):
            base,a,b=spans[i]
            ranked.append((base+P['U'][0]/(1+pos)+P['U'][1]*cov[i],-pos,i,a,b))
        score,_,i,a,b=max(ranked)
        yes=int(a<b and cov[i]>=P['publish'][0] and spans[i][0]>=P['publish'][1])
        result.append([order,i,a,b,yes])
    return result
