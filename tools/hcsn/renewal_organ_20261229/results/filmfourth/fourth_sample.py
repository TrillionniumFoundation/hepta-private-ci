"""Fresh fourth MetaQA owner projection. No label imports, no examples or
file names in output beyond the rolled-up commitments."""
from pathlib import Path
import sys,os,hashlib,json,time,io,zipfile,zlib,concurrent.futures
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key in ('META_THIRD_HOME','METAPILOT_HOME'):
    if os.environ.get(key):sys.path.insert(0,os.environ[key])
from observer_audit import reproduce,sha,pin,need,PILOT
from pilot_project import archive,dump
import pilot_source as src
RULE='e9f473ee93e121915be5ceda637a94d2210c1cd8bf9160ee1ea7c3df07be91a6'
def priority(seed,kind,*indices):
    key=b'MetaQA-4-'+kind+b'-v1\0'+seed+b':'.join(str(i).encode('ascii')for i in indices)
    return hashlib.sha256(key).digest()
def table(meta,prior,third,owner):
    import observer_audit as previous
    rule=json.loads(pin(HERE/'fourth_protocol.json',RULE))
    pin(Path(previous.__file__),rule['previous_code'])
    cat=json.loads(pin(meta,rule['catalogue']))
    seed=(owner/'salt.bin').read_bytes()
    need(len(seed)==32 and sha(b'MetaQA-4-panel-v1\0'+seed)==rule['seed_commitment'])
    earlier=reproduce(meta,prior,third/'owner',third/'third_blind')[0]
    excluded=set().union(*map(set,earlier))
    need(len(excluded)==1056)
    selected=[];which={};pending=[];size=0
    saved=src.section
    def offline(*a):raise ValueError('cached central directory required')
    src.section=offline
    try:
        for h,n in enumerate(src.TEST,1):
            obj=cat[f'{h}-hop/audio/qa_test.npz']
            members=src.central(obj,'test',n,[])
            order=sorted(members,key=lambda j:members[j][0])
            for group in range(16):
                a=group*n//16;b=(group+1)*n//16
                candidates=(j for j in range(a,b-15)
                       if all((h,m)not in excluded for m in order[j:j+16]))
                at=min(candidates,key=lambda j:priority(seed,b'select',h,group,j))
                ids=order[at:at+16]
                for i in ids:
                    selected.append((h,i))
                    which[h,i]=(h-1)*16+group
                for lo,hi,idx in src.blocks(members,ids):
                    size+=hi-lo
                    pending.append((obj,h,lo,hi,{i:members[i]for i in idx}))
    finally:src.section=saved
    selected.sort(key=lambda x:priority(seed,b'order',*x))
    need(len(set(selected))==len(selected)==768 and excluded.isdisjoint(selected))
    blocks=[which[x]for x in selected]
    need(len(set(blocks))==48 and all(blocks.count(j)==16 for j in range(48)))
    receipt=dict(rule=RULE,program=sha(Path(__file__).read_bytes()),
          rows=len(selected),hops=[256]*3,physical_blocks=48,earlier=1056,
          total_distinct_official_indices=1824,duplicate_official_indices=0,
          planned_request_count=len(pending),planned_payload_bytes=size,
          order_commitment=sha(dump(selected)),block_commitment=sha(dump(blocks)),
          range_commitment=sha(dump([(h,a,b)for _,h,a,b,_ in pending])))
    return receipt,selected,blocks,pending
def retrieve(requests,online):
    cache=HERE/'ranges'
    if online:cache.mkdir(mode=0o700,exist_ok=True)
    def one(obj):
        meta,h,a,b,index=obj
        loc=cache/sha(dump((h,a,b)))
        if not loc.exists():
            need(online)
            for attempt in range(5):
                try:
                    time.sleep(.4)
                    fetched=src.section(meta,a,b-a)
                    need(fetched and len(fetched)==b-a)
                    tmp=loc.with_suffix('.new');tmp.write_bytes(fetched);tmp.rename(loc)
                    break
                except (ValueError,OSError,TimeoutError)as exc:
                    if getattr(exc,'code',0)in(401,403,404,429):raise
                    time.sleep(2**attempt)
        packed=loc.read_bytes();need(len(packed)==b-a)
        return {(h,i):src.unpack(packed,a,v)for i,v in index.items()}
    out={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
        for got in pool.map(one,requests):out.update(got)
    need(len(out)==768)
    for raw in out.values():
        arr=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=1024)
        need(arr.ndim==2 and len(arr)>0 and arr.shape[1]==20 and arr.dtype.str=='<f8'and np.isfinite(arr).all())
    return out
def project(meta,prior,third,owner,public,mode):
    receipt,selected,blocks,req=table(meta,prior,third,owner)
    need(mode in ('plan','run','check'))
    if mode=='plan':return receipt
    rows=retrieve(req,mode=='run')
    payload=archive([(None,rows[key])for key in selected])
    receipt.update(projection=sha(payload),bytes=len(payload))
    if mode=='run':
        need(not public.exists()and not(owner/'receipt_fourth.json').exists())
        public.mkdir(mode=0o700);(public/'test.npz').write_bytes(payload)
        (owner/'receipt_fourth.json').write_bytes(dump(receipt))
    else:
        need(pin(public/'test.npz',receipt['projection'])==payload)
        need((owner/'receipt_fourth.json').read_bytes()==dump(receipt))
    return receipt
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==7)
    print(json.dumps(project(*map(Path,sys.argv[1:6]),sys.argv[-1]),sort_keys=True,indent=2))
