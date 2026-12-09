"""Real public tool operation contracts and two independent numerical/structural credit rules."""
import decimal,hashlib,itertools,json,re,zlib
from pathlib import Path
VOC={'git':('Read committed contents','Report object type','Report object size','Identify the blob','List the tree entry'),
     'zip':('Read member contents','Report member size','Report member CRC32','List archive members','Read the archive comment'),
     'decimal':('Round toward positive infinity','Round toward negative infinity','Round ties away from zero','Round ties to nearest even','Round toward zero')}
OPS={'zip':('read','file-size','CRC','namelist','comment'),'decimal':('ROUND_CEILING','ROUND_FLOOR','ROUND_HALF_UP','ROUND_HALF_EVEN','ROUND_DOWN')}
def dump(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def write(path,obj):
    b=dump(obj)
    with path.open('xb') as f:f.write(b);f.flush();__import__('os').fsync(f.fileno())
    assert path.read_bytes()==b
    return digest(b)
def read(path,sha=None):
    b=path.read_bytes()
    if sha is not None:assert digest(b)==sha
    return json.loads(b)
def label(f,s):
    ids=[i for i,t in enumerate(VOC[f]) if s.startswith(t+' for ')]
    assert len(ids)==1
    return ids[0]
def call(f,m,j):
    if f=='git':
        name=m['name'];v='HEAD:'+name
        return ['git',*(('show',v),('cat-file','-t',v),('cat-file','-s',v),('rev-parse',v),('ls-tree','--name-only','HEAD',name))[j]]
    return [f,OPS[f][j],m['values'] if f=='decimal' else m['name']]
def int_round(vals):
    def out(h,j):
        s,t=divmod(h,100)
        return (s+(t>0),s,s+int(t>50 or t==50 and h>=0),s+int(t>50 or t==50 and s%2!=0),s+(h<0 and t!=0))[j]
    return [','.join(str(out(int(v.replace('.','')),j)) for v in vals) for j in range(5)]
def perms(f,m,words):
    result=[];rounds=int_round(m['values']) if f=='decimal' else []
    for p in itertools.permutations(sorted(words)):
        a,b,c,d,e=(words[k] for k in p);v=a.encode()
        if f=='git':valid=b=='blob' and c==str(len(v)) and d==hashlib.sha1(b'blob %d\0'%len(v)+v).hexdigest() and e==m['name']
        elif f=='zip':valid=b==str(len(v)) and c==format(zlib.crc32(v)&0xffffffff,'08x') and len(d.splitlines())==2 and m['name'] in d.splitlines()
        else:valid=[a,b,c,d,e]==rounds
        if valid:result.append(list(p))
    return result
def direct(f,m,words):
    out=[]
    if f=='decimal':
        refs=[','.join(str(int(decimal.Decimal(v).quantize(decimal.Decimal('1'),rounding=getattr(decimal,j)))) for v in m['values']) for j in OPS[f]]
        return [list(p) for p in itertools.product(*[[a for a,s in words.items() if s==v] for v in refs]) if len(set(p))==5]
    numbers=[a for a,s in words.items() if s.isdecimal()]
    if f=='git':
        labels=[a for a,s in words.items() if s=='blob'];names=[a for a,s in words.items() if s==m['name']]
        hashes=[a for a,s in words.items() if re.fullmatch('[0-9a-f]{40}',s)]
        for size,typ,name,oid in itertools.product(numbers,labels,names,hashes):
            rest=set(words)-{size,typ,name,oid}
            if len(rest)==1:
                rawalias,=rest;raw=words[rawalias].encode()
                if len(raw)==int(words[size]) and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==words[oid]:out.append([rawalias,typ,size,oid,name])
    else:
        crcs=[a for a,s in words.items() if re.fullmatch('[0-9a-f]{8}',s)]
        names=[a for a,s in words.items() if s.count('\n')==1 and m['name'] in s.split('\n')]
        for size,crc,n in itertools.product(numbers,crcs,names):
            rest=set(words)-{size,crc,n}
            if len(rest)!=2:continue
            for k in rest:
                raw=words[k].encode()
                if len(raw)==int(words[size]) and zlib.crc32(raw)&0xffffffff==int(words[crc],16):
                    note,=rest-{k};out.append([k,size,crc,n,note])
    return out
