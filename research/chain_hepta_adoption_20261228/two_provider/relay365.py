"""P365. Two-source, offline, content-addressed transfer for two fixed DSADS fold-2 files."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
from time import monotonic_ns as now

KNOWN = {
    'F': ('9abfa348615a64f986f104d23b1b5533b5761b30ee2fda588b4ed76b9b901b6a',
          'c9b4de5bb25e4977ff1de1e9a593468a6185a90af26d10a3acc07482e47bbacd'),
    'M': ('72b6c7de97afb6e2bcedc450d19d7ef3ecbcb87aa7b0936e7f7ab345ebf78689',
          'd17165d41b750bb0235e3d4db1e816ec285f6975d360d18c9169e40e3d2e704c')}
LENGTHS = (144,) + (29*19*4,)*5
N = sum(LENGTHS)
OWN = ('AB','A','B','AB','B','A')
PRIMARY = {'F':'BABABA', 'M':'BABBBA'}
PRE = struct.Struct('<4s32sccB')
PREFACE = struct.Struct('<4scH')
CAP = 55*1024


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def small(path):
    with open(path,'rb') as f:
        b=f.read(CAP)
        need(len(b)<CAP,'file size')
        return b


def write_new(path, data):
    with open(path,'xb') as f:
        f.write(data)
    return [len(data),sha(data)]


def atomic(path, chunks):
    # A single coordinator owns this private directory. No concurrent writers.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        name=Path(f.name)
        try:
            for b in chunks:
                f.write(b)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            name.unlink()
            raise
    os.replace(name,path)


def checked(f,version,ids=None):
    full=hashlib.sha256()
    wide=hashlib.sha256()
    for i,n in enumerate(LENGTHS):
        b=f.read(n)
        need(len(b)==n and (ids is None or sha(b)==ids[i]),'tile')
        full.update(b)
        if not i:
            values=struct.unpack('<18d',b)
            need(min(values[9:])>0,'scales')
            wide.update(b)
        else:
            values=struct.unpack('<551f',b)
            wide.update(struct.pack('<551d',*values))
        need(all(map(math.isfinite,values)),'finite')
        yield b
    need(f.read(1)==b'' and (full.hexdigest(),wide.hexdigest())==KNOWN[version],'release pins')


def encode(ids):
    shared=ids['F'][0]==ids['M'][0]
    seq=[KNOWN[v][0] for v in 'FM']+ids['F']+ids['M'][int(shared):]
    return b'I365'+bytes([shared])+b''.join(bytes.fromhex(k) for k in seq)


def decode(raw,pin):
    need(sha(raw)==pin and raw[:4]==b'I365' and raw[4:5] in (b'\0',b'\1'),'catalog')
    shared=raw[4]
    need(len(raw)==5+32*(14-shared),'index length')
    keys=[raw[i:i+32].hex() for i in range(5,len(raw),32)]
    ids={'F':keys[2:8],'M':keys[2:3]*shared+keys[8:]}
    need(encode(ids)==raw,'canonical order and fixed release pair')
    return ids


def placement(ids,role):
    need(role in ('A','B'),'role')
    sizes={}
    for v in 'FM':
        for i,k in enumerate(ids[v]):
            if role in OWN[i]:
                need(sizes.setdefault(k,LENGTHS[i])==LENGTHS[i],'stable piece length')
    return sizes


def frame(tag,pin,v,role,indexes):
    return PRE.pack(tag,bytes.fromhex(pin),v.encode(),role.encode(),sum(1<<i for i in indexes))


def parse(header,tag,pin,role):
    magic,c,v,r,mask=PRE.unpack(header)
    need((magic,c.hex(),r.decode())==(tag,pin,role) and v in (b'F',b'M') and 0<mask<64,'framing')
    which=[i for i in range(6) if (mask>>i)&1]
    need(all(role in OWN[i] for i in which),'placement')
    return v.decode(),which


def plan(ids,pin,v,online,have):
    need(v in ('F','M') and online in ('A','B','AB'),'request')
    want={'A':[],'B':[]}
    reused=waiting=0
    missing=[]
    assigned=set()
    for i,k in enumerate(ids[v]):
        if k in have:
            reused+=LENGTHS[i]
            continue
        if k in assigned:
            continue
        choices=[h for h in OWN[i] if h in online]
        if not choices:
            missing.append(i)
            waiting+=LENGTHS[i]
            continue
        h=PRIMARY[v][i]
        want[h if h in choices else choices[0]].append(i)
        assigned.add(k)
    requests={}
    for h,indexes in want.items():
        if indexes:
            body=sum(LENGTHS[i] for i in indexes)
            requests[h]=dict(tiles=indexes,body_B=body,request_hex=frame(b'Q365',pin,v,h,indexes).hex())
    data=sum(item['body_B'] for item in requests.values())
    return dict(version=v,online=online,cached_B=reused,unavailable=missing,unavailable_B=waiting,
                body_B=data,control_B=2*PRE.size*len(requests),requests=requests)


def pack(f,m,folder,separate=False):
    t=now()
    ids={}
    data={}
    for v,path in [('F',f),('M',m)]:
        ids[v]=[]
        with open(path,'rb') as stream:
            for b in checked(stream,v):
                key=sha(b)
                ids[v].append(key)
                need(data.setdefault(key,b)==b,'same bytes')
    shared=ids['F'][0]==ids['M'][0]
    need(shared or separate,'distinct headers; rerun with --separate-header to account for both')
    raw=encode(ids)
    pin=sha(raw)
    need(decode(raw,pin)==ids,'index')
    root=Path(folder)
    root.mkdir()
    write_new(root/'index.bin',raw)
    pkg={}
    for h in 'AB':
        pieces=placement(ids,h)
        packet=PREFACE.pack(b'P365',h.encode(),len(raw))+raw+b''.join(data[k] for k in pieces)
        need(len(packet)<CAP,'provider bundle')
        pkg[h]=write_new(root/(h+'.pkg'),packet)
    stages={}
    have=set()
    for key,v in [('cold','F'),('switch','M'),('rollback','F')]:
        stages[key]=plan(ids,pin,v,'AB',have)
        have.update(ids[v])
    for h in 'AB':
        stages['only'+h]=plan(ids,pin,'F',h,set())
        stages['after'+h]=plan(ids,pin,'F','AB',set(placement(ids,h)))
    return dict(pin=pin,index_B=len(raw),packages=pkg,ids=ids,model=KNOWN,shared_header=shared,
                unique_B=sum(map(len,data.values())),stages=stages,start=t,stop=now())


def serve(package,pairs):
    t=now()
    need(0<len(pairs)<=8,'one to eight requests')
    with open(package,'rb') as file:
        tag,slot,n=PREFACE.unpack(file.read(PREFACE.size))
        need(tag==b'P365' and n in (421,453),'package')
        h=slot.decode()
        raw=file.read(n)
        pin=sha(raw)
        ids=decode(raw,pin)
        offsets={}
        pos=file.tell()
        for k,length in placement(ids,h).items():
            offsets[k]=pos
            pos+=length
        need(pos==os.fstat(file.fileno()).st_size<CAP,'package size')
        replies=[]
        for req,path in pairs:
            b0=now()
            header=bytes.fromhex(req)
            v,indexes=parse(header,b'Q365',pin,h)
            digest=hashlib.sha256()
            with open(path,'xb') as out:
                prefix=frame(b'R365',pin,v,h,indexes)
                digest.update(prefix)
                out.write(prefix)
                for i in indexes:
                    key=ids[v][i]
                    file.seek(offsets[key])
                    b=file.read(LENGTHS[i])
                    need(len(b)==LENGTHS[i] and sha(b)==key,'outbound tile')
                    digest.update(b)
                    out.write(b)
                size=out.tell()
            replies.append(dict(version=v,tiles=indexes,request_hex=req,request_B=len(header),
                                body_B=size-PRE.size,response_B=size,sha=digest.hexdigest(),start=b0,stop=now()))
    return dict(pin=pin,role=h,replies=replies,package_B=pos,start=t,stop=now())


def cache(ids,v,cas):
    found=set()
    for n,k in zip(LENGTHS,ids[v]):
        p=cas/k
        if p.exists() and k not in found:
            b=small(p)
            need(len(b)==n and sha(b)==k,'stored tile')
            found.add(k)
    return found


def materialize(store,v,ids):
    dst=store/(v+'.bin')
    def segments():
        for i,k in enumerate(ids[v]):
            b=small(store/'cas'/k)
            need(len(b)==LENGTHS[i] and sha(b)==k,'assembly')
            yield b
    created=not dst.exists()
    if created:
        atomic(dst,segments())
    with dst.open('rb') as file:
        for _ in checked(file,v,ids[v]):
            pass
    return created


def read_pointer(store,pin):
    path=store/'active.json'
    if not path.exists():
        return None
    p=json.loads(small(path))
    need(p['pin']==pin and p['packed']==KNOWN[p['version']][0] and p['generation']>=1,'active')
    return p


def receive(mode,index,pin,folder,v,online,replies):
    t=now()
    need(mode in ('plan','get') and len(replies)<=2 and (mode=='get' or not replies),'mode')
    ids=decode(small(index),pin)
    need(v in ids,'version')
    store=Path(folder)
    cas=store/'cas'
    was=read_pointer(store,pin)
    have=cache(ids,v,cas)
    p=plan(ids,pin,v,online,have)
    if mode=='plan':
        return dict(pin=pin,active=was,plan=p,start=t,stop=now())
    cas.mkdir(parents=True,exist_ok=True)
    records={}
    for path in replies:
        start=now()
        with open(path,'rb') as f:
            first=f.read(PRE.size)
            h=PRE.unpack(first)[3].decode()
            ver,indexes=parse(first,b'R365',pin,h)
            need(ver==v and h not in records and h in p['requests'] and p['requests'][h]['tiles']==indexes,
                 'reply must match current unsatisfied request')
            digest=hashlib.sha256(first)
            for i in indexes:
                b=f.read(LENGTHS[i])
                k=ids[v][i]
                need(len(b)==LENGTHS[i] and sha(b)==k and k not in have,'inbound tile')
                digest.update(b)
                atomic(cas/k,[b])
                have.add(k)
            need(not f.read(1),'length')
            records[h]=dict(tiles=indexes,request_hex=p['requests'][h]['request_hex'],response_B=f.tell(),
                            sha=digest.hexdigest(),start=start,stop=now())
    done=set(ids[v])<=have
    current=was
    created=False
    if done:
        created=materialize(store,v,ids)
        if was is None or was['version']!=v:
            current=dict(pin=pin,version=v,generation=1 if was is None else was['generation']+1,
                         packed=KNOWN[v][0],expanded=KNOWN[v][1])
            atomic(store/'active.json',[json.dumps(current,sort_keys=True,separators=(',',':')).encode()])
        need(read_pointer(store,pin)==current,'reopened pointer')
    left=plan(ids,pin,v,'AB',have)
    req=len(records)*PRE.size
    rx=sum(d['response_B'] for d in records.values())
    return dict(pin=pin,version=v,previous=was,active=current,ready=done,created=created,
        cached_B=p['cached_B'],body_B=rx-req,request_B=req,response_B=rx,wire_B=req+rx,control_B=2*req,
        accepted=records,resume_AB=left,start=t,stop=now())


def main(args):
    mode,*a=args
    if mode=='pack':
        need(len(a)==3 or len(a)==4 and a[3]=='--separate-header','pack F M NEW_DIR [--separate-header]')
        return pack(*a[:3],separate=len(a)==4)
    if mode=='serve':
        need(len(a)>=3 and len(a)%2==1,'serve PACKAGE REQUEST_HEX OUT [REQUEST_HEX OUT ...]')
        return serve(a[0],list(zip(a[1::2],a[2::2])))
    need(len(a)>=5,'plan|get INDEX PIN STORE F|M A|B|AB [REPLY ...]')
    return receive(mode,*a[:5],a[5:])


if __name__=='__main__':
    print(json.dumps(main(sys.argv[1:]),sort_keys=True,separators=(',',':')))
