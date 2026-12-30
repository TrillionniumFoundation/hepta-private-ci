"""Portable local test. No ADB or D8 is needed."""
import base64, hashlib, json, random, shutil, struct, subprocess, sys, tempfile
from pathlib import Path
from collections import Counter
BASE=Path(__file__).resolve().parent
SRC=BASE.parent/'table_bridge'
sys.path.insert(0,str(SRC))
import wire

def need(v):
    if not v: raise ValueError('client disagreement')

def h(b):
    return hashlib.sha256(b).hexdigest()

def answer(data):
    d=dict(authority='DENY_ALL',external_actions=0,ok=False)
    try:
        rows,tasks=wire.parse(data)
    except wire.Invalid:
        return d
    rows_out=[[i,*wire.solve(rows,a,b)] for i,a,b in tasks]
    n=sum(z[1]==0 for z in rows_out)
    return dict(d,ok=True,results=rows_out,accepted=n,replays_rejected=n*2,undo=n*2,passes=2,empty=True)

def cases(body):
    yield body
    r=random.Random(1602)
    ids=list(range(101,109))
    def program(i):
        a,b=r.sample(ids,2)
        op=i%7
        f=r.choice([-1,-1,1,2,3])
        cond=wire.NO_FILTER if f<0 else (f,r.randrange(3),r.randint(*wire.BOUNDS[f]))
        key=r.choice((2,3)) if op in (0,1,6) else -1
        return (op,-1 if op==6 else r.randrange(4),key,*cond,r.randint(1,5) if op<4 else 1,
                a if op>=4 else 0,b if op==6 else 0)
    for t in range(384):
        r.shuffle(ids)
        rows=[(i,r.randint(11,13),r.randint(0,100 if t%2 else 4),r.randint(2000,2099 if t%3 else 2000)) for i in ids]
        tasks=[]
        for j,q in enumerate(r.sample(range(1,10000),16)):
            a=program(t+j)
            z=r.randrange(24)
            b=wire.NONE if z==0 else program(t+j+1) if z==1 else a
            tasks.append((q,wire.NONE if z==2 else a,b))
        yield wire.build(rows,tasks)
    # Duplicate numbers, invalid column domains, late errors and invalid operands.
    yield b''
    yield body[:-1]
    yield body+b'X'
    yield body[:-1]+bytes([body[-1]^1])
    for offset,val in [(0,0),(8,13),(40,9),(44,2),(48,1),(52,90),(56,15),(60,-1),
                       (64,2100),(68,struct.unpack_from('<i',body,52)[0]),(180,0),(256,8321)]:
        b=bytearray(body[:-32])
        struct.pack_into('<i',b,offset,val)
        yield bytes(b)+hashlib.sha256(b).digest()
    for pair in (0,1,14,15):
        for offset in range(19):
            for val in (-(1<<31),(1<<31)-1):
                b=bytearray(body[:-32])
                struct.pack_into('<i',b,180+pair*76+offset*4,val)
                yield bytes(b)+hashlib.sha256(b).digest()

def test():
    body=base64.b64decode((SRC/'PAYLOAD.base64').read_bytes().strip(),validate=True)
    need(h(body)=='07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273')
    data=list(cases(body))
    art=json.loads((BASE/'ART.json').read_bytes())
    build=json.loads((BASE/'BUILD.json').read_bytes())
    need(build['HeptaRows.java'][1]==h((BASE/'HeptaRows.java').read_bytes()))
    need(build['HeptaRows.jar'][1]==art['jar_sha256'] and art['input_sha256']==h(body))
    need(art['removed'] and not art['installed'] and art['negative']==10 and art['valid']==2)
    gold=json.loads((SRC/'EXPECTED.json').read_bytes())
    need(art['result']==answer(body) and gold==art['result']['results'])
    with tempfile.TemporaryDirectory() as dest:
        exe=Path(dest)/'evaluate'
        cc=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-pedantic','-fsanitize=undefined',
            '-fno-sanitize-recover=all','rows.c','-lcrypto','-o',str(exe)]
        subprocess.run(cc,cwd=BASE,check=True)
        javac=['javac'] if shutil.which('javac') else ['java','-m','jdk.compiler/com.sun.tools.javac.Main']
        subprocess.run(javac+['-source','8','-target','8','-Xlint:-options','-g:none','-encoding','US-ASCII',
                        '-d',dest,'HeptaRows.java','Batch.java'],cwd=BASE,check=True)
        java=['java','-cp',dest]
        first=subprocess.check_output(java+['HeptaRows'],input=body,timeout=10)
        need(h(first)==art['stdout_sha256'])
        batch=struct.pack('>i',len(data))+b''.join(struct.pack('>i',len(b))+b for b in data)
        out=subprocess.check_output(java+['Batch'],input=batch,timeout=30).splitlines(keepends=True)
        need(out[0]==first)
        z=Counter()
        s=hashlib.sha256()
        for i,(b,j) in enumerate(zip(data,out,strict=True)):
            a=answer(b)
            need(a['ok']==(i<=384))
            c=subprocess.check_output([exe],input=b,timeout=5)
            need(j==c and json.loads(c)==a)
            s.update(hashlib.sha256(b).digest()+hashlib.sha256(j).digest())
            if a['ok']:
                z['valid']+=1
                z['accepted']+=a['accepted']
                z['undo']+=a['undo']
                z['duplicate_rejected']+=a['replays_rejected']
                for _,k,v in a['results']:
                    z['status_'+str(k)]+=1
                    if not k and not v:z['valid_zero']+=1
            else:z['invalid']+=1
        need(z['valid_zero'] and all(z['status_'+str(k)] for k in range(5)))
        return dict(counts=z,packets=len(data),stream_sha256=s.hexdigest(),fixture_output_sha256=h(first),
                    desktop_artifact_checked=True,external_actions=0,
                    sources={p:h((BASE/p).read_bytes()) for p in ['rows.c','HeptaRows.java','Batch.java','check.py']})

if __name__=='__main__':
    print(json.dumps(test(),indent=1,sort_keys=True))
