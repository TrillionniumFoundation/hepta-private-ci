"""Blind third projection. Physical indices only, no original text or targets
used for sampling or manifest construction. Owner-only, separate order seed."""
from pathlib import Path
import sys,os,hashlib,json
import concurrent.futures
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
if os.environ.get('META_SECOND_HOME'):sys.path.insert(0,os.environ['META_SECOND_HOME'])
from verify_seven import ordered as earlier
from cover521 import pin,numeric
import pilot_source as data
from pilot_source import sha,need
from pilot_project import write,dump,archive
THIRD='64b43b4e00d84d50f2fef4883be2198ac8e3baf9447966d76bbe2a311bf77ab2'
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
def priority(seed,tag,*ids):
    return hashlib.sha256(b'MetaQA-third-'+tag+b'-v1\0'+seed+(':'.join(str(x)for x in ids)).encode('ascii')).digest()
def schedule(catalogue,owner,previous):
    cat=json.loads(pin(catalogue,CAT))
    plan=json.loads(pin(HERE/'third_protocol.json',THIRD))
    seed=(owner/'newseed.bin').read_bytes()
    need(len(seed)==32 and sha(b'MetaQA-third-panel-v1\0'+seed)==plan['order_commitment'])
    old,first=earlier((previous/'secret.bin').read_bytes(),cat)
    banned=set(old)|set(first);need(len(banned)==672)
    blocked={};indices={}
    saved=data.section
    def denied(*args):raise ValueError('missing index')
    data.section=denied
    try:
        for h,n in enumerate(data.TEST,1):
            meta=cat[f'{h}-hop/audio/qa_test.npz']
            index=data.central(meta,'test',n,[])
            ids=sorted(index,key=lambda k:index[k][0]);indices[h]=index
            for b in range(8):
                start=b*n//8;end=(b+1)*n//8
                candidates=[i for i in range(start,end-15)
                            if all((h,j)not in banned for j in ids[i:i+16])]
                need(candidates)
                at=min(candidates,key=lambda i:priority(seed,b'choice',h,b,i))
                for j in ids[at:at+16]:blocked[h,j]=priority(seed,b'mix',h,j)
    finally:data.section=saved
    selected=sorted(blocked,key=blocked.get)
    need(len(selected)==len(set(blocked.values()))==384 and banned.isdisjoint(selected))
    return selected,indices,cat,first,old
def retrieve(selected,indices,cat,online):
    cache=HERE/'third_ranges'
    if online:cache.mkdir(mode=0o700,exist_ok=True)
    pieces=[]
    for h in (1,2,3):
        ids=[j for g,j in selected if g==h]
        for a,b,seq in data.blocks(indices[h],ids):pieces.append((h,a,b,seq))
    def one(req):
        h,a,b,idx=req
        item=cat[f'{h}-hop/audio/qa_test.npz']
        path=cache/sha(f'{h}:{a}:{b}'.encode('ascii'))
        if not path.exists():
            need(online)
            import time
            for attempt in range(5):
                try:
                    time.sleep(.25)
                    buf=data.section(item,a,b-a)
                    need(buf is not None and len(buf)==b-a)
                    tmp=path.with_suffix('.new');tmp.write_bytes(buf);tmp.rename(path)
                    break
                except (ValueError,OSError,TimeoutError)as e:
                    if getattr(e,'code',0)in (401,403,404):raise
                    time.sleep(2**attempt)
        buf=path.read_bytes();need(len(buf)==b-a)
        return {(h,j):data.unpack(buf,a,indices[h][j])for j in idx}
    rows={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
        for block in pool.map(one,pieces):rows.update(block)
    need(set(rows)==set(selected))
    for raw in rows.values():numeric(raw)
    return archive([(None,rows[i])for i in selected])
def project(catalogue,owner,prior,public,mode):
    need(mode in ('run','check'))
    selected,indices,cat,_,_=schedule(catalogue,owner,prior)
    raw=retrieve(selected,indices,cat,mode=='run')
    receipt=dict(plan=THIRD,program=sha(Path(__file__).read_bytes()),
        count=384,disjoint_all_official_indices=True,prior_count=672,order_commitment=sha(dump(selected)),
        projection=sha(raw),selection_uses_text=False)
    if mode=='run':
        need(not public.exists())
        public.mkdir(mode=0o700)
        write(public/'test.npz',raw)
        write(owner/'receipt_third.json',dump(receipt))
    else:
        need(pin(public/'test.npz',receipt['projection'])==raw)
        need((owner/'receipt_third.json').read_bytes()==dump(receipt))
    return receipt
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==6)
    print(json.dumps(project(*map(Path,sys.argv[1:5]),sys.argv[5]),sort_keys=True,indent=2))
