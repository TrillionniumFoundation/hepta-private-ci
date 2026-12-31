"""Release only split sizes, document overlap and role-based aggregate count tables."""
from pathlib import Path
import hashlib,json,sys
from io import BytesIO
from zipfile import ZipFile
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_source import refine,need
SOURCE={"ref":"7584ac0c1c617496d644f1ea34a6b812a5771539","repo":"doc2dial/sharedtask-dialdoc2021","files":[["data/doc2dial/v1.0.1/doc2dial_dial_train.json","f502fd2c358f442b415274f384f0b24b6fa139ca",29657809],["data/doc2dial/v1.0.1/doc2dial_dial_validation.json","2826ae7d1301545c1a5f1e462237a3eb660c11e0",5746065]]}

def table():
    return [[0,0,0] for _ in range(64)]

def add(counts,row):
    for j,x,y in refine(row):
        z=counts[j]
        z[0]+=1
        z[1]+=x
        z[2]+=y

def records(raw):
    z=json.loads(raw)
    if 'dial_data' in z:
        z=z['dial_data']
    need(isinstance(z,dict) and len(z)==4 and 'dmv' in z)
    out=[]
    ids=set()
    for domain,docs in sorted(z.items()):
        need(domain.isascii() and domain.isalpha() and len(domain)<25)
        for doc,rows in docs.items():
            need(isinstance(rows,list))
            for obj in rows:
                tag=obj['dial_id']
                need(tag not in ids and type(tag) is str and tag)
                ids.add(tag)
                need(obj.get('domain',domain)==domain and obj.get('doc_id',doc)==doc)
                turns=obj['turns']
                source=[int(t['turn_id']) for t in turns]
                need(all(a<b for a,b in zip(source,source[1:])))
                group=[]
                for t in turns:
                    need(t['role'] in ('agent','user') and type(t['utterance']) is str)
                    group.append(('customer' if t['role']=='user' else 'agent',t['utterance']))
                out.append((domain,doc,tag,tuple(group)))
    return out

def summarize(train,val):
    need((len(train),len(val))==(3474,661))
    need(not {x[2] for x in train}.intersection(x[2] for x in val))
    key=lambda t:hashlib.sha256(('hcsn-doc2dial-1\t'+t[2]+'\n').encode()).digest()
    train=sorted(train,key=key)
    val=sorted(val,key=key)
    need(len({key(v) for v in train+val})==4135)
    known=set()
    cuts=[0,512]+[1024+350*j for j in range(8)]
    need(cuts[-1]==len(train))
    history=[]
    for lo,hi in zip(cuts,cuts[1:]):
        agg=table()
        dup=0
        for *_,t in train[lo:hi]:
            dup+=int(t in known)
            add(agg,t)
            known.add(t)
        history.append(dict(lo=lo,hi=hi,full=agg,duplicates=dup))
    documents={r[:2] for r in train}
    grouped={}
    for domain,doc,tag,row in val:
        k=(domain,doc)
        r=grouped.setdefault(k,dict(domain=domain,seen=k in documents,n=0,duplicates=0,
                                    full=table(),unique=table()))
        r['n']+=1
        r['duplicates']+=int(row in known)
        add(r['full'],row)
        if row not in known:
            add(r['unique'],row)
        known.add(row)
    return dict(train=history,documents=list(grouped.values()),train_docs=len(documents),
                common_docs=len(documents.intersection(grouped)),counts=[len(train),len(val)])

def extract(b):
    need(len(b)<=96*1024*1024)
    with ZipFile(BytesIO(b)) as z:
        batches=[]
        for path,expected,n in SOURCE['files']:
            key='sharedtask-dialdoc2021-'+SOURCE['ref']+'/'+path
            need(z.namelist().count(key)==1 and z.getinfo(key).file_size==n)
            data=z.read(key)
            need(hashlib.sha1(('blob %d\0'%n).encode()+data).hexdigest()==expected)
            batches.append(records(data))
    return summarize(*batches)
if __name__=='__main__':
    print(json.dumps(extract(Path(sys.argv[1]).read_bytes()),separators=(',',':'),sort_keys=True))
