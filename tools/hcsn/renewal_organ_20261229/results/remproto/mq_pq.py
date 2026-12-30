"""Pinned, deliberately narrow read-only reader. Python standard library only."""
from pathlib import Path
import struct,hashlib,json
HF='b54712d4b464d7e2d4edccd4022f95ddbcb719e7'
ROOT='https://huggingface.co/datasets/henryzhongsc/MQuAKE-Remastered/resolve/'+HF+'/data/'
PINS={
 'CF3k':(1405488,'12c8bc1fe1a5e6b9edc15e2348898a92b4c6b50f6a0693793239af9c0cf9eee0'),
 'CF6334':(3869488,'720352ea9926d805391870f7feb70394b23f2bc7478024ecd7cca600f13096ea'),
 'CF9k':(3842218,'74f5cd123b2b6d4117398d543400e9a6d4c730814b0ea42cbfadbbfc8d309534'),
 'T':(568513,'7ac75092f2241749d520a2f17ee65d00737354ed9931d372cf4c702ba5802e7f')}
def need(x):
    if not x:raise ValueError('pinned data or structural contract mismatch')
def filename(name):
    need(name in PINS)
    return name+'-00000-of-00001.parquet'
class Cursor:
    def __init__(self,data,off=0):
        self.b=data;self.i=off
    def take(self,n):
        need(0<=n<=len(self.b)-self.i)
        self.i+=n;return self.b[self.i-n:self.i]
    def one(self):
        v=self.b[self.i];self.i+=1;return v
    def uv(self):
        r=0
        for i in range(10):
            v=self.one();r|=(v&127)<<(7*i)
            if v<128:return r
        raise ValueError('integer')
    def val(self,t):
        if t<3:return t==1
        if t==3:return self.one()
        if t<=6:
            v=self.uv();return (v>>1)^-(v&1)
        if t==7:return self.take(8)
        if t==8:return self.take(self.uv())
        if t in (9,10):
            v=self.one();n=v>>4
            if n==15:n=self.uv()
            return [self.val(v&15)for _ in range(n)]
        if t==11:
            n=self.uv()
            if not n:return {}
            v=self.one();return {self.val(v>>4):self.val(v&15)for _ in range(n)}
        if t==12:return self.obj()
        raise ValueError('thrift')
    def obj(self):
        r={};key=0
        while True:
            x=self.one()
            if x==0:return r
            key=key+(x>>4)if x>>4 else self.val(4)
            r[key]=self.val(x&15)
def footer(base,name):
    p=Path(base)/filename(name)
    n,want=PINS[name]
    need(p.is_file()and not p.is_symlink()and p.stat().st_size==n)
    data=p.read_bytes();need(hashlib.sha256(data).hexdigest()==want)
    need(data[:4]==data[-4:]==b'PAR1')
    r=Cursor(data,n-8-int.from_bytes(data[-8:-4],'little'))
    f=r.obj();need(r.i==n-8)
    return data,f

def snap(raw):
    c=Cursor(raw)
    size=c.uv();need(size<64_000_000)
    out=bytearray()
    while c.i<len(raw):
        v=c.one();op=v&3;t=v>>2
        if not op:
            n=t+1 if t<60 else int.from_bytes(c.take(t-59),'little')+1
            out.extend(c.take(n))
        else:
            if op==1:dist=((v&224)<<3)+c.one();n=4+(t&7)
            else:dist=int.from_bytes(c.take(2 if op==2 else 4),'little');n=t+1
            need(0<dist<=len(out))
            while n:
                k=min(dist,n);base=len(out)-dist
                out.extend(out[base:base+k]);n-=k
        need(len(out)<=size)
    need(size==len(out));return bytes(out)
def hybrid(c,bits,n):
    out=[];mask=(1<<bits)-1
    while len(out)<n:
        key=c.uv();need(key>=2)
        if key&1:
            for _ in range(key>>1):
                vals=int.from_bytes(c.take(bits),'little')
                for j in range(8):
                    out.append(vals&mask);vals>>=bits
        else:
            x=int.from_bytes(c.take((bits+7)//8),'little')
            out.extend([x]*(key>>1))
    need(len(out)<n+8)
    return out[:n]
def levels(c,bits,n):
    if not bits:return [0]*n
    length=int.from_bytes(c.take(4),'little')
    r=Cursor(c.take(length));v=hybrid(r,bits,n);need(r.i==length)
    return v
def plain(c,kind,n):
    if kind==2:return list(struct.unpack('<'+str(n)+'q',c.take(8*n)))
    need(kind==6)
    return [c.take(int.from_bytes(c.take(4),'little')).decode()for _ in range(n)]
def chunks(data,meta,rep,defn):
    kind=meta[1];need(meta[4]==1)
    offset=min(meta[9],meta.get(11,meta[9]));reader=Cursor(data,offset)
    count=0;dictionary=None
    while count<meta[5]:
        pg=reader.obj();b=snap(reader.take(pg[3]));need(len(b)==pg[2])
        c=Cursor(b)
        if pg[1]==2:
            need(pg[7][2]==0)
            dictionary=plain(c,kind,pg[7][1])
        else:
            need(pg[1]==0)
            h=pg[5];n=h[1]
            need(h[3]==h[4]==3)
            rl=levels(c,len(rep).bit_length(),n);dl=levels(c,defn.bit_length(),n)
            nz=dl.count(defn)
            if h[2]==0:vs=plain(c,kind,nz)
            elif h[2]==8:
                width=c.one();vs=[dictionary[x]for x in hybrid(c,width,nz)]
            else:raise ValueError('encoding')
            it=iter(vs)
            for r,d in zip(rl,dl):
                need(r<=len(rep)and d<=defn)
                yield r,d,(next(it)if d==defn else None)
            count+=n
        need(c.i==len(b))
    need(count==meta[5])
def leafs(schema):
    it=iter(schema)
    def visit(prefix,rep,depth):
        node=next(it);name=node[4].decode()
        path=prefix+(name,)
        depth+=int(node[3]in(1,2))
        if node[3]==2:rep=rep+(depth,)
        if 1 in node:yield path[1:],rep,depth
        for _ in range(node.get(5,0)):yield from visit(path,rep,depth)
    yield from visit((),(),0)
def group(entries,rep):
    values=[]
    for r,d,x in entries:
        if not rep:
            need(r==0);values.append(x);continue
        if r==0:values.append([]if d>=rep[0]-1 else None)
        if d<rep[0]:continue
        if len(rep)==1:values[-1].append(x);continue
        need(len(rep)==2)
        if r<=1:values[-1].append([]if d>=rep[1]-1 else None)
        if d>=rep[1]:values[-1][-1].append(x)
    return values
def columns(base,name,include=None):
    data,f=footer(base,name)
    need(len(f[4])==1)
    for (path,rep,depth),item in zip(leafs(f[2]),f[4][0][1],strict=True):
        m=item[3];need(tuple(s.decode()for s in m[3])==path)
        if include is not None and path[0]not in include:continue
        vals=group(chunks(data,m,rep,depth),rep)
        need(len(vals)==f[3])
        yield tuple(q for q in path if q not in ('list','element')),vals
def read(base,name,include=None):
    count=footer(base,name)[1][3]
    rows=[{}for _ in range(count)]
    for path,vs in columns(base,name,include):
        k=path[0]
        for z,v in zip(rows,vs):
            if len(path)==1:z[k]=v
            elif k=='split':z.setdefault(k,{})[path[1]]=v
            elif v is None:
                if k not in z:z[k]=None
                need(z[k]is None)
            else:
                if k not in z:z[k]=[{}for _ in v]
                for item,q in zip(z[k],v,strict=True):item[path[1]]=q
    return rows
