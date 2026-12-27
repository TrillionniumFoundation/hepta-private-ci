"""Reversible codec for the pinned local simulation. Trusted fixtures only."""
import json
from struct import pack,unpack
import zlib

from prefix import encoded
from ..direct_repeated.study import check


MODES = ("raw","zlib","patch","patch_zlib","mixed")
ABSENT = object()


def compact(n):
    check(type(n) is int and 0<=n<2**32,"ordinal")
    out = bytearray()
    while n>=128:
        out.append(128|(n&127))
        n >>= 7
    out.append(n)
    return bytes(out)


class Reader:
    def __init__(self,data):
        self.data = data
        self.pos = 0

    def take(self,n):
        old = self.pos
        self.pos += n
        check(self.pos<=len(self.data),"incomplete")
        return self.data[old:self.pos]

    def number(self):
        n = 0
        for i in range(5):
            c = self.take(1)[0]
            n |= (c&127)<<(7*i)
            if c<128:
                check(n<2**32 and (i==0 or c!=0),"ordinal")
                return n
        raise ValueError("ordinal")

    def block(self):
        return self.take(self.number())


def block(b):
    return compact(len(b))+b


def replacement(new):
    return b"V"+block(encoded(new))


def edit(old,new):
    if old is ABSENT or type(old) is not type(new):
        return replacement(new)
    if isinstance(new,dict):
        keys = sorted(old)
        updates = []
        for i,k in enumerate(keys):
            if k not in new:
                updates.append(compact(i)+b"D")
            else:
                patch = edit(old[k],new[k])
                if patch!=b"=":
                    updates.append(compact(i)+patch)
        added = sorted(new.keys()-old.keys())
        if not updates and not added:
            return b"="
        extra = b"".join(block(k.encode())+replacement(new[k]) for k in added)
        return b"O"+compact(len(updates))+b"".join(updates)+compact(len(added))+extra
    if isinstance(new,list):
        updates = []
        for i,value in enumerate(new):
            patch = edit(old[i] if i<len(old) else ABSENT,value)
            if patch!=b"=":
                updates.append(compact(i)+patch)
        if not updates and len(new)==len(old):
            return b"="
        return b"L"+compact(len(new))+compact(len(updates))+b"".join(updates)
    # Python equates +/-0.0. Preserve its distinct JSON spellings.
    if (repr(old)==repr(new) if isinstance(new,float) else old==new):
        return b"="
    return replacement(new)


def restore(r,base,remove=False):
    tag = r.take(1)
    if tag==b"V":
        return json.loads(r.block())
    check(base is not ABSENT,"new value")
    if tag==b"=":
        return base
    if tag==b"D":
        check(remove,"unexpected deletion")
        return ABSENT
    if tag==b"O":
        check(type(base) is dict,"object")
        after = base.copy()
        keys = sorted(base)
        last = -1
        for _ in range(r.number()):
            i = r.number()
            check(last<i<len(keys),"field order")
            last = i
            k = keys[i]
            value = restore(r,base[k],True)
            if value is ABSENT:
                del after[k]
            else:
                after[k] = value
        for _ in range(r.number()):
            k = r.block().decode()
            check(k not in base and k not in after,"new key")
            after[k] = restore(r,ABSENT)
        return after
    check(tag==b"L" and type(base) is list,"list")
    n = r.number()
    check(n<=len(base)+len(r.data),"list length")
    after = base[:n]+[ABSENT]*max(0,n-len(base))
    last = -1
    for _ in range(r.number()):
        i = r.number()
        check(last<i<n,"list order")
        last = i
        after[i] = restore(r,after[i])
    check(all(v is not ABSENT for v in after),"missing addition")
    return after


class Index:
    """Public rows converted once to their default JSON representations."""
    def __init__(self,records):
        self.rows = records
        self.tables = sorted(records)
        self.keys = {t:sorted(v) for t,v in records.items()}
        self.ordinals = {t:{key:i for i,key in enumerate(keys)} for t,keys in self.keys.items()}

    @classmethod
    def from_base(cls,model):
        records = json.loads(json.dumps(model.model_dump(),sort_keys=True,default=str,allow_nan=False))
        return cls(records)

    def encode(self,raw):
        changes = json.loads(raw)
        out = [compact(len(changes))]
        for table,key,value in changes:
            out.append(compact(self.tables.index(table)))
            ordinal = self.ordinals[table].get(key)
            if ordinal is None:
                out.append(compact(0)+block(key.encode()))
                base = ABSENT
            else:
                out.append(compact(ordinal+1))
                base = self.rows[table][key]
            out.append(edit(base,json.loads(value)))
        return b"".join(out)

    def decode(self,patch):
        reader = Reader(patch)
        rows = []
        for _ in range(reader.number()):
            t = reader.number()
            check(t<len(self.tables),"table")
            table = self.tables[t]
            idx = reader.number()
            if idx==0:
                key = reader.block().decode()
                check(key not in self.rows[table],"new row")
                base = ABSENT
            else:
                check(idx<=len(self.keys[table]),"row")
                key = self.keys[table][idx-1]
                base = self.rows[table][key]
            obj = restore(reader,base)
            check(not rows or rows[-1][:2]<(table,key),"order")
            rows.append((table,key,json.dumps(obj,sort_keys=True,default=str,allow_nan=False)))
        check(reader.pos==len(patch),"trailing data")
        return encoded(rows)


def compress(data):
    return zlib.compress(data,6)


def framed(data):
    return pack(">I",len(data))+data


def packet(raw,index,mode):
    if mode=="raw":
        return raw
    if mode=="zlib":
        return framed(compress(raw))
    check(index is not None,"no index")
    patch = index.encode(raw)
    if mode=="patch":
        return framed(patch)
    if mode=="patch_zlib":
        return framed(compress(patch))
    check(mode=="mixed","mode")
    options = (raw,framed(compress(raw)),framed(patch),framed(compress(patch)))
    i = min(range(4),key=lambda j:len(options[j]))
    return bytes([i])+options[i]


def expand(body,index,mode,n):
    if mode=="mixed":
        check(body and body[0]<4,"mode marker")
        mode,body = MODES[body[0]],body[1:]
    if mode=="raw":
        value = body
    else:
        check(len(body)>=4 and unpack(">I",body[:4])[0]==len(body)-4,"frame length")
        data = body[4:]
        if mode in ("zlib","patch_zlib"):
            stream = zlib.decompressobj()
            data = stream.decompress(data)+stream.flush()
            check(stream.eof and not stream.unused_data,"stream")
        if mode in ("patch","patch_zlib"):
            check(index is not None,"missing dictionary")
            value = index.decode(data)
        else:
            check(mode=="zlib","mode")
            value = data
    check(len(value)==n,"raw length")
    return value


def handshake(local,remote,has_base,mode):
    """Two-byte pinned release, one domain byte, one readiness byte and one status."""
    announcement = pack(">HBB",*remote,int(has_base))
    version,domain,ready = unpack(">HBB",announcement)
    reply = 0 if local!=(version,domain) else 1 if not ready else 2
    status = bytes([reply])
    choice = (None,"raw",mode)[status[0]]
    return choice,len(announcement)+len(status)


def deliver(raw,sender,receiver,mode,failures=()):
    """Harness with controlled local faults and an independent byte comparator."""
    used = 0
    for i in (0,1):
        payload = packet(raw,sender,mode)
        used += len(payload)+1
        fault = failures[i] if i<len(failures) else None
        if fault=="truncated":
            payload = payload[:-1]
        try:
            out = expand(payload,receiver,mode,len(raw))
            if fault=="marked_mismatch":
                out = b"?"
            check(out==raw,"fixture mismatch")
        except (ValueError,zlib.error):
            mode = "raw"
            continue
        return True,used,i+1
    return False,used,2
