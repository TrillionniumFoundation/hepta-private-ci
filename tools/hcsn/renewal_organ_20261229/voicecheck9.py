"""Recompute Hepta projection and verify exact relation-file, source and outcome identities."""
from pathlib import Path
from hashlib import sha256
import sys,json,struct,subprocess
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import hepta_q24 as abi
from roleprobe9 import trial,check,read,digest
from linear9 import build
W=973
Q=1<<24
SEAL='2fa08fa2525108b7156f60bf99135f5349e5b13f08d4de0661f42d9c05755f7b'
NAME='modality:voice-context'
def verify(trace,binary,out,seal_path):
    seal=seal_path.read_bytes()
    check(digest(seal)==SEAL)
    files=json.loads(seal)['files']
    spec=(HERE/'weights/role_linear.json').read_bytes()
    guard=HERE/'weights/film_fifth_guard.json'
    b,child,edits,tags=build(guard)
    check(edits==json.loads(spec)['changes'])
    out.mkdir(mode=0o700)
    path=out/'parent.safetensors'
    with path.open('xb')as p:p.write(b)
    proof=trial(path,spec,True)
    with np.load(trace,allow_pickle=False)as z:
        old=z['prior'].tolist()
        check(tags==z['tags'].tolist() and len(old)==598)
        names=[k.decode('ascii') for k in z['labels']]
        queries=[z['g%d_role'%k].astype('<u2') for k in range(6)]
    check(len(set(names))==49)
    raw=[]
    for i,ids in enumerate(queries):
        t=path if not i else out/('child_%03d.safetensors'%(75*i))
        w=np.zeros((49,W),dtype='u1')
        w[old,np.arange(598)]=1
        w[:,598:]=np.asarray(read(t.read_bytes()),dtype='u1')
        check(ids.shape==(768,)and ids.max()<598+75*i)
        raw.extend([w.tobytes(),ids.tobytes()])
    data=b''.join(raw)
    result=subprocess.run([str(binary.resolve())],input=data,capture_output=True,timeout=180)
    if result.returncode:raise ValueError(result.stderr[-1000:])
    lines=iter(result.stdout.decode('ascii').splitlines())
    checks=[]
    cache={}
    manifests=[]
    controls=rows=0
    def vector(v):return struct.pack('>Q%dq'%len(v),len(v),*v)
    def source(k):
        if k not in cache:
            x=[0]*W
            x[k]=Q
            cache[k]=sha256(b'hepta.neuron.multimodal.source.v1'+struct.pack('>QQ',1,len(NAME))+
                NAME.encode()+vector(x)).digest()
        return cache[k]
    for i,ids in enumerate(queries):
        n=598+i*75
        arm='self%d'%i if i else 'parent'
        chunks=[]
        for _ in range(4 if i else 0):
            h,r,c,d=next(lines).split()
            check(all(len(bytes.fromhex(z))==32 for z in (h,r,c)))
            chunks.append(dict(head=h,request=r,candidate=c,delta_l2=float(d)))
        if chunks:check(abs(sum(t['delta_l2']**2 for t in chunks)-75)<1e-10)
        manifest=next(lines)
        w=tuple(Q*b for b in raw[2*i])
        entries=[abi.Projector(NAME,W,w,(0,)*49)]
        physical=abi.project(i+1,entries,[(NAME,[Q]+[0]*(W-1))])
        check(manifest==physical['modality_manifest_digest']and manifest not in manifests)
        manifests.append(manifest)
        events=list(range(W))+ids.tolist()
        output=[]
        for j,k in enumerate(events):
            role,sd,rd=next(lines).split()
            a=int(role)
            check(a==((old+tags)[k]if k<n else 49))
            v=[0]*50
            if a<49:v[a]=Q
            expected=digest(b'hepta.neuron.multimodal.stem.v1'+struct.pack('>Q',i+1)+
                    source(k)+bytes.fromhex(manifest)+bytes(8)+vector(v))
            check(source(k).hex()==sd and rd==expected)
            if j==0:check(rd==physical['stem_digest'])
            if j>=W:output.append(names[a])
            rows+=1
        rel=digest(b''.join((json.dumps(t)+'\n').encode('ascii')for t in output))
        check(rel==files[arm]['relations']['sha256'])
        checks.append(dict(arm=arm,manifest=manifest,relations=rel,old=int((ids<598).sum()),
          new=int((ids>=598).sum()),tiles=chunks))
        controls+=5+len(chunks)
    check(next(lines,None)is None)
    return dict(abi=checks,checks=rows,basis=6*W,queries=6*768,negative=controls,tiles=20,
       input=digest(data),output=digest(result.stdout),source=digest(Path(__file__).read_bytes()),
       binary=digest(binary.read_bytes()),trace=digest(trace.read_bytes()),gpu=False,proof=proof)
if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
