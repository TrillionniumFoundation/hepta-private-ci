"""Owner-side projection. No archive paths, plaintext test examples or answer
labels in released files. Public inputs and committed order required."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys,os,json,io,zipfile
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import pilot_source as data
from pilot_source import sha,need,COUNT,FIRST,SPLITS,check
from pilot_pair import read_feature,files
from meta_project import verified
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
HOPS=(1,2,3)
def dump(x):
    return (json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
def init(pins,seed):
    check()
    c=json.loads((HERE/'registration.json').read_bytes())
    b=pins.read_bytes()
    need(sha(b)==c['source_manifest_sha256'])
    need(len(seed)==32 and sha(b'MetaQA-only-audio-v1\0'+seed)==c['mix_commitment'])
    return json.loads(b)
def order(seed,s):
    need(s in ('train','test'))
    idx=[]
    for h in HOPS:
        for j in range(COUNT):
            key=sha256(b'MetaQA-owner-audio-v1\0'+s.encode()+b'\0'+seed+f'{h}:{j}'.encode()).digest()
            idx.append((key,h,j))
    need(len({r[0]for r in idx})==3*COUNT)
    return [(h,j)for _,h,j in sorted(idx)]
def load_index(h,s):
    d=files(h,s)
    need((d/'ready.json').is_file())
    ids=json.loads((d/'indices.json').read_bytes())
    need(len(set(ids))==len(ids)==COUNT and all(type(i)is int and 0<=i<SPLITS[s][h-1]for i in ids))
    return ids
def recheck(catalogue):
    # Recompute archive selection and revalidate every chosen member using
    # locally cached byte ranges only, including the auxiliary dev panel.
    meta=catalogue.read_bytes()
    need(sha(meta)==CAT)
    cat=json.loads(meta)
    def unavailable(*args):raise ValueError('missing cached range')
    prev=data.section;data.section=unavailable
    receipt=Counter()
    try:
        for h,s in data.sources():
            ids=load_index(h,s)
            d=files(h,s)
            n=SPLITS[s][h-1]
            if FIRST[h]==s:
                mp3,amount=data.audio_prefix(cat[f'{h}-hop/audio/audio_mp3.tar.gz'],s,n,[])
            else:mp3={};amount=0
            q=cat[f'{h}-hop/audio/qa_{s}.npz']
            archive=data.central(q,s,n,[])
            picked=list(mp3)+[i for i in sorted(archive,key=lambda i:archive[i][0])if i not in mp3][:COUNT-len(mp3)]
            need(picked==ids)
            for a,b,indexes in data.blocks(archive,ids):
                buf=data.readspan(q,a,b-a,[])
                for i in indexes:
                    npy=data.unpack(buf,a,archive[i]);j=ids.index(i)
                    need(npy==(d/f'{j}.npy').read_bytes())
                    read_feature(npy)
                    receipt['mfcc_valid']+=1
                    if i in mp3:
                        need(mp3[i]==(d/f'{j}.mp3').read_bytes())
                        receipt['mp3_valid']+=1
            receipt['archive_prefix_bytes']+=amount
            receipt['panels']+=1
    finally:
        data.section=prev
    receipt['cached_bytes']=sum(p.stat().st_size for p in (HERE/'sparse').iterdir()if p.is_file())
    need(receipt['mfcc_valid']==7*COUNT)
    return dict(receipt)
def questions(source,pins,h,s):
    # Ignore all post-tab bytes. This stage only needs the visible question.
    raw=verified(source,f'{h}-hop/vanilla/qa_{s}.txt',pins)
    n=0
    for row in raw.splitlines():
        first=row.find(b'\t')
        need(first>0)
        yield row[:first].decode('utf8')
        n+=1
    need(n==SPLITS[s][h-1])
def read_panel(source,pins,h,s):
    idx=load_index(h,s)
    q=list(questions(source,pins,h,s))
    return [(q[i],(files(h,s)/f'{j}.npy').read_bytes())for j,i in enumerate(idx)]
def fields(q,x=None):
    need(q.count('[')==q.count(']')==1)
    left,_,tail=q.partition('[');name,close,right=tail.partition(']')
    need(name and close)
    template=left+'[]'+right
    entity=' '.join(name.casefold().split())
    return dict(text=q,topic=entity,template=template,joint=(entity,template),
                **({'npy':sha(x)}if x is not None else{}))
def coverage(ref,tests):
    # Avoid retaining a copy of the full corpus in memory.
    keys=tuple(tests[0])
    lookup={k:{r[k]for r in tests}for k in keys};seen={k:set()for k in keys}
    total=0
    for f in ref:
        total+=1
        for k in f:
            if f[k] in lookup[k]:seen[k].add(f[k])
    return dict(reference=total,n=len(tests),matches={k:sum(x[k]in seen[k]for x in tests)
                    for k in f})
def leakage(source,pins,panels):
    train={h:[fields(q,x)for q,x in panels[h,'train']]for h in HOPS}
    test={h:[fields(q,x)for q,x in panels[h,'test']]for h in HOPS}
    mixed=sum(train.values(),[]);alltests=sum(test.values(),[])
    def full():return (fields(q)for hop in HOPS for q in questions(source,pins,hop,'train'))
    out={}
    for h,v in test.items():
        out[str(h)]=dict(own=coverage(train[h],v),mixed=coverage(mixed,v),full=coverage(full(),v))
    out['all']=dict(mixed=coverage(mixed,alltests),full=coverage(full(),alltests))
    return out
def archive(rows):
    # NPY payloads copied without recomputation or shape metadata sidecar.
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_STORED)as z:
        for i,(_,raw)in enumerate(rows):
            read_feature(raw)
            zi=zipfile.ZipInfo(f'row_{i:06d}.npy',(1980,1,1,0,0,0))
            zi.create_system=3;zi.external_attr=0o600<<16
            z.writestr(zi,raw)
    result=b.getvalue()
    with zipfile.ZipFile(io.BytesIO(result))as z:
        need(len(z.namelist())==len(rows))
        for i,(_,raw)in enumerate(rows):need(z.read(f'row_{i:06d}.npy')==raw)
    return result
def payloads(panels,seed):
    outputs={}
    for s in ('train','test'):
        rows=[panels[h,s][j]for h,j in order(seed,s)]
        outputs[s+'.npz']=archive(rows)
        if s=='train':outputs['train_questions.jsonl']=b''.join(dump(q)for q,x in rows)
    return outputs
def write(target,b):
    with target.open('xb')as out:
        out.write(b);out.flush();os.fsync(out.fileno())
    need(target.read_bytes()==b)
def panels(source,pins):
    return {(h,s):read_panel(source,pins,h,s)for h in HOPS for s in ('train','test')}
def build(source,pins,catalogue,seed_file,destination,owner):
    seed=seed_file.read_bytes();pins=init(pins,seed)
    audit=recheck(catalogue)
    data=panels(source,pins)
    outputs=payloads(data,seed)
    leaks=leakage(source,pins,data)
    need(not destination.exists() and not owner.exists())
    destination.mkdir(mode=0o700);owner.mkdir(mode=0o700)
    for name,raw in outputs.items():write(destination/name,raw)
    write(owner/'overlap.json',dump(leaks))
    record=dict(plan=data_lock(),source=CAT,code=sha(Path(__file__).read_bytes()),verified=audit,
                panels_without_dev={'train':288,'test':288},
                overlap_sealed_sha256=sha(dump(leaks)),files={k:sha(v)for k,v in outputs.items()})
    write(owner/'receipt.json',dump(record))
    return record
def data_lock():return data.LOCK
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)==7)
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True))
