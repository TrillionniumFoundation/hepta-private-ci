"""Read/write isolated files. Fixed two-version 2-of-3 stripe exercise, Python stdlib."""
from pathlib import Path
from time import monotonic_ns as now
import hashlib, json, math, os, struct, sys, tempfile

KNOWN={
 'F':('9abfa348615a64f986f104d23b1b5533b5761b30ee2fda588b4ed76b9b901b6a',
      'c9b4de5bb25e4977ff1de1e9a593468a6185a90af26d10a3acc07482e47bbacd'),
 'M':('72b6c7de97afb6e2bcedc450d19d7ef3ecbcb87aa7b0936e7f7ab345ebf78689',
      'd17165d41b750bb0235e3d4db1e816ec285f6975d360d18c9169e40e3d2e704c')}
ROLES='ABC'
VERS='FM'
HALF=(72,1102,1102,1102,1102,1102)
FRAME=struct.Struct('<4s32sccB')


def require(ok,msg):
    if not ok:raise ValueError(msg)


def h(b):
    return hashlib.sha256(b).digest()


def read(path):
    with Path(path).open('rb') as f:
        b=f.read(55*1024)
    require(len(b)<55*1024,'small file')
    return b


def create(path,b):
    with Path(path).open('xb') as f:
        f.write(b)
    return [len(b),h(b).hex()]


def replace(path,b):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def xor(a,b):
    return bytes(x^y for x,y in zip(a,b,strict=True))


def shards(tile):
    a,b=tile[:len(tile)//2],tile[len(tile)//2:]
    return {'A':a,'B':b,'C':xor(a,b)}


def split(raw,sizes):
    p=0
    for n in sizes:
        yield raw[p:p+n]
        p+=n
    require(p==len(raw),'length')


def identity(raw,v):
    require(h(raw).hex()==KNOWN[v][0],'packed pin')
    values=struct.unpack('<18d2755f',raw)
    require(min(values[9:18])>0 and all(map(math.isfinite,values)),'finite')
    require(h(struct.pack('<2773d',*values)).hex()==KNOWN[v][1],'expanded pin')


def token(tag,pin,v,role,slots):
    return FRAME.pack(tag,bytes.fromhex(pin),v.encode(),role.encode(),sum(1<<i for i in slots))


def parse(tag,pin,raw):
    t,d,v,r,m=FRAME.unpack(raw)
    require(t==tag and d.hex()==pin and v.decode() in VERS and r.decode() in ROLES and 0<m<64,'frame')
    return v.decode(),r.decode(),[i for i in range(6)if m>>i&1]


def commit(meta,roots):
    return h(b'X371'+meta+b''.join(roots[k]for k in ROLES)).hex()


def catalogue(raw,pin=None):
    prefix=b'I371'+b''.join(bytes.fromhex(KNOWN[v][0])for v in VERS)
    require(raw.startswith(prefix) and len(raw)==1604,'fixed models')
    meta=h(raw[:452])
    tables={key:raw[68+384*j:452+384*j]for j,key in enumerate('TABC')}
    roots={k:h(tables[k])for k in ROLES}
    actual=commit(meta,roots)
    require(pin is None or pin==actual,'pinned root')
    by_version={}
    for j,v in enumerate(VERS):
        by_version[v]={k:list(split(t[192*j:192*(j+1)],(32,)*6))for k,t in tables.items()}
    return actual,meta,roots,by_version


def package(r,meta,roots,parts):
    return b'P371'+r.encode()+meta+b''.join(roots[q]for q in ROLES if q!=r)+b''.join(parts)


def pack(f,m,folder):
    t=now()
    blocks={k:[]for k in 'TABC'}
    for v,path in zip(VERS,(f,m)):
        raw=read(path)
        identity(raw,v)
        for full in split(raw,[2*n for n in HALF]):
            blocks['T'].append(full)
            for k,b in shards(full).items():blocks[k].append(b)
    index=b'I371'+b''.join(bytes.fromhex(KNOWN[v][0])for v in VERS)
    index+=b''.join(h(b)for seq in blocks.values()for b in seq)
    pin,meta,roots,ids=catalogue(index)
    base=Path(folder)
    base.mkdir()
    report={'pin':pin,'model':KNOWN,'index':create(base/'index.bin',index),'packages':{},
        'ids':{v:{q:[k.hex()for k in a]for q,a in tb.items()}for v,tb in ids.items()},
        'requests':{v:{r:token(b'Q371',pin,v,r,range(6)).hex()for r in ROLES}for v in VERS}}
    for r in ROLES:
        report['packages'][r]=create(base/(r+'.pkg'),package(r,meta,roots,blocks[r]))
    return dict(report,start=t,stop=now())


def serve(path,pin,folder,*queries):
    t=now()
    raw=read(path)
    require(raw[:4]==b'P371' and len(raw)==11265,'source')
    r=raw[4:5].decode()
    require(r in ROLES,'role')
    pieces=list(split(raw[101:],HALF*2))
    roots=dict(zip([q for q in ROLES if q!=r],(raw[37:69],raw[69:101])))
    roots[r]=h(b''.join(map(h,pieces)))
    require(commit(raw[5:37],roots)==pin,'source share commitments')
    requested=bool(queries)
    if not queries:
        queries=[token(b'Q371',pin,v,r,range(6)).hex()for v in VERS]
    require(len(queries)<=2,'one frame per version')
    base=Path(folder)
    base.mkdir()
    replies={}
    for query in queries:
        v,q,slots=parse(b'Q371',pin,bytes.fromhex(query))
        require(q==r and v not in replies,'request')
        data=token(b'R371',pin,v,r,slots)+b''.join(pieces[6*VERS.index(v)+i]for i in slots)
        replies[v]=dict(request=query,slots=slots,file=create(base/(r+'.'+v.lower()),data))
    return dict(pin=pin,role=r,package=[len(raw),h(raw).hex()],explicit=requested,replies=replies,start=t,stop=now())


def load(cas,ids):
    have=[{}for _ in HALF]
    for i,n in enumerate(HALF):
        for r in ROLES:
            key=ids[r][i]
            p=cas/key.hex()
            if p.exists():
                b=read(p)
                require(len(b)==n and h(b)==key,'cache piece')
                have[i][r]=b
    return have


def plan(pin,v,have,online):
    require(online in ('A','B','C','AB','AC','BC','ABC'),'role set')
    wants={r:[]for r in online}
    missing=[]
    total=0
    for i,row in enumerate(have):
        count=max(0,2-len(row))
        choices=[r for r in online if r not in row][:count]
        for r in choices:
            wants[r].append(i)
            total+=HALF[i]
        if len(choices)<count:missing.append(i)
    return dict(requests={r:token(b'Q371',pin,v,r,a).hex()for r,a in wants.items()if a},
                missing_tiles=missing,body_B=total,coverage=[len(row)for row in have])


def reconstruct(rows,ids):
    data=[]
    for i,parts in enumerate(rows):
        require(len(parts)>=2,'two roles per tile')
        pair=dict(parts)
        if len(pair)==2:
            r,=set(ROLES)-pair.keys()
            pair[r]=xor(*pair.values())
        require(all(h(pair[r])==ids[r][i]for r in ROLES),'repaired chip')
        joined=pair['A']+pair['B']
        require(h(joined)==ids['T'][i],'tile digest')
        data.append(joined)
    return b''.join(data)


def pointer(path,pin):
    if not path.exists():return None
    a=json.loads(read(path))
    require(a['pin']==pin and a['packed']==KNOWN[a['version']][0]and a['generation']>0,'active')
    return a


def get(mode,index,pin,folder,v,*files):
    t=now()
    ids=catalogue(read(index),pin)[3][v]
    root=Path(folder)
    cas=root/'cas'
    rows=load(cas,ids)
    if mode=='plan':
        return plan(pin,v,rows,*files)
    require(mode=='get' and len(files)<=3,'get')
    cas.mkdir(parents=True,exist_ok=True)
    active=root/'active.json'
    previous=pointer(active,pin)
    before=plan(pin,v,rows,ROLES)
    receipts={}
    for path in files:
        raw=read(path)
        ver,r,slots=parse(b'R371',pin,raw[:FRAME.size])
        require(ver==v and r not in receipts,'reply role/version')
        for i,b in zip(slots,split(raw[FRAME.size:],[HALF[q]for q in slots]),strict=True):
            key=ids[r][i]
            require(len(rows[i])<2 and r not in rows[i] and h(b)==key,'new checked share')
            dest=cas/key.hex()
            if not dest.exists():replace(dest,b)
            rows[i][r]=b
        receipts[r]=dict(slots=slots,file=[len(raw),h(raw).hex()],request=token(b'Q371',pin,v,r,slots).hex())
    after=plan(pin,v,rows,ROLES)
    ready=min(after['coverage'])>=2
    current=previous
    if ready:
        data=reconstruct(rows,ids)
        identity(data,v)
        target=root/(v+'.bin')
        if not target.exists():replace(target,data)
        require(read(target)==data,'materialized')
        if previous is None or previous['version']!=v:
            current=dict(pin=pin,version=v,packed=KNOWN[v][0],expanded=KNOWN[v][1],
                         generation=1 if previous is None else previous['generation']+1)
            replace(active,json.dumps(current,sort_keys=True,separators=(',',':')).encode())
    require(pointer(active,pin)==current,'pointer reopened')
    rx=sum(e['file'][0]for e in receipts.values())
    req=FRAME.size*len(receipts)
    return dict(pin=pin,version=v,previous=previous,active=current,before=before,after=after,received=receipts,
        ready=ready,body_B=rx-req,logical_request_B=req,response_B=rx,logical_wire_B=req+rx,start=t,stop=now())


def repair(index,pin,folder,role,path):
    t=now()
    require(role in ('A','B','C'),'repair role')
    _,meta,roots,ids=catalogue(read(index),pin)
    parts=[]
    for v in VERS:
        for i,n in enumerate(HALF):
            peers=[]
            for q in ROLES:
                if q==role:continue
                key=ids[v][q][i]
                b=read(Path(folder)/'cas'/key.hex())
                require(len(b)==n and h(b)==key,'repair source')
                peers.append(b)
            part=xor(*peers)
            require(h(part)==ids[v][role][i],'repair share')
            parts.append(part)
    result=package(role,meta,roots,parts)
    receipt=create(path,result)
    require(result==read(path),'package reopened')
    return dict(pin=pin,role=role,sources=ROLES.replace(role,''),source_B=sum(HALF)*4,restored_B=sum(HALF)*2,
                package=receipt,start=t,stop=now())


def main(args):
    mode,*a=args
    if mode in ('plan','get'):return get(mode,*a)
    return {'pack':pack,'serve':serve,'repair':repair}[mode](*a)


if __name__=='__main__':print(json.dumps(main(sys.argv[1:]),sort_keys=True,separators=(',',':')))
