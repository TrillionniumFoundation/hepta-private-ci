"""Operate on released response bits. No coefficient loader, external action or teacher calls."""
from pathlib import Path
import json,sys,hashlib,re,unicodedata
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from intent.route import state_scores,select
from intent.weights import drive
from bilingual.lex import encode

OPS=('stop','add','diff','mul','div')
LEVEL=(0,2,3,4,5,6,7,8,9,10,12,13,15,16)
def h(raw):return hashlib.sha256(raw).hexdigest()
def word(b):return b.astype('i8')@(1<<np.arange(b.shape[-1]))
def roles(b):return np.asarray(LEVEL)[word(b.reshape(-1,7,4))]
def require(x):
    if not x:raise ValueError('invalid field or input')
def choose(x,v,p):
    peak=x.max(0)
    if peak[6]>=p['outside']:return -1
    ids=np.flatnonzero(peak[:3]>=p['minimum_object'])
    if len(ids)!=1:return -1
    obj=int(ids[0])
    if peak[6]>=p['veto'] and peak[obj]<=peak[6]:return -1
    if obj==2:return 6
    z=np.where(peak[3:6]>=p['minimum_action'],v[3:6],0)
    verb=select((z if z.any() else np.asarray(p['implicit'],float))*p['action_gain'])
    return obj*3+verb if verb>=0 else -1

class Readout:
    def __init__(self,raw,expected):
        require(type(raw)==bytes and len(raw)==24*1024*28 and h(raw)==expected)
        self.digest=expected
        self.array=np.frombuffer(raw,'u1').reshape(24,1024,28)
        require(self.array.max()<=1)
        vocab=(D/'VOCAB.json').read_bytes()
        require(h(vocab)=='9fcc6501e6688a7ecce64d42ddacea155286879405ed377fa180c61e19a068dc')
        m=json.loads(vocab)
        table=roles(self.array[21,:650])
        self.bi=m['bi']
        self.bi['lex']={'en':{},'zh':{}}
        for (lang,k),row in zip(m['words'],table,strict=True):self.bi['lex'][lang][k]=row.tolist()
        self.temporal=m['temporal']
        self.temporal['lexicon']=dict(zip(m['phrases'],roles(self.array[22,:423]).tolist(),strict=True))
        self.aliases=m['aliases'];self.labels=m['labels']
        self.bind=self.array[21,650:732,:20]
        self.facts=self.array[21,732:792,:20].reshape(3,20,20)
        self.numeric=self.array[19:21].reshape(16,128,28)[:11]
        require(not self.array[23,:,-1].any())
        require((self.numeric[:,:,:5].sum(2)==1).all() and (self.numeric[:,:,23:].sum(2)==1).all())
        self.decisions=self.numeric[:,:,:5].argmax(2)
        self.previous=self.numeric[:,:,23:].argmax(2)
    @classmethod
    def open(cls,path):
        expected=json.loads((D/'DENSE.json').read_bytes())['decoded']
        return cls(Path(path).read_bytes(),expected)
    def read(self,bank,source,query):
        require(all(type(t)==int for t in (bank,source,query)) and 0<=bank<24 and 0<=source<8 and 0<=query<128)
        return self.array[bank,128*source+query].copy()
    def language(self,text,scope='joint'):
        if scope=='intent':
            x=drive(text,self.temporal)
            scores,calls=state_scores(x,self.temporal,'hia48')
            key=select(scores);labels=self.temporal['tasks']
        else:
            x=encode(text,self.bi,scope)
            scores,calls=state_scores(x,self.temporal,'hia48')
            key=choose(x,scores,self.bi);labels=self.bi['tasks']
        z=labels[key] if key>=0 else None
        return dict(proposal=z,native=calls,permission=False)
    def fact(self,alias,depth):
        require(type(alias)==str and 0<len(alias)<=64 and type(depth)==int and 0<=depth<=3)
        token=' '.join(unicodedata.normalize('NFKC',alias).casefold().split())
        if token not in self.aliases:return None
        first=np.flatnonzero(self.bind[self.aliases.index(token)])
        if len(first)!=1:return None
        x=int(first[0]);trace=[x]
        for _ in range(depth):
            hits=np.argwhere(self.facts[:,x])
            if len(hits)!=1:return None
            _,y=hits[0];x=int(y);trace.append(x)
        return dict(label=self.labels[x],trace=trace)
    def change(self,state,ev):
        b=self.read(23,state,ev)
        require(not b[-1] and word(b[17:20])==state and word(b[20:27])==ev)
        return int(word(b[:3])),tuple(bool(x) for x in b[10:17])
    def digit(self,operation,x,y,c=0):
        require(operation in ('add','sub','mul') and all(type(a)==int and 0<=a<=9 for a in (x,y,c)))
        require(operation=='mul' or c<=1)
        i,j={'add':(5,10),'sub':(10,15),'mul':(15,23)}[operation]
        out=int(word(self.numeric[x,10*c+y,i:j]))
        carry,digit=divmod(out,16)
        require(digit<10 and carry<10)
        return digit,carry
    def run(self,op,a,b):
        require(op in ['add','diff','mul','div'] and all(type(x)==str and re.fullmatch(r'0|[1-9][0-9]{0,30}',x) for x in (a,b)))
        return self._whole(op,a,b,True)
    def _whole(self,op,a,b,sort_div=False):
        def ge(x,y):return (len(x),x)>=(len(y),y)
        def render(t):return ''.join(map(str,t[::-1])).lstrip('0') or '0'
        def plus(x,y,kind):
            n=max(len(x),len(y));out=[];carry=0
            for u,v in zip(x.zfill(n)[::-1],y.zfill(n)[::-1],strict=True):
                z,carry=self.digit(kind,int(u),int(v),carry)
                out.append(z)
            if kind=='add':out.append(carry)
            else:require(carry==0)
            return render(out)
        if op=='add':return plus(a,b,'add')
        if op=='diff':return plus(a,b,'sub') if ge(a,b) else plus(b,a,'sub')
        if op=='mul':
            out=[0]*(len(a)+len(b))
            for i,p in enumerate(reversed(a)):
                carry=0
                for j,q in enumerate(reversed(b)):
                    z,carry=self.digit('mul',int(p),int(q),carry)
                    out[i+j],u=self.digit('add',z,out[i+j])
                    carry,v=self.digit('add',carry,u)
                    require(not v)
                out[i+len(b)]=carry
            return render(out)
        x,y=(a,b) if not sort_div or ge(a,b) else (b,a)
        if y=='0':return None
        rem='0';out=''
        for ch in x:
            rem=(rem+ch).lstrip('0') or '0'
            k='0'
            while ge(rem,y):
                require(k!='9')
                rem=plus(rem,y,'sub');k=plus(k,'1','add')
            out+=k
        return (out.lstrip('0') or '0') if rem=='0' else None

class DecimalRead:
    """Host sets scale and checks bounds. Only recovered digits perform arithmetic."""
    def __init__(self,model):self.model=model
    @staticmethod
    def split(x):
        if type(x)!=str or len(x)>65 or not re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.[0-9]+)?',x):return None
        a,_,b=x.partition('.')
        if len(a)+len(b)>64:return None
        b=b.rstrip('0')
        return (a+b).lstrip('0') or '0',len(b)
    def run(self,op,x,y):
        a,b=self.split(x),self.split(y)
        if not a or not b or op not in ('add','mul','diff','div','rdiv'):return None
        if op=='rdiv':a,b=b,a;op='div'
        (x,i),(y,j)=a,b
        if op=='mul':s=i+j
        else:
            s=max(i,j)
            x=(x+'0'*(s-i)).lstrip('0') or '0'
            y=(y+'0'*(s-j)).lstrip('0') or '0'
            if op=='div':s=63;x+='0'*s
        z=self.model._whole(op,x,y)
        if z is None:return None
        if s:
            z=z.zfill(s+1)
            z=(z[:-s]+'.'+z[-s:]).rstrip('0').rstrip('.')
        return z if self.split(z) else None
