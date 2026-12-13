"""CLINC public corpus and the two incumbent predictions. Data absent by design."""
import csv, gzip, hashlib, json, struct, subprocess, sys, unicodedata
from pathlib import Path
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
PIN = '828f8093932c8fe6ca7936c3d2e52903b1c523de'
FULL = '7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa'
PLUS = '35f422a52317d413b366d7a4dd8fbf6e56aca826'
DOMAINS = '60a74358e52060e60b6128ae4efe679e9d6ba69c'
MASK = '2ff72be30fa31b175f6c6c7532cddfa2494594d5b114770adc9c6a724d5d37a7'
DUAL = '835fb94154803e0d5bd3e905b330a53217fbcaa2a69b1ce7f225840b21a0f9ea'
N, COST, FREE = 5498, 549, 1220
PARTIAL = {'user_name', 'where_are_you_from'}
sha = lambda b: hashlib.sha256(b).hexdigest()
uid = lambda x: sha(x.encode())
def norm(text):
    return ' '.join(unicodedata.normalize('NFKC',text).lower().split())
def load(repo, name, expected):
    blob = subprocess.check_output(['git','-C',repo,'show',PIN+':data/'+name+'.json'])
    assert hashlib.sha1(b'blob '+str(len(blob)).encode()+b'\0'+blob).hexdigest()==expected
    return json.loads(blob)
def vocabulary(repo):
    d=load(repo,'domains',DOMAINS)
    labels=sorted(x for group in d.values() for x in group)
    assert len(set(labels))==len(labels)==150
    return labels
def read(repo, split, graded=False):
    corpus=load(repo,'data_full',FULL)
    pool=defaultdict(set)
    for part,rows in corpus.items():
        for text,label in rows:
            pool[norm(text)].add((part.removeprefix('oos_'),label))
    if split=='extra':
        items={norm(t) for t,_ in load(repo,'data_oos_plus',PLUS)['oos_train']}-set(pool)
        rows=[(s,'oos')for s in items if s]
    else:
        rows=[(s,next(iter(v))[1]) for s,v in pool.items()
              if s and len(v)==1 and next(iter(v))[0]==split]
    rows.sort(key=lambda q:uid(q[0]))
    assert len({uid(s) for s,_ in rows})==len(rows)
    return rows if graded else [s for s,_ in rows]
def unpack(labels):
    rank=list(struct.iter_unpack('>HBB',(HERE/'incumbent.bin').read_bytes()))
    assert sorted(t[0] for t in rank)==list(range(N))
    return [(k,labels[z],labels[w])for k,z,w in rank]
def actions(stream):
    assert len(stream)==N
    used=Counter()
    route=[0]*N
    n=0
    for i,(rank,pred,_) in sorted(enumerate(stream),key=lambda q:q[1][0]):
        if rank<FREE and used[pred]<(2 if pred in PARTIAL else 3):
            route[i]=1
            used[pred]+=1
        elif n<COST:
            route[i]=2
            n+=1
    assert route.count(1)==394 and route.count(2)==COST
    return route
def queue(repo):
    labels=vocabulary(repo)
    texts=read(repo,'test')
    assert len(texts)==N
    stream=unpack(labels)
    mask=actions(stream)
    ids=[i for i,q in enumerate(mask) if q==2]
    return [(i,texts[i],stream[i][1:])for i in ids]
def rebuild(repo,prior):
    # Read old action scores, predictions and identifiers. No gold column requested.
    def table(filename,digest,cols):
        path=Path(prior)/filename
        assert sha(path.read_bytes())==digest
        with gzip.open(path,'rt')as f:
            r=csv.DictReader(f)
            return [{k:row[k] for k in cols.split()}for row in r]
    x=table('cl-dual.csv.gz',DUAL,'id zclass wclass local_score local_free')
    old=table('cl-small.csv.gz',MASK,'id local')
    labels=vocabulary(repo)
    assert list(map(uid,read(repo,'test')))==[r['id']for r in x]==[r['id']for r in old]
    order=sorted(range(N),key=lambda i:(float(x[i]['local_score']),x[i]['id']))
    inverse={i:k for k,i in enumerate(order)}
    assert all(int(x[i]['local_free'])==int(k<FREE) for k,i in enumerate(order))
    stream=[(inverse[i],r['zclass'],r['wclass'])for i,r in enumerate(x)]
    assert actions(stream)==[int(r['local'])for r in old]
    blob=b''.join(struct.pack('>HBB',k,labels.index(z),labels.index(w)) for k,z,w in stream)
    path=HERE/'incumbent.bin'
    if path.exists():
        assert path.read_bytes()==blob
    else:
        path.write_bytes(blob)
    print(sha(blob))
if __name__=='__main__':
    op,repo,*args=sys.argv[1:]
    if op=='extract':
        rebuild(repo,args[0])
    elif op=='review':
        # Numeric IDs are positions in *this queue*, never source row IDs.
        lo,hi=map(int,args)
        assert 1<=lo<=hi<=COST
        for j,(_,s,_) in enumerate(queue(repo),1):
            if lo<=j<=hi:
                print(j,s)
    else:
        raise ValueError(op)
