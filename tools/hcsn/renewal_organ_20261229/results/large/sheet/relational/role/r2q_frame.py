"""Input projection and previous data exclusions, for retrospective public train replay."""
from rq_frame import wtq,norm,sha,canonical,FULL,Groups,Seen,fingerprint,check,write,parse
from rq_get import SIZE,ARCHIVE
import io,json,hashlib,sqlite3,tarfile
from collections import Counter,defaultdict
def parts(folder,split):
    check(split in ('dev','train'),'partition')
    obj=(folder/'data.tar.bz2').read_bytes()
    check(len(obj)==SIZE and sha(obj)==FULL and hashlib.sha1(b'blob '+str(SIZE).encode()+b'\0'+obj).hexdigest()==ARCHIVE,'package')
    names={f'data/{split}.jsonl':None,f'data/{split}.tables.jsonl':None}
    with tarfile.open(fileobj=io.BytesIO(obj),mode='r|bz2')as arc:
        for m in arc:
            if m.name in names:
                check(m.isfile()and m.size<134217728 and names[m.name]is None,'record')
                names[m.name]=arc.extractfile(m).read()
                if all(names.values()):break
    return tuple(names.values())
def project(folder,split,labels=False):
    qb,tb=parts(folder,split)
    tables={}
    for x in tb.splitlines():
        raw=json.loads(x)
        keep={k:raw[k]for k in ('header','types','rows')}
        check(raw['id']not in tables and len(keep['header'])==len(keep['types']),'shape')
        tables[raw['id']]=keep
    pairs=[];answers=[]
    for x in qb.splitlines():
        obj=json.loads(x)
        pairs.append((obj['table_id'],obj['question']))
        if labels:answers.append(obj['sql'])
    check(set(k for k,q in pairs)<=set(tables),'mapping')
    return tables,pairs,answers
def frame(folder,split):
    found=Seen();reason=Counter()
    for i,fp in enumerate(wtq(folder)):found.insert(('WTQ',i),fp)
    other=set()
    if split=='train':
        for key in ('dev','test'):
            prev,pq,_=parse(folder,key)
            for k,t in prev.items():found.insert((key.upper(),k),fingerprint(t))
            other.update(norm(q)for k,q in pq)
            del prev,pq
    tables,qs,z=project(folder,split)
    check(not z and len(qs)==dict(dev=8421,train=56355)[split],'projection')
    sig=sha(canonical([tables,qs]))
    gr=Groups(tables);cluster=Seen();matches=defaultdict(set);questions={}
    for k,t in sorted(tables.items()):
        f=fingerprint(t)
        matches[k].update(tag for tag,v in found.get(f))
        for u in cluster.get(f):gr.add(k,u)
        cluster.insert(k,f)
    for k,q in qs:
        nq=norm(q)
        if nq in other:matches[k].add('question')
        gr.add(k,questions.setdefault(nq,k))
    gmatch=defaultdict(set)
    for k in tables:gmatch[gr.root(k)].update(matches[k])
    seen=Counter();result=[]
    for n,(k,q)in enumerate(qs):
        rr=gr.root(k)
        seen[rr]+=1
        tag=sorted(gmatch[rr])
        reason.update(tag)
        result.append((rr,not tag))
    size=Counter(rr for rr,clean in result if clean)
    meta=dict(raw=len(qs),tables=len(tables),clusters=len(seen),unique_touched=len(set(k for k,q in qs)),
        reasons=dict(reason),clean_n=sum(size.values()),clean_clusters=len(size),
        largest=max(size.values(),default=0),source=sig,frame=sha(canonical(result)))
    return tables,qs,result,meta
def db(folder,split):
    check(split in ('dev','train'),'split')
    b=(folder/'data.tar.bz2').read_bytes()
    check(sha(b)==FULL,'DB lock')
    found=None
    with tarfile.open(fileobj=io.BytesIO(b),mode='r|bz2')as bundle:
        for o in bundle:
            if o.name=='data/'+split+'.db':
                check(found is None and o.isfile()and o.size<268435456,'db')
                found=bundle.extractfile(o).read()
    check(found is not None,'db member')
    conn=sqlite3.connect(':memory:')
    conn.deserialize(found)
    conn.execute('PRAGMA trusted_schema=OFF')
    conn.execute('PRAGMA query_only=ON')
    check(not conn.execute("SELECT 1 FROM sqlite_master WHERE type <> 'table' LIMIT 1").fetchall(),'base tables')
    return conn,sha(found)
