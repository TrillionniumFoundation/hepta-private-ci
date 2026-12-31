"""Read surface→cue and state weights from the loaded model. Language-specific tokenization is external."""
from pathlib import Path
import hashlib,json,re,unicodedata,zlib
from dataclasses import dataclass
import numpy as np
D=Path(__file__).resolve().parent
ROLES='UNK IN OUT SELL BUY USED FREE PLUS MINUS HAVE START END LEFT TOTAL NEED CAP'.split()
AXES='CTL BMN'.replace(' ','')
UNIT=re.compile(r'^([CTLBMVN])(\d+(?:/\d+)?)$')
NUM=re.compile(r'(?<!\d)(?:\d+/\d+|\d+\.\d+|\d+)(?!\d)')
CUT=re.compile(r'[?!？。！.；;,，:\n]|\b(?:and|then|but)\b|又|然后|接着|随后')
def sha(data):return hashlib.sha256(data).hexdigest()
class Stop(Exception):pass
def need(value,why='syntax'):
    if not value:raise Stop(why)

def image(work,key,old=False):
    ref=json.loads((D/('GRAFT.json' if old else 'REVISION.json')).read_text())[key]
    raw=(work/('qlang' if old else 'qlang2')/('image'+key+'.u8')).read_bytes()
    if sha(raw)!=ref['image']:raise ValueError('unbound field')
    return np.frombuffer(raw,'u1').reshape((30,2048,28) if key=='05' else (38,2560,28))

def normal(s):
    need(type(s) is str and 0<len(s)<=1600)
    s=unicodedata.normalize('NFKC',s).lower().replace('’',"'")
    s=re.sub(r'(?<=\d),(?=\d{3}(?!\d))','',s)
    s=re.sub(r'\s+',' ',s).strip()
    need(not re.search(r'\d\s*[-–~至]\s*\d|(?<!\w)[-−]\d|(?<!\d)\.\d',s),'unclear_number')
    en='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
    s=re.sub(r'\b(?:'+'|'.join(en)+r')\b',lambda m:str(en.index(m.group())),s)
    # No guess on multi-word cardinals or nominal dates.
    need(not re.search(r'\b(thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|dozen)\b|\d年|\d+:\d\d|\d\s?万',s),'unsupported_number')
    return s

@dataclass(frozen=True)
class Term:
    value:str
    axis:str
    scale:str
    marker:str
    start:int
    stop:int
    lead:str
    tail:str
    prior:tuple
    post:tuple
    role:str
    pct:bool

class Field:
    def __init__(self,decoded,mode='primary'):
        self.mode=mode
        data=decoded[29,811:2048].ravel()
        self.fingerprint=sha(data.tobytes())
        raw=np.packbits(data[:-7168],bitorder='little').tobytes()
        n=int.from_bytes(raw[:2],'little')
        text=zlib.decompress(raw[2:2+n]).decode()
        extra=int.from_bytes(raw[2+n:4+n],'little')
        if extra:text+='\n'+zlib.decompress(raw[4+n:4+n+extra]).decode()
        assert not any(raw[4+n+extra:])
        self.weights=tuple(int(v) for v in data[-7168:].reshape(-1,14)@(1<<np.arange(14)))
        assert len(self.weights)==512 and all(((v>>3)&511)==i for i,v in enumerate(self.weights))
        self.lex={}
        for line in text.splitlines():
            tag,*forms=line.split('|')
            for f in forms:
                if f in self.lex:raise ValueError('ambiguous lexical row '+f)
                self.lex[f]=tag
        self.unit={f:UNIT.match(t).groups() for f,t in self.lex.items() if UNIT.match(t)}
        def compile_words(entries):
            def pattern(f):
                return (r'(?<![a-z])' if 'a'<=f[0]<='z' else '')+re.escape(f)+(r'(?![a-z])' if 'a'<=f[-1]<='z' else '')
            return re.compile('|'.join(pattern(f) for f in sorted(entries,key=len,reverse=True)))
        self.words=compile_words(self.lex)
        self.units=compile_words(self.unit)
        self.used=set()
    def change(self,role,axis,space,total,comp,first):
        k=ROLES.index(role)+16*int(axis=='C')+32*bool(space)+64*bool(total)+128*bool(comp)+256*bool(first)
        self.used.add(k)
        return self.weights[k]&7
    def cues(self,s):
        if self.mode=='no_relations':return ()
        return tuple(self.lex[m[0]] for m in self.words.finditer(s) if m[0] not in self.unit)
    def scale(self,x):return '1' if self.mode=='no_scale' else x
    def parse(self,text):
        s=normal(text)
        matches=list(NUM.finditer(s))
        need(1<=len(matches)<=10,'count')
        asks=[m.start() for m in self.words.finditer(s) if self.lex[m[0]]=='ASK']
        need(asks or s.endswith(('?','？')),'no_question')
        start=max([m.end() for m in re.finditer(r'(?<!\d)\.|\.(?!\d)|[。!?！？;；]',s[:asks[-1] if asks else -1])],default=0)
        if not asks and start<=matches[-1].start():start=matches[-1].end()
        if asks and start<=matches[-1].start() and asks[-1]>matches[-1].end():
            start=max([m.end() for m in CUT.finditer(s[:asks[-1]]) if m.end()>matches[-1].end()]+[matches[-1].end()])
        query=s[start:]
        if asks and 0<asks[-1]-start<100 and re.search(r'\d',query[:asks[-1]-start]):
            query=s[asks[-1]:]
        tags=self.cues(s);q=self.cues(query)
        terms=[]
        for i,m in enumerate(matches):
            l=s[matches[i-1].end() if i else 0:m.start()]
            r=s[m.end():matches[i+1].start() if i+1<len(matches) else len(s)]
            left=CUT.split(l)[-1].strip()
            right=CUT.split(r)[0].strip()
            u=self.units.match(right)
            axis,factor=self.unit[u[0]] if u else ('N','1')
            if l.rstrip().endswith(('$','¥','￥')):axis,factor='C','1'
            pct=right.startswith(('%','percent'))
            if pct:axis,factor='R','1/100'
            pre=self.cues(left)
            post=self.cues(right)
            role=next((c for c in reversed(pre) if c in ROLES),'UNK')
            if role in ('HAVE','UNK','END','TOTAL'):
                if 'LEFT' in post:role='LEFT'
                elif 'USED' in post:role='USED'
                elif 'FREE' in post:role='FREE'
                elif 'PLUS' in post:role='PLUS'
                elif 'MINUS' in post:role='MINUS'
                elif role=="UNK" and post and post[-1] in ("IN","OUT","SELL","BUY"):role=post[-1]
            marker=(u[0] if u else '')
            terms.append(Term(m[0],axis,self.scale(factor),marker,m.start(),m.end(),left,right,pre,post,role,pct))
        return s,terms,tags,query,q
