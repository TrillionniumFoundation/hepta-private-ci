# Numeric reference. Public integer weights and 271 historical public vectors, without labels.
from pathlib import Path
from hashlib import sha256
import struct,os,base64,zlib,json
def need(v):
    if not v: raise ValueError("fixed public input")
def digest(data):return sha256(data).hexdigest()
def load():
    m=zlib.decompress(base64.b64decode(b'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',validate=True))
    need(len(m)==1542 and digest(m)=='72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe')
    return m
raw=zlib.decompress(base64.b64decode(b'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'))
need(len(raw)==72731 and digest(raw)=="5534ef21d7c0f4bffdf64286d15415480b8fd81ce28436d9c207652fe54d2e63")
def wire(item):
    return json.dumps(item,sort_keys=True,separators=(",",":")).encode()+b"\n"
def inputs():
    v=[struct.unpack_from("<257b",raw,3084+257*i) for i in range(271)]
    need(all(x[-1]==8 and min(x)>=-8 and max(x)<=8 for x in v))
    return v
def evaluation():
    cases=inputs()
    sets=[]
    for j,w in enumerate([raw[:1542],raw[1542:3084],load()]):
        W=struct.unpack("<771h",w)
        logits=[]
        for x in cases:
            vals=[sum(a*b for a,b in zip(x,W[c::3] if j else W[257*c:257*c+257])) for c in range(3)]
            logits.append(vals)
        labels=bytes(y.index(max(y))for y in logits)
        sets.append(dict(matrix=digest(w),scores=digest(wire(logits)),choice=digest(labels),ties=sum(y.count(max(y))>1 for y in logits)))
    return dict(schema='public-window-route-v1',observations=len(cases),input_sha256=digest(raw),rows=sets,training=False,labels_used=False)
# Exact 16 bit public model. A prefix for the top class, suffix restores every byte.
def pack_part(values,bits):
    need(len(values)==771 and 0<bits<=16 and all(0<=v<1<<bits for v in values))
    x=0
    for v in reversed(values):x=x<<bits|v
    return x.to_bytes((bits*771+7)//8,'little')
def unpack_part(payload,bits):
    need(0<bits<=16 and len(payload)==(bits*771+7)//8)
    x=int.from_bytes(payload,'little')
    need(x.bit_length()<=bits*771)
    return [(x>>(j*bits))&((1<<bits)-1)for j in range(771)]
def split(m,k):
    need(0<k<16)
    v=[t+32768 for t in struct.unpack('<771h',m)]
    return pack_part([n>>(16-k)for n in v],k),pack_part([n%2**(16-k)for n in v],16-k)
def recover(hi,lo,k):
    a,b=unpack_part(hi,k),unpack_part(lo,16-k)
    return struct.pack('<771h',*((x<<(16-k))+y-32768 for x,y in zip(a,b)))
def early(hi,k,layout,cases):
    scale=1<<(16-k)
    a=[scale*t-32768 for t in unpack_part(hi,k)]
    cols=[a[c::3]if layout else a[c*257:c*257+257]for c in range(3)]
    picks=[]
    for x in cases:
        scores=[sum(v*t for v,t in zip(x,col)) for col in cols]
        c=scores.index(max(scores))
        margin=(scale-1)*sum(map(abs,x))
        certain=all((scores[c]-margin,-c)>(scores[d],-d) for d in range(3)if c!=d)
        picks.append(c if certain else 255)
    return bytes(picks)
# Compare chronologically ordered, disjoint residence windows without dropping
# the incomplete last group. Choose a schedule on version 1, reuse on version 2.
from itertools import combinations
def depths(m,layout,cases,ref):
    vals=struct.unpack('<771h',m)
    cols=[vals[c::3] if layout else vals[257*c:257*c+257]for c in range(3)]
    labels=bytes(max(range(3),key=lambda c:sum(x*t for x,t in zip(cols[c],row)))for row in cases)
    need(digest(labels)==ref['choice'])
    first=[16]*len(cases)
    for k in range(1,16):
        h,l=split(m,k)
        need(recover(h,l,k)==m)
        pred=early(h,k,layout,cases)
        for i,p in enumerate(pred):
            if p==255:need(first[i]==16)
            else:
                need(p==labels[i])
                first[i]=min(first[i],k)
    return first
def cuts():
    yield (16,)
    for n in [1,2,3]:
        for c in combinations(range(1,16),n):yield c+(16,)
def manifest(m,layout,parts,bits):
    head=struct.pack('<4sBBH',b'I16S',layout,len(parts),257)+sha256(m).digest()
    return head+b''.join(struct.pack('<BH',k,len(part))+sha256(part).digest()for k,part in zip(bits,parts))
def pieces(m,layout,cuts):
    weights=[n+32768 for n in struct.unpack('<771h',m)]
    last=0;parts=[];widths=[];recreated=[0]*771
    for k in cuts:
        b=k-last;last=k
        v=[n>>(16-k)&((1<<b)-1)for n in weights]
        p=pack_part(v,b);parts.append(p)
        widths.append(b)
        recreated=[(x<<b)+y for x,y in zip(recreated,unpack_part(p,b))]
    need(last==16 and recreated==weights)
    head=manifest(m,layout,parts,widths)
    need(len(head)==40+35*len(cuts))
    return head,parts
def totals(L,first,N):
    windows=[max(first[j:j+N]) for j in range(0,len(first),N)]
    if len(L)==1:return (1582*len(windows),len(windows))
    total=(40+40+35*len(L))*len(windows)
    frames=len(windows)
    prev=0
    for k in L:
        count=sum(1 for d in windows if d>prev)
        total+=count*(40+(771*(k-prev)+7)//8);frames+=count;prev=k
    return total,frames
def run():
    choices=list(cuts())
    need(len(choices)==576)
    mats=[raw[:1542],raw[1542:3084],load()]
    cases=inputs()
    scores=evaluation()['rows']
    first=[depths(m,int(i!=0),cases,scores[i])for i,m in enumerate(mats)]
    output=dict(schema='I16S-v1',training=False,historical=True,production=False,labels=False,
        observations=len(cases),public=digest(raw),depths=first,candidates=len(choices),models=[digest(m)for m in mats],windows=[])
    # A frame has a 36 byte request and 4 byte length plus payload.
    for N in [1,2,4,8,16,32,64,128,271]:
        best=min((totals(c,first[1],N),c)for c in choices)[1]
        out=dict(width=N,chosen=best,receipts=[])
        for i,(m,f)in enumerate(zip(mats,first)):
            result=dict(direct=totals((16,),f,N),seven=totals((7,16),f,N),
                 selected=totals(best,f,N),oracle=min((totals(c,f,N),c)for c in choices))
            if len(best)>1:
                header,parts=pieces(m,int(i!=0),best)
                result['manifest']=digest(header)
                charge=[]
                for j in range(0,len(f),N):
                    depth=max(f[j:j+N])
                    charge.append(40+len(header)+sum(40+len(p)for p,b in zip(parts,(0,)+best[:-1])if b<depth))
                need(sum(charge)==result['selected'][0])
            out['receipts'].append(result)
        output['windows'].append(out)
    return output
if __name__=='__main__':
    data=wire(run())
    Path('residence127.json').write_bytes(data)
    print(digest(data),len(data))
