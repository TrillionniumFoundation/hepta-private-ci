"""Compile a small immutable role classifier from a two-channel terminal state."""
from pathlib import Path
import json,re,itertools,sys,tempfile
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import stem
from source import need

W=json.loads((HERE/'WEIGHTS.json').read_bytes())
N=W['entities']
AXIS={k:tuple(z) for lex,z in W['direction'] for k in lex.split()}
ENTITY=re.compile(r'\b[A-Z]\b')
WORD=re.compile(r'[a-z]+|[0-9]+')
HOUR=re.compile(r'\b(1[012]|[1-9])\b')
MODES=('hia48','no_theta','f64','last','bag','first','attention')


def entities(s):
    return [(m.start(),ord(m[0])-65) for m in ENTITY.finditer(s)]


def vocab():
    c=W['clock']
    index={k:{} for k in MODES}
    margins={}
    calls=0
    for n in range(1,c['limit']+1):
        seq=list(itertools.product(range(2),repeat=n))
        x=np.eye(2)[np.asarray(seq)]
        u=c['drive']*np.concatenate([x,-x],axis=2)
        for arm in MODES:
            if arm=='first':score=x[:,0]
            elif arm=='last':score=x[:,-1]
            elif arm=='bag':score=x.sum(1)
            elif arm=='attention':
                # Last query = 1, keys = position, values = role one-hot.
                att=np.exp(np.arange(n)-n+1.)
                score=(att/att.sum())@x
            else:
                z,used=stem.recurrent(u,backend='hia48' if arm=='hia48' else 'f64',
                    dt=c['dt'],use_theta=arm!='no_theta')
                calls+=int(used)
                y=z[:,-1].reshape(len(seq),-1,4)
                score=np.asarray(c['readout'][:y.shape[1]])@(y[:,:,:2]-y[:,:,2:])
            for key,(a,b) in zip(seq,score,strict=True):
                index[arm][key]=int(b>a) if a!=b else -1
                margins[arm]=min(margins.get(arm,1e3),float(abs(a-b)))
    return index,dict(lerp=calls,patterns=len(index['hia48']),
        min_margin={k:round(s,10) for k,s in margins.items()},
        differs_last={k:sum(i!=q[-1] for q,i in z.items()) for k,z in index.items()})


def clause(s):
    """Return two entity indices, their role-event sequence, and a signed unit lattice vector."""
    if type(s)!=str or not 1<=len(s)<=512:return None
    marks=entities(s)
    ids=list(dict.fromkeys(x for _,x in marks))
    if len(ids)!=2:return None
    # Replace only context fillers, retaining every source offset.
    text=s.lower().replace('over there',' '*10)
    when=HOUR.search(text) if ('clock' in text or ':00' in text) else None
    if when:
        dx,dy=W['clockwords'][int(when[1])]
        end=when.start()
        if re.search(r"\b[a-z]['’]s\s*$",text[:end]):
            end=marks[1][0]
    else:
        dx=dy=0
        end=None
        for term in WORD.finditer(text):
            if term[0] not in AXIS:continue
            x,y=AXIS[term[0]]
            if end is None:end=term.start()
            # Opposite indications in a subsequent relative clause describe the other role.
            dx,dy=dx or x,dy or y
        if end is None:return None
    seq=tuple(ids.index(j) for offset,j in marks if offset<end)
    if not 1<=len(seq)<=W['clock']['limit']:return None
    return ids[0],ids[1],seq,dx,dy


def translate(p,roles):
    if p is None:return None
    a,b,s,x,y=p
    k=roles[s]
    if k<0:return None
    return (a,b,x,y) if not k else (a,b,-x,-y)


def query(s):
    if type(s)!=str or len(s)>512:return None
    a=entities(s)
    if len(a)!=2:return None
    return a[0][1],a[1][1]


def label(x,y):
    # Thresholded three-way signed axes. Nonzero coordinates have magnitude >=1.
    def read(i,d):
        scores=[v*d+b for v,b in zip(W['sign_code'][i],W['bias'],strict=True)]
        return scores.index(max(scores))
    return W['labels'][read(1,y)][read(0,x)]
