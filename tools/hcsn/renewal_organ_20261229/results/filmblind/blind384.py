"""Owner-side selection and projection only. No test answers or topic-based
selection. Raw metadata, indices and trial order never enter any release."""
from pathlib import Path
import sys,os,hashlib,json,io,zipfile,concurrent.futures
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
import numpy as np
from pilot_project import archive,read_panel,load_index,sha,need,questions,write,dump
import pilot_source as data
LOCK='08ffeca1f9ffb1c24a4b6b29b9460cedf0fdd1c09cadb10f3b21bb4949c765b5'
RULES='356d5268c7c0eba04de1649d782dd1ab16e6b657275bf376ef8b06f058bfb8a0'
N=384
def pin(p,expected):
    need(p.is_file()and not p.is_symlink())
    b=p.read_bytes();need(sha(b)==expected)
    return b
def private(owner,pins,catalogue):
    c=json.loads(pin(HERE/'registration384.json',LOCK))
    plan=json.loads(pin(HERE/'score_rules384.json',RULES))
    need(plan['parent_lock']==LOCK)
    seed=(owner/'secret.bin').read_bytes()
    need(len(seed)==32 and sha(b'MetaQA-disjoint-v1\0'+seed)==c['commitment'])
    for name,d in c['source_code_pins'].items():pin(Path(data.__file__).parent/name,d)
    return seed,json.loads(pin(pins,c['pins'])),json.loads(pin(catalogue,c['catalogue']))
def mark(seed,domain,s):
    return hashlib.sha256(b'MetaQA-384-'+domain+b'-v1\0'+seed+s.encode('ascii')).digest()
def pick(seed,h,physical,prior):
    order=[];n=len(physical)
    for b in range(8):
        ranks=range(b*n//8,(b+1)*n//8-15)
        starts=[i for i in ranks if prior.isdisjoint(physical[i:i+16])]
        need(bool(starts))
        pos=min(starts,key=lambda i:mark(seed,b'choice',f'{h}:{b}:{i}'))
        order+=physical[pos:pos+16]
    need(len(set(order))==128 and prior.isdisjoint(order))
    return order
def panel(seed,h,cat):
    q=cat[f'{h}-hop/audio/qa_test.npz']
    entries=data.central(q,'test',data.SPLITS['test'][h-1],[])
    old=set(load_index(h,'test'))
    ids=pick(seed,h,sorted(entries,key=lambda j:entries[j][0]),old)
    found={}
    for start,end,indexes in data.blocks(entries,ids):
        raw=data.readspan(q,start,end-start,[])
        for i in indexes:
            found[h,i]=data.unpack(raw,start,entries[i])
    need(len(found)==128)
    return found
def numeric(b):
    a=np.load(io.BytesIO(b),allow_pickle=False,max_header_size=1024)
    need(a.ndim==2 and a.dtype.str=='<f8'and a.shape[1]==20 and np.isfinite(a).all())
    return sha(a.tobytes())
def reconstruct(source,pinfile,catalogue,owner,online=False):
    seed,pins,cat=private(owner,pinfile,catalogue)
    # Read the older pilot's archive index ranges without modifying its storage.
    previous=data.HERE
    backed=data.cached
    def cache(q,offset,n,account):
        key=sha((q['id']+'/'+str(offset)+'/'+str(n)).encode())
        p=previous/'sparse'/key
        if p.is_file():
            raw=p.read_bytes();need(len(raw)==n);return raw
        if not online:need((HERE/'sparse'/key).is_file())
        return backed(q,offset,n,account)
    data.cached=cache;data.HERE=HERE
    try:
        if online:(HERE/'sparse').mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
            blocks=list(pool.map(lambda h:panel(seed,h,cat),(1,2,3)))
    finally:
        data.HERE=previous;data.cached=backed
    arrays={k:v for b in blocks for k,v in b.items()};need(len(arrays)==N)
    order=sorted(arrays,key=lambda t:mark(seed,b'output',f'{t[0]}:{t[1]}'))
    payload=archive([(None,arrays[t])for t in order])
    prior=set();older_text=set();older_arrays=set();visible={}
    for h in (1,2,3):
        old=load_index(h,'test')
        bank=list(questions(source,pins,h,'test'))
        for i,(q,v)in zip(old,read_panel(source,pins,h,'test'),strict=True):
            prior.add((h,i));older_text.add(q);older_arrays.add(numeric(v))
        visible[h]=bank
    need(prior.isdisjoint(order))
    overlaps=[(visible[h][i] in older_text,numeric(arrays[h,i])in older_arrays)for h,i in order]
    return order,payload,overlaps,pins
def build(source,pinfile,catalogue,owner,public):
    order,b,overlap,pins=reconstruct(source,pinfile,catalogue,owner,True)
    need(not public.exists())
    public.mkdir(mode=0o700)
    write(public/'test.npz',b)
    record=dict(plan=LOCK,rules=RULES,program=sha(Path(__file__).read_bytes()),
                projection=sha(b),order_commitment=sha(dump(order)),prior_official_indices_excluded=True,
                n=N,source_pins=sha(pinfile.read_bytes()))
    write(owner/'receipt384.json',dump(record))
    return record
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==6)
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
