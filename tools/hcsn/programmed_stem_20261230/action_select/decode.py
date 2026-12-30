"""Small read-only decoders for gzip prefixes, tf.train.Example and the a11y tree."""
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import json,struct,zlib
from fetch import check,sha,location,HERE,META


def records(path,stats):
    """Yield only complete TFRecord frames. No screenshots passed to clients."""
    z=zlib.decompressobj(zlib.MAX_WBITS+16)
    buf=bytearray()
    with Path(path).open("rb") as f:
        while chunk:=f.read(1<<20):
            buf.extend(z.decompress(chunk))
            check(not z.unused_data and not z.unconsumed_tail,"unexpected gzip layout")
            while len(buf)>=12:
                n=struct.unpack_from("<Q",buf)[0]
                check(0<n<256*(1<<20),"unreasonable record")
                if len(buf)<n+16:
                    break
                stats["complete"]+=1
                yield bytes(buf[12:12+n])
                del buf[:n+16]
    stats["trailing_bytes"]=len(buf)


def var(b,i):
    v=0
    for s in range(0,70,7):
        x=b[i]
        v|=(x&127)<<s
        i+=1
        if x<128:
            return v,i
    raise ValueError("long varint")


def fields(b):
    i=0
    while i<len(b):
        v,i=var(b,i)
        k,t=v>>3,v&7
        check(k>0,"field")
        if t==0:
            a,i=var(b,i)
        elif t in (1,2,5):
            if t==2:
                n,i=var(b,i)
            else:
                n=8 if t==1 else 4
            check(i+n<=len(b),"field length")
            a=b[i:i+n]
            i+=n
        else:
            raise ValueError("wire")
        yield k,a


def many(b,k):
    return [v for n,v in fields(b) if n==k]


def one(b,k):
    v=many(b,k)
    check(len(v)==1,"missing or duplicate field")
    return v[0]


def episode(raw,answers=False):
    feat={}
    use={b"episode_id",b"goal",b"step_instructions",b"accessibility_trees"}
    if answers:
        use.add(b"actions")
    for entry in many(one(memoryview(raw),1),1):
        key=bytes(one(entry,1))
        if key in use:
            check(key not in feat,"duplicate")
            f=one(entry,2)
            if key==b"episode_id":
                packed=one(one(f,3),1)
                if type(packed)==int:
                    number=packed
                else:
                    number,end=var(packed,0)
                    check(end==len(packed),"id")
                feat[key]=number
            else:
                feat[key]=many(one(f,1),1)
    check(set(feat)==use,"missing feature")
    n=len(feat[b"step_instructions"])
    check(len(feat[b"goal"])==1,"one goal")
    check(len(feat[b"accessibility_trees"])==n+1,"tree alignment")
    if answers:
        check(len(feat[b"actions"])==n,"action alignment")
    return feat


def text(v):
    return bytes(v).decode("utf-8")


def observation(ep,i):
    return text(ep[b"goal"][0]),text(ep[b"step_instructions"][i]),ep[b"accessibility_trees"][i]


def coord(v):
    x=v&0xffffffff
    return x-(1<<32) if x>=1<<31 else x


def rect(b):
    d=dict(fields(b))
    return tuple(coord(d.get(i,0)) for i in (1,2,3,4))


def size(b):
    return max(0,b[2]-b[0])*max(0,b[3]-b[1])


def clip(a,b):
    return max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])


def center(b):
    return (b[0]+b[2]-1)//2,(b[1]+b[3]-1)//2


def inside(b,p):
    return b[0]<=p[0]<b[2] and b[1]<=p[1]<b[3]


def near(b,p,f):
    x,y=center(b)
    return inside(b,p) and 400*((x-p[0])**2+(y-p[1])**2)<=((f[2]-f[0])**2+(f[3]-f[1])**2)


@dataclass(frozen=True)
class Box:
    rect: tuple
    role: str
    names: tuple
    hints: tuple
    selected: bool


def role(n):
    s=text(n.get(3,b"")).lower()
    if n.get(15) or "edittext" in s:
        return "field"
    if n.get(12) or any(x in s for x in ("switch","checkbox","radiobutton","toggle")):
        return "toggle"
    for t in ("button","image","tab","menu","link","text"):
        if t in s:
            return t
    return "other"


def window(forest):
    wins=[dict(fields(a)) for a in many(forest,1)]
    active=[w for w in wins if w.get(8) and 11 in w]
    if len(active)!=1 or 1 not in active[0]:
        return (0,0,0,0),[]
    w=active[0]
    frame=rect(w[1])
    if not size(frame):
        return frame,[]
    hidden=None
    stack=[]
    boxes={}
    for encoded in many(w[11],1):
        node=dict(fields(encoded))
        depth=node.get(27,0)
        while stack and stack[-1][0]>=depth:
            stack.pop()
        if hidden is not None:
            if depth>hidden:
                continue
            hidden=None
        if node.get(20):
            hidden=depth
            continue
        b=clip(rect(node.get(2,b"")),frame)
        if not node.get(23) or not size(b):
            continue
        if node.get(14):
            if node.get(16) and size(b)*4<=size(frame):
                boxes.setdefault(b,[role(node),[],[],bool(node.get(22))])
                stack.append((depth,b))
            else:
                stack.append((depth,None))
        if not stack:
            continue
        target=stack[-1][1]
        if target is None or clip(b,target)!=b:
            continue
        for k in (4,7,5,31):
            value=text(node.get(k,b"")).strip()
            names=boxes[target][1 if k in (4,7) else 2]
            if value and value not in names:
                names.append(value)
    items=[Box(b,k,tuple(names),tuple(hints),selected) for b,(k,names,hints,selected) in boxes.items()]
    return frame,sorted(items,key=lambda item:(item.role not in ("field","button","toggle","tab"),
                                               size(item.rect),item.rect[1],item.rect[0],item.rect))


def prefixes(root,split):
    for spec in META["prefixes"]:
        if spec["split"]!=split:
            continue
        p=location(root,spec)
        data=p.read_bytes()
        check(len(data)==(spec["mib"]<<20),"physical prefix")
        yield p,dict(shard=spec["shard"],bytes=len(data),sha256=sha(data),complete=0)


def label(ep,i):
    a=json.loads(bytes(ep[b"actions"][i]))
    t=a["action_type"]
    if t!="click":
        return None
    p=a["x"],a["y"]
    check(all(type(x)==int for x in p),"non integer point")
    return p
