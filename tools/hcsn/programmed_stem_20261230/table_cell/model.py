"""An authored table-intent and column proposal. No SQL construction or execution."""
from pathlib import Path
import re,json,sys,unicodedata
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from stem import recurrent

def need(x):
    if not x: raise ValueError('table contract')


def tokens(s):
    need(type(s)==str and len(s)<=4096)
    return re.findall(r"[^\W_]+",unicodedata.normalize('NFKC',s).lower())


def lemma(t):
    if t.endswith("ies") and len(t)>4: return t[:-3]+"y"
    return t[:-1] if len(t)>3 and t.endswith('s') and not t.endswith(('ss','us')) else t


def find(a,b):
    return next((i for i in range(len(a)-len(b)+1) if a[i:i+len(b)]==b),-1)


class Table:
    def __init__(self,raw=None):
        b=(HERE/'WEIGHTS.json').read_bytes() if raw is None else raw
        self.w=w=json.loads(b)
        need(w['classes']==['value','max','min','count','sum','average'])
        self.stop=set(w['omit'].split())
        self.rows=[(c,n,tuple(tokens(u))) for c,n,g in w['phrases'] for u in g.split()]
        self.rows.extend((c,n,tuple(tokens(u))) for c,n,u in w['patterns'])
        self.syn={}
        for row in w['synonyms']:
            names=set(map(lemma,row.split()))
            for a in names: self.syn.setdefault(a,set()).update(names)
        self.cache={}
        self.calls=0

    def align(self,q,hd,rich):
        w=self.w['column_score']
        h=[lemma(s) for s in hd if s not in self.stop]
        if not h: return 0
        a=list(map(lemma,q))
        j=find(a,h)
        if j>=0:
            return w['ordered']+len(h)*w['single']+w['contiguous']+w['density']+(j<=4)*w['early']
        if not rich: return 0
        pos=[]
        for name in h:
            if name in a: pos.append((a.index(name),2))
            else:
                related=self.syn.get(name,())
                i=next((i for i,k in enumerate(a) if k in related),-1)
                if i>=0: pos.append((i,1))
        if not pos: return 0
        idx=min(t[0] for t in pos)
        total=sum(t[1] for t in pos)
        return (w['density']*total)//(2*len(h))+total*w['single']+(idx<=4)*w['early']+(idx<=1)*w['prefix']

    def encode(self,question,headers,types,rich=True):
        q=tuple(tokens(question))
        hs=[tokens(h) for h in headers]
        need(1<=len(hs)==len(types)<=self.w['max_headers'] and 1<=len(q)<=self.w['max_tokens'])
        s=[self.align(q,h,rich) for h in hs]
        rank=sorted(range(len(s)),key=lambda j:-s[j])
        j=rank[0]
        diff=s[j]-(s[rank[1]] if len(rank)>1 else 0)
        column=j if diff>=self.w['reliable_column_gap'] else -1
        # A six-dimensional drive per token. Evidence stays at the end of each phrase.
        a=np.zeros((len(q),6),dtype=int)
        a[0,0]=self.w['value_bias']
        for c,n,phrase in self.rows:
            i=find(q,phrase)
            if i<0: continue
            score=n
            if rich:
                score+=self.w['prefix_bias']*(i<4)
                if len(phrase)==1 and any(phrase[0] in h for h in hs):
                    score-=self.w['header_drag']
                if column>=0 and c in (1,2,4,5):
                    if types[column]=='text': score-=self.w['type_inhibition']
                    if len(phrase)==1 and phrase[0] in hs[column]:
                        a[i,0]=max(a[i,0],self.w['value_bias']+self.w['selected_header_bonus'])
            k=i+len(phrase)-1
            a[k,c]=max(a[k,c],score)
        return column,np.clip(a,0,self.w['scale'])

    def read(self,a,mode):
        need(mode in ('hia48','f64','no_theta','static','end'))
        if mode=='static':
            return int(np.argmax(a.max(0)))
        # One temporal trace per unique signed input history. Key includes mode, weights
        # are private to this object and proposals for other weights get a new Table.
        u=a.astype('f8')/self.w['scale']
        identity=(mode,self.w["clock"],tuple(self.w["readout"]))
        pending=list(dict.fromkeys(row.tobytes() for row in u.T if (identity,row.tobytes()) not in self.cache))
        if pending:
            xx=np.stack([np.frombuffer(row,'f8') for row in pending])
            z=np.stack([xx,-xx],axis=2)
            r,n=recurrent(z,backend='hia48' if mode=='hia48' else 'f64',
                          dt=self.w['clock'],use_theta=(mode!='no_theta'))
            self.calls+=n
            delta=r[:,:,::2]-r[:,:,1::2]
            evidence=delta@np.array(self.w['readout'][:delta.shape[2]])
            for row,y in zip(pending,evidence):
                self.cache[identity,row]=float(y[-1] if mode=='end' else y.max())
        return int(np.argmax([self.cache[identity,row.tobytes()] for row in u.T]))

    def propose(self,text,headers,types,mode='hia48',rich=True):
        try:
            j,a=self.encode(text,headers,types,rich)
        except ValueError:
            return -1,-1
        return self.read(a,mode),j
