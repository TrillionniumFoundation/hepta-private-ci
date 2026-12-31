"""Canonical GPT-2 BPE on intact UTF-8, byte atoms for unfinished terminal code points."""
import json,hashlib,unicodedata,sys
from pathlib import Path
from functools import lru_cache
STREAMS=('c','xml','standard','prose','switch')
SIZES=(2048,4096,6144,8192)
def must(ok,why):
    if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def record(path,obj):
    b=(json.dumps(obj,sort_keys=True,indent=1)+'\n').encode()
    if path.exists():must(path.read_bytes()==b,'previous data '+path.name)
    else:
        with path.open('xb') as f:f.write(b)
def byte_alphabet():
    v=list(range(33,127))+list(range(161,173))+list(range(174,256))
    d={i:chr(i) for i in v}
    for i,b in enumerate(k for k in range(256) if k not in v):
        d[b]=chr(256+i)
    return d
def cls(c):
    if c.isspace():return 'W'
    k=unicodedata.category(c)[0]
    return k if k in ('L','N') else 'P'
def groups(s):
    i=0
    while i<len(s):
        start=i
        suffix=next((x for x in ("'s","'t","'re","'ve","'m","'ll","'d") if s.startswith(x,i)),None)
        if suffix:i+=len(suffix)
        else:
            if s[i]==' ' and i+1<len(s) and cls(s[i+1])!='W':i+=1
            k=cls(s[i])
            while i<len(s) and cls(s[i])==k:i+=1
            if k=='W' and i<len(s) and i-start>1:i-=1
        yield s[start:i]

class Encoder:
    def __init__(self,d):
        table=(d/'vocab.json').read_bytes()
        data=(d/'merges.txt').read_bytes()
        must(sha(table)=='196139668be63f3b5d6574427317ae82f612a97c5d1cdaf36ed2256dbf636783','vocabulary')
        must(sha(data)=='1ce1664773c50f3e0cc8842619a93edc4624525b728b188a9e0be33b7726adc5','merges')
        self.ids=json.loads(table)
        self.names={v:k for k,v in self.ids.items()}
        self.byte=byte_alphabet()
        self.back={v:k for k,v in self.byte.items()}
        self.order={tuple(pair.split()):i for i,pair in enumerate(data.decode().splitlines()[1:])}
        must(len(self.order)==50000 and sorted(self.names)==list(range(50257)),'BPE sizes')
    @lru_cache(50000)
    def word(self,raw):
        parts=[self.byte[b] for b in raw]
        while len(parts)>1:
            k=min(zip(parts,parts[1:]),key=lambda p:self.order.get(p,50000))
            if k not in self.order:break
            j=0;merged=[]
            while j<len(parts):
                if j+1<len(parts) and (parts[j],parts[j+1])==k:
                    merged.append(parts[j]+parts[j+1]);j+=2
                else:
                    merged.append(parts[j]);j+=1
            parts=merged
        return tuple(self.ids[word] for word in parts)
    def decode(self,ids):
        return bytes(self.back[c] for t in ids for c in self.names[t])
    def encode(self,raw):
        try:
            s=raw.decode('utf8')
            tail=b''
        except UnicodeDecodeError as e:
            must(e.end==len(raw) and e.reason=='unexpected end of data','interior unicode')
            s=raw[:e.start].decode('utf8')
            tail=raw[e.start:]
        ids=[v for word in groups(s) for v in self.word(word.encode('utf8'))]
        ids.extend(self.ids[self.byte[b]] for b in tail)
        must(self.decode(ids)==raw,'round trip')
        return ids,s,tail

def inspect(d,streams,reference,output):
    import struct
    sys.path.insert(0,str(d/'tok'))
    import tokenizers
    from tokenizers import ByteLevelBPETokenizer
    must(tokenizers.__version__=='0.21.4','oracle')
    other=ByteLevelBPETokenizer(str(d/'vocab.json'),str(d/'merges.txt'))
    enc=Encoder(d)
    pin=reference.read_bytes()
    must(sha(pin)=='cd94b35685b4894dd46eafe071296c48d12726b985c0f8561a85eb33f6527d92','reference')
    hepta=json.loads(pin)
    values={}
    for tag in STREAMS:
        raw=(streams/(tag+'.bytes')).read_bytes()
        must(len(raw)==8192,'data')
        for n in SIZES:
            b=raw[:n]
            want=hepta['streams'][tag]['prefixes'][str(n)]
            must(sha(b)==want,'prefix mismatch')
            ids,s,tail=enc.encode(b)
            alt=other.encode(s).ids+[other.token_to_id(enc.byte[k]) for k in tail]
            must(alt==ids and enc.decode(alt)==b,'BPE disagreement')
            values[tag+str(n)]=dict(n=n,sha=want,tokens=len(ids),trailing=len(tail),
                                    ids=sha(struct.pack('<'+'I'*len(ids),*ids)))
            print(tag,n,len(ids),len(tail),flush=True)
    record(output,values)
if __name__=='__main__':inspect(*map(Path,sys.argv[1:]))
