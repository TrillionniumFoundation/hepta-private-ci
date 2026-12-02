import pathlib,json,datetime
ROOT=pathlib.Path(__file__).parent

def varint(b,i):
    n=0;s=0
    while True:
        x=b[i];i+=1;n|=(x&127)<<s
        if x<128:return n,i
        s+=7
        if s>70:raise ValueError('overlong varint')

def fields(b):
    i=0;out={}
    while i<len(b):
        tag,i=varint(b,i);f,w=tag>>3,tag&7
        if w==0:v,i=varint(b,i)
        elif w==2:
            n,i=varint(b,i);v=b[i:i+n];i+=n
        elif w==1:v=b[i:i+8];i+=8
        elif w==5:v=b[i:i+4];i+=4
        else:raise ValueError(f'wire {w}')
        out.setdefault(f,[]).append(v)
    if i!=len(b):raise ValueError('length mismatch')
    return out

def one(f,k,d=0):return f.get(k,[d])[0]
def string(f,k):return one(f,k,b'').decode('utf-8')
def duration(b):
    f=fields(b)
    return one(f,1)+one(f,2)/1e9

def iso(t):return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
b=(ROOT/'execution_log.bin').read_bytes();i=0;spawns=[];entries=0
while i<len(b):
    n,i=varint(b,i);f=fields(b[i:i+n]);i+=n;entries+=1
    if 7 not in f:continue
    s=fields(one(f,7));m=fields(one(s,18,b''));start=duration(one(m,20,b''));wall=duration(one(m,8,b''))
    env={string(fields(e),1):string(fields(e),2) for e in s.get(2,[])}
    spawns.append(dict(label=string(s,7),mnemonic=string(s,8),exit_code=one(s,9),runner=string(s,11),cache=one(s,12),start=start,end=start+wall,wall=wall,start_utc=iso(start),end_utc=iso(start+wall),shard=env.get('TEST_SHARD_INDEX'),total=duration(one(m,1,b''))))
assert i==len(b)
(ROOT/'spawns.json').write_text(json.dumps(spawns,indent=2)+'\n')
target=[s for s in spawns if s['label']=='//codex-rs/cli:cli-sandbox_cloud_config-test']
print(json.dumps(dict(entries=entries,spawns=len(spawns),target=target),indent=2))
for t in target:
    overlap=[s for s in spawns if s['mnemonic']=='TestRunner' and s['start']<t['end'] and s['end']>t['start']]
    print('overlapping tests',len(overlap))
    print(json.dumps(overlap,indent=2))
