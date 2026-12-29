"""One local sender/receiver experiment. Dispatch receiver via -ISB in a new interpreter."""
from pathlib import Path
import hashlib,json,runpy,struct,subprocess,sys
HERE=Path(__file__).resolve()
def need(x):
    if not x:raise ValueError('transport')
def h(b):return hashlib.sha256(b).digest()
def parts(b,n):return [b[k:k+n]for k in range(0,len(b),n)]
def readexact(stream,n):
    raw=stream.read(n);need(len(raw)==n);return raw

def receive(f):
    c=runpy.run_path(str(HERE.with_name('codec497.py')))
    pins=json.loads(Path('expect.json').read_bytes())
    header=readexact(f,39)
    magic,dest,nb,n=struct.unpack('>4s32sBH',header)
    need(magic==b'P526'and dest.hex()==pins['target']and 0<=nb<=4 and n==25)
    roots=[readexact(f,32).hex()for _ in range(nb)]
    need(len(set(roots))==nb and set(roots)<=set(pins['old']))
    directory=[struct.unpack('>BH32s',readexact(f,35))for _ in range(n)]
    data=[]
    used=set()
    for i,(code,length,digest) in enumerate(directory):
        need(0<length<=4096 and code<3+nb*2)
        body=readexact(f,length)
        need(h(body)==digest)
        size=min(4096,100352-4096*i)
        if code<3:
            a=bytes(size);mode=code
        else:
            version=roots[(code-3)//2]
            used.add(version)
            unit=pins['unit']
            j=(4096*i)//unit
            block=Path(version+'-'+str(j)).read_bytes()
            need(h(block).hex()==pins['old'][version][str(j)])
            offset=(4096*i)%unit
            a=block[offset:offset+size]
            need(len(a)==size)
            mode=3+(code-3)%2
        x=c['decode'](a,mode,body)
        need(len(x)==size)
        data.append(x)
    need(not f.read(1)and used==set(roots))
    val=b''.join(data)
    need(h(val)==dest)
    chunks=parts(val,16384)
    need([h(chunk).hex()for chunk in chunks]==pins['chunks'])
    for k,chunk in enumerate(chunks):
        with Path('received'+str(k)).open('xb')as out:out.write(chunk)
    print(json.dumps(dict(target=dest.hex(),refs=nb,chunks=len(chunks),bytes=len(val))))

def prepare(bank,target,codec):
    options=[]
    for i,x in enumerate(parts(target,4096)):
        candidates=[]
        for j,old in enumerate(bank):
            a=old[4096*i:4096*(i+1)]
            choices=codec['variants'](a,x)
            if not j:
                k=min(range(3),key=lambda p:len(choices[p]))
                candidates.append((0,k,choices[k]))
            k=min(range(5),key=lambda p:len(choices[p]))
            if k>=3:candidates.append((j+1,k,choices[k]))
        options.append(candidates)
    return options

def dispatch(bank,target,options,profile,unit,d):
    policy=runpy.run_path(str(HERE.with_name('choose525.py')))
    def visible(k):
        return {'cold':0,'full':15,'striped':1<<(k%4),
                'three_recent_partial':14&~(1<<(1+k%3))}[profile]
    digests=[h(b)for b in bank]
    need(len(bank)==len(set(digests))==1 and all(len(b)==100352 for b in bank))
    cached={}
    staged=0
    for j,a in enumerate(bank):
        key=digests[j].hex()
        for k,block in enumerate(parts(a,unit)):
            if visible(k)>>j&1:
                (d/(key+'-'+str(k))).write_bytes(block)
                cached.setdefault(key,{})[str(k)]=h(block).hex()
                staged+=len(block)
    descriptor=dict(old=cached,target=h(target).hex(),unit=unit,chunks=[h(t).hex()for t in parts(target,16384)])
    (d/'expect.json').write_text(json.dumps(descriptor,sort_keys=True))
    rows=[]
    for i,opts in enumerate(options):
        row=[]
        for j,k,x in opts:
            bit=0 if not j else 1<<(j-1)
            if bit&~visible((i*4096)//unit)==0:row.append((len(x),bit))
        rows.append(row)
    cost,count,path,payload,mask=policy['optimize'](rows,32)
    need(cost==policy['enumerate_subsets'](rows,32))
    single=min(policy['optimize']([[(s,b)for s,b in r if b in(0,1<<j)]for r in rows],32)[0]for j in range(4))
    refs=sorted(set(path)-{0})
    need(len(refs)==count)
    header=struct.pack('>4s32sBH',b'P526',h(target),len(refs),len(path))+b''.join(digests[r-1]for r in refs)
    entries=[];bodies=[]
    for j,opts in zip(path,options,strict=True):
        _,k,x=next(o for o in opts if o[0]==j)
        code=k if not j else k+2*refs.index(j)
        entries.append(struct.pack('>BH32s',code,len(x),h(x)))
        bodies.append(x)
    wire=header+b''.join(entries)+b''.join(bodies)
    base=39+35*len(path)
    need(len(wire)==base+cost and cost==payload+count*32)
    p=subprocess.run([sys.executable,'-ISB',str(HERE)],input=wire,capture_output=True,timeout=30,cwd=d,check=True)
    event=json.loads(p.stdout)
    restored=b''.join((d/('received'+str(k))).read_bytes()for k in range(7))
    need(restored==target and event==dict(target=h(target).hex(),refs=count,chunks=7,bytes=100352))
    return dict(cache=profile,unit=unit,old_bytes=staged,mask=mask,encoded=len(wire),directory=base+32*count,
                body=payload,assignment=''.join(map(str,path)),single=single+base,wire=h(wire).hex(),event=event)
if __name__=='__main__':receive(sys.stdin.buffer)
