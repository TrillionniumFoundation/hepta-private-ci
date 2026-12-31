"""Content-only holdout and table-overlap controls. No questions or answers returned in public receipts."""
from collections import defaultdict,Counter
import sqlite3,json,io,tarfile,unicodedata,re
from pathlib import Path
from rq_data import parse,sha,canonical,check,FULL
from rq_overlap import fingerprints,norm
from sheet_split import write
WTQ='71f4797551c403c2df607679700541c200abf79326a550d69bd68b370205a965'
def wtq(folder):
    b=(folder/'private_wtq_content.json').read_bytes()
    check(sha(b)==WTQ,'WTQ lock')
    z=json.loads(b);check(len(z)==2108,'WTQ count')
    return z
def fingerprint(t):
    return fingerprints([t['header']]+t['rows'])
class Groups:
    def __init__(self,keys):
        self.p={k:k for k in keys}
    def root(self,k):
        p=self.p
        while p[k]!=k:
            p[k]=p[p[k]];k=p[k]
        return k
    def add(self,a,b):
        i,j=sorted((self.root(a),self.root(b)))
        if i!=j:self.p[j]=i
class Seen:
    def __init__(self):
        self.whole=defaultdict(list)
        self.refs=defaultdict(list)
        self.length={}
    def insert(self,k,fp):
        whole,tokens=fp
        self.whole[whole].append(k)
        self.length[k]=len(tokens)
        for t in tokens:self.refs[t].append(k)
    def get(self,fp):
        h,tokens=fp
        found=set(self.whole.get(h,()))
        count=Counter(k for t in tokens for k in self.refs.get(t,()))
        for k,c in count.items():
            m=min(len(tokens),self.length[k])
            if c>=min(m,4) and 3*c>=2*m:found.add(k)
        return sorted(found)
def frame(folder,split):
    found=Seen();reason=Counter()
    for i,fp in enumerate(wtq(folder)):found.insert(('WTQ',i),fp)
    other=set()
    if split=='test':
        dev,dq,_=parse(folder,'dev')
        for k,t in dev.items():found.insert(('DEV',k),fingerprint(t))
        other={norm(q)for k,q in dq}
    tables,qs,z=parse(folder,split)
    check(not z and len(qs)==dict(dev=8421,test=15878)[split],'projection')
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
    check(split in ('dev','test'),'split')
    b=(folder/'data.tar.bz2').read_bytes()
    check(sha(b)==FULL,'DB lock')
    found=None
    with tarfile.open(fileobj=io.BytesIO(b),mode='r|bz2')as bundle:
        for o in bundle:
            if o.name=='data/'+split+'.db':
                check(found is None and o.isfile()and o.size<64000000,'db')
                found=bundle.extractfile(o).read()
    check(found is not None,'db member')
    conn=sqlite3.connect(':memory:')
    conn.deserialize(found)
    conn.execute('PRAGMA trusted_schema=OFF')
    conn.execute('PRAGMA query_only=ON')
    check(not conn.execute("SELECT 1 FROM sqlite_master WHERE type <> 'table' LIMIT 1").fetchall(),'base tables')
    return conn,sha(found)
def table_name(k):
    check(re.fullmatch(r'[0-9]+(?:-[0-9]+)+',k),'id')
    return 'table_'+k.replace('-','_')
