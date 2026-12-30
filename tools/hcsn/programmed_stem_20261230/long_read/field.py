"""A fixed event field. Only item-local dialogue text and the current question enter the scores."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
import sys,json,math,re,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
import hia_theta as ht
import numpy as np
F=json.loads((ROOT/'FIELD.json').read_bytes())
TOK=re.compile(r"[a-z0-9]+(?:['’][a-z]+)?")
STOP=set(F['stop'].replace('’',"'").split())
ARMS=('recent','bm25','static','field','plain','unit','exp','no_role','no_local','no_idf')
def checked(v):
    if not v:raise ValueError('profile')
def words(s):
    checked(type(s)==str)
    return TOK.findall(s.lower().replace('’',"'"))
@lru_cache(131072)
def lemma(s):
    if s.endswith("'s"):s=s[:-2]
    if len(s)>=5 and s.endswith('ies'):return s[:-3]+'y'
    if len(s)>=5 and s.endswith('s') and not s.endswith(('ss','us','is')):s=s[:-1]
    if len(s)>5 and s.endswith('ing'):s=s[:-3]
    elif len(s)>4 and s.endswith('ed'):s=s[:-2]
    if len(s)>3 and s[-2]==s[-1] and s[-1] in 'bdfgmnprt':s=s[:-1]
    return s
ALIAS=defaultdict(set)
for row in F['aliases']:
    g=set(lemma(t) for t in row.split())
    for t in g:ALIAS[t].update(g-{t})

def pulse(mode):
    out=[]
    n=0
    for dt in F['dt']:
        m=ht.ThetaMemory(backend=mode)
        a=np.array([m.step(np.array([float(k==0)]),dt=dt)[0] for k in range(F['refractory']+1)])
        out.append(np.rint(a/a[0]*65536).astype(int).tolist())
        n+=m.native_calls
    return out,n
RAW,CALLS=pulse('hia')
checked(RAW==pulse('q24')[0])
PULSE={'flow':[(x+y)/131072 for x,y in zip(*RAW)],'unit':[1.]*(F['refractory']+1),
       'exp':[math.exp(-.20*k) for k in range(F['refractory']+1)]}
def feature(q):
    qraw=words(q)
    w=tuple(dict.fromkeys(lemma(t) for t in qraw if t not in STOP and len(t)>1))
    if not w:w=tuple(dict.fromkeys(lemma(t) for t in qraw if len(t)>1))
    aux={'you','your','yours','youve'}
    is_assistant=bool(set(qraw)&aux and set(qraw)&{'recommend','recommended','suggest','suggested','suggestions','advice','said','gave','told','answer','showed','mentioned','list','explain','explanation'})
    return w,'assistant' if is_assistant else 'user'
def compile_query(q):
    names,role=feature(q)
    exact={t:i for i,t in enumerate(names)}
    lex={t:(i,1.) for t,i in exact.items()}
    for t,i in exact.items():
        for a in ALIAS.get(t,()):lex.setdefault(a,(i,.38))
    return len(names),role,lex

def encode(q,dialogs):
    m,preferred,lex=compile_query(q)
    docs=[]
    for session in dialogs:
        turns=[]
        counts=Counter()
        size=0
        for role,s in session:
            checked(role in ('user','assistant'))
            raw=words(s)
            size+=len(raw)
            events=[]
            for pos,t in enumerate(raw):
                item=lex.get(lemma(t))
                if item is None:continue
                idx,z=item
                if z==1.:counts[idx]+=1
                events.append((pos,idx,z))
            if events:turns.append((role,events))
        docs.append((size,counts,turns))
    return m,preferred,docs

def bank(q,dialogs):
    m,preferred,docs=encode(q,dialogs)
    n=len(docs)
    checked(n>0)
    lengths=sum(t[0] for t in docs)
    avg=max(1.,lengths/n)
    df=Counter()
    for size,counts,_ in docs:df.update(counts.keys())
    idf=[math.log((n+1)/(df[i]+.5)) for i in range(m)]
    weights=[max(.25,min(x,math.log(n+1))) for x in idf]
    ordinary=[1.]*m
    vectors={name:[] for name in ARMS}
    cover=[]
    for j,(size,counts,turns) in enumerate(docs):
        sat=F['k1']*(1-F['length']+F['length']*size/avg)
        bm=sum(idf[i]*((1+F['k1'])*a)/(a+sat) for i,a in counts.items())
        bits=0
        for i in counts:bits|=1<<i
        cover.append(bits)
        vectors['bm25'].append(bm)
        vectors['recent'].append(j+1.)
        for profile,modes in [('full',('flow','unit','exp','off')),('plain',('flow',)),
                              ('no_role',('flow',)),('no_idf',('flow',))]:
            w=ordinary if profile=='no_idf' else weights
            whole={}
            tops={k:0. for k in modes}
            for speaker,events in turns:
                gain=1.
                if profile!='no_role' and speaker==preferred:
                    gain=F['anchor_boost_user' if speaker=='user' else 'anchor_boost_assistant']
                peaks={}
                pair={key:{} for key in modes if key!='off'}
                previous=None
                for pos,i,z in events:
                    if profile=='plain' and z!=1.:continue
                    amp=z*w[i]
                    peaks[i]=max(peaks.get(i,0.),amp)
                    whole[i]=max(whole.get(i,0.),amp*gain)
                    if previous is not None:
                        a,b,h=previous
                        gap=pos-a-1
                        if i!=b and gap<=F['refractory']:
                            for key,events2 in pair.items():
                                bonus=min(amp,h)*PULSE[key][gap]
                                events2[i]=max(events2.get(i,0.),bonus)
                    previous=pos,i,amp
                base=sum(peaks.values())
                for key in tops:
                    extra=sum(pair[key].values()) if key!='off' else 0.
                    tops[key]=max(tops[key],gain*(F['gain'][1]*base+F['gain'][2]*extra))
            global_score=F['gain'][0]*bm+F['gain'][3]*sum(whole.values())
            if profile=='full':
                vectors['no_local'].append(global_score)
                for mode,name in [('off','static'),('flow','field'),('exp','exp'),('unit','unit')]:
                    vectors[name].append(global_score+tops[mode])
            else:vectors[profile].append(global_score+tops['flow'])
    def ratio(b):
        return sum(w for i,w in enumerate(weights) if b&(1<<i))/max(1e-9,sum(weights))
    ranks=[]
    for arm in ARMS:
        z=vectors[arm]
        checked(len(z)==n)
        order=sorted(range(n),key=lambda k:(-z[k],k))[:10]
        support=0
        for k in order[:5]:support|=cover[k]
        allowed=ratio(cover[order[0]])>=F['gates'][0] and ratio(support)>=F['gates'][1]
        ranks.append([order,int(allowed)])
    return ranks

def visible(doc):
    strings=[[(m['role'],m['content']) for m in turns] for turns in doc['haystack_sessions']]
    return doc['question'],strings
