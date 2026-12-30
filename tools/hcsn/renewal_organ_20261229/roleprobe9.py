"""Exact five-generation role projection for a single pinned safetensors layout."""
from pathlib import Path
from hashlib import sha256
import json,struct,sys
K,C=375,49
def check(x):
    if not x:raise ValueError('role readout')
def digest(b):return sha256(b).hexdigest()
def read(b):
    check(len(b)==73764 and b[:8]==struct.pack('<Q',256))
    check(json.loads(b[8:264])=={'role':dict(dtype='F32',shape=[C,K],data_offsets=[0,4*K*C])})
    vals=struct.unpack_from('<%df'%(K*C),b,264)
    check(all(v in (0.,1.)for v in vals))
    return [vals[r*K:(r+1)*K]for r in range(C)]
def apply(b,changes,reverse=False):
    buf=bytearray(b)
    seen=set()
    for item in changes:
        i=item['index']
        check(type(i)is int and 0<=i<K*C and i not in seen)
        seen.add(i)
        a=bytes.fromhex(item['expected_hex'])
        c=bytes.fromhex(item['replacement_hex'])
        check((a,c)==(bytes(4),struct.pack('<f',1.)))
        if reverse:a,c=c,a
        start=264+4*i
        check(buf[start:start+4]==a)
        buf[start:start+4]=c
    return bytes(buf)
def trial(p,manifest,save=False):
    spec=json.loads(manifest)
    check(digest(manifest)=='874cf5ad53ef571c57181fa3fd523ff0a87231ce37449c8de4fe6b06f8deaa6e')
    x=p.read_bytes()
    check(digest(x)==spec['parent'])
    edits=spec['changes']
    ids=spec['role_index']
    check(len(edits)==len(ids)==K)
    trace=[]
    generations=[x]
    for n in range(0,K+1,75):
        if n:
            x=apply(x,edits[n-75:n])
            if save:
                f=p.parent/('child_%03d.safetensors'%n)
                with f.open('xb')as w:w.write(x)
                check(f.read_bytes()==x)
                x=f.read_bytes()
            generations.append(x)
        w=read(x)
        # All basis vectors, mixed binary gates and signed integer inputs.
        for j in range(K):
            check([r for r in range(C)if w[r][j]]==([ids[j]]if j<n else []))
        totals=[]
        for key in range(17):
            signal=[1 if not key else (7*key+3*j+key*j)%35-17 for j in range(K)]
            y=[sum(a*b for a,b in zip(row,signal))for row in w]
            z=[0]*C
            for j in range(n):z[ids[j]]+=signal[j]
            check(y==z)
            totals.extend(z)
        trace.append(dict(n=n,sha256=digest(x),mixtures=digest(struct.pack('<%di'%len(totals),*totals))))
    check(digest(x)==spec['child'])
    rejects=0
    for a in (edits[:1], [edits[0]]*2, [dict(edits[1],index=C*K)]):
        try:apply(x if len(a)==1 else generations[0],a)
        except ValueError:rejects+=1
    check(rejects==3)
    for k in range(4,-1,-1):
        x=apply(x,edits[75*k:75*(k+1)],True)
        check(x==generations[k])
    check(x==p.read_bytes())
    return dict(trace=trace,rollback=5,columns=K,outputs=C,basis=6*K,mixtures=6*17,
         parent=digest(x),child=spec['child'],rejects=rejects,sha=digest(manifest),gpu=False)
if __name__=='__main__':
    print(json.dumps(trial(Path(sys.argv[1]),Path(sys.argv[2]).read_bytes(),True),sort_keys=True,indent=1))
