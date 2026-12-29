"""Independent checks for the collected historical routing profile."""
import hashlib,json,runpy,struct,itertools
from pathlib import Path
D=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(test,why):
    if not test:raise ValueError(why)
def read(f):
    return json.loads((D/f).read_bytes())
def sources():
    src=D/'residence127.py'
    result=D/'collected127.json'
    exp=read('residence.json')
    rec=read('receipt.json')
    need(sha(src.read_bytes())=='0dc544dfe0f362be85849bb5f04e99f30940c75b9c7b2a13bdb95b1af8df5bda','source')
    need(sha(result.read_bytes())=='df7f35add071c988d047c443dec59896ea3b08268b117593461df0e5e3339173','frozen report')
    need('REMOTE_TERMINAL' in exp['output'] and 'NO_READY_ACCOUNT' in exp['output'],'providers')
    need('COLLECTED succeeded' in rec['output'] and sha(src.read_bytes()) in rec['output'] and sha(result.read_bytes())in rec['output'],'receipt')
    need(rec['exit']==exp['exit']==0,'wrappers')
    f=runpy.run_path(str(src))
    raw=f['raw']
    W=[raw[:1542],raw[1542:3084],f['load']()]
    X=[struct.unpack('257b',raw[k:k+257])for k in range(3084,len(raw),257)]
    return read(result.name),X,W
def matrix_parts(w,layout,cuts):
    raw=[v+32768 for v in struct.unpack('<771h',w)]
    header=struct.pack('<4sBBH',b'I16S',layout,len(cuts),257)+bytes.fromhex(sha(w))
    prev=0;pieces=[]
    for end in cuts:
        n=end-prev
        start=16-end
        value=sum(((t>>start)%(1<<n))<<(i*n)for i,t in enumerate(raw))
        block=value.to_bytes((771*n+7)//8,'little')
        header+=struct.pack('<BH',n,len(block))+bytes.fromhex(sha(block))
        pieces.append(block);prev=end
    return [header]+pieces
def recompute(w,layout,xs):
    raw=struct.unpack('<771h',w)
    rows=[raw[c::3]if layout else raw[c*257:c*257+257] for c in range(3)]
    depth=[0]*len(xs)
    expected=[]
    for i,x in enumerate(xs):
        logits=[sum(t*u for t,u in zip(row,x)) for row in rows]
        expected.append(logits.index(max(logits)))
    for k in range(16,0,-1):
        factor=2**(16-k)
        lower=[[v//factor*factor for v in row]for row in rows]
        for i,x in enumerate(xs):
            left=(factor-1)*sum(t for t in x if t<0)
            right=(factor-1)*sum(t for t in x if t>0)
            low_scores=[sum(t*u for t,u in zip(row,x))+left for row in lower]
            c=expected[i]
            if all(low_scores[c]>=low_scores[j]+right-left+(j<c)for j in range(3)if j!=c):
                need(k==16 or depth[i]==k+1,'nested intervals')
                depth[i]=k
    need(all(depth),'complete at 16')
    return depth,sha(bytes(expected))
