"""Training-only coverage expansion with bytes minimized over whole archive
records. No train/dev/test answers delivered or used in selection."""
from pathlib import Path
from collections import defaultdict,Counter
import sys,os,hashlib,json,struct,zipfile,io,time,concurrent.futures
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
import numpy as np
import pilot_source as ar
from pilot_project import archive,write,dump
from pilot_source import need,sha
PLAN='80222ace50a81f05a40e924b1004b002f94549bb2be3087e22c46c8042488d20'
def pin(p,h):
    need(p.is_file() and not p.is_symlink())
    raw=p.read_bytes();need(sha(raw)==h)
    return raw
def form(q):
    a,op,b=q.partition('[')
    t,cl,c=b.partition(']')
    need(op and cl and t and q.count('[')==q.count(']')==1)
    return a+'[]'+c
def lock(s):return hashlib.sha256(s.encode('ascii')).digest()
def index(h,v):
    # Central directories are checked in full from cached previous requests.
    prior=ar.section
    def refuse(*a):raise ValueError('missing train index source')
    ar.section=refuse
    try:
        e=ar.central(v,'train',ar.TRAIN[h-1],[])
        last=ar.readspan(v,v['size']-65536,65536,[])
    finally:ar.section=prior
    end=last.rfind(b'PK\x05\x06');need(end>=0)
    m,_,start=struct.unpack_from('<HII',last,end+10)
    if m==65535:
        at=last.rfind(b'PK\x06\x06',0,end);need(at>=0)
        start=struct.unpack_from('<Q',last,at+48)[0]
    physical=sorted((entry[0],i)for i,entry in e.items())
    need(len(e)==ar.TRAIN[h-1]and physical[0][0]==0)
    spans={}
    for rank,(offset,i)in enumerate(physical):
        stop=physical[rank+1][0] if rank+1<len(e) else start
        need(offset<stop<=start)
        _,cz,sz,crc,codec,name=e[i]
        # For these original train data, the gap equals the complete local
        # header plus member with no data descriptor or inter-member padding.
        need(stop-offset==30+len(name)+cz)
        spans[i]=(offset,stop,e[i])
    return spans
def prepare(source,pins,catalogue,templates,baseline):
    c=json.loads(pin(ROOT/'cover_protocol.json',PLAN))
    text=json.loads(pin(pins,c['source']))
    cat=json.loads(pin(catalogue,c['archive_catalogue']))
    allforms=set(pin(templates,c['masks']).decode().splitlines());need(len(allforms)==521)
    old=[json.loads(l)for l in pin(baseline/'train_questions.jsonl',c['prior_text']).splitlines()]
    raw=pin(baseline/'train.npz',c['prior_npz'])
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        need(len(z.namelist())==len(old)==288)
        rows=[(q,z.read(f'row_{i:06d}.npy'))for i,q in enumerate(old)]
    prior={form(q)for q in old};missing=allforms-prior
    need(prior.issubset(allforms)and len(missing)==310)
    best={};seen=Counter();fees=Counter();observed=set()
    for h,n in enumerate(ar.TRAIN,1):
        name=f'{h}-hop/vanilla/qa_train.txt'
        raw=pin(source/name,text[name][1])
        need(len(raw)==text[name][0])
        members=index(h,cat[f'{h}-hop/audio/qa_train.npz'])
        total=0
        for i,b in enumerate(raw.splitlines()):
            stop=b.find(b'\t');need(stop>0)
            q=b[:stop].decode('utf8');t=form(q);observed.add(t);total+=1
            if t in missing:
                lo,hi,entry=members[i]
                key=hi-lo;tie=lock(f'MetaQA-coverage-v1:{h}:{i}')
                seen[t]+=1
                if t not in best or (key,tie)<best[t][:2]:best[t]=(key,tie,h,i,lo,hi,entry,q)
        need(total==n)
    need(observed==allforms and set(best)==missing)
    ordered=sorted(best.values(),key=lambda v:lock(f'MetaQA-cover-order-v1:{v[2]}:{v[3]}'))
    ranges=[];cnt=Counter()
    for j,m in sorted(enumerate(ordered),key=lambda v:(v[1][2],v[1][4])):
        _,_,h,i,left,right,entry,_=m
        cnt[h]+=1
        if ranges and ranges[-1][0]==h and ranges[-1][2]==left and right-ranges[-1][1]<=2_000_000:
            ranges[-1][2]=right;ranges[-1][3].append((j,entry))
        else:ranges.append([h,left,right,[(j,entry)]])
    whole=sum(b-a for h,a,b,v in ranges)
    lower=sum(v[0]for v in ordered)
    need(whole==lower)
    receipt=dict(rule=PLAN,code=sha(Path(__file__).read_bytes()),old_rows=len(rows),old_templates=len(prior),
       extra_rows=len(ordered),extra_by_hop=dict(cnt),projected_rows=len(rows)+len(ordered),templates=521,
       eligible_train_rows=sum(seen.values()),minimum_per_template_support=min(seen.values()),
       selected_commitment=sha(b''.join(f'{v[2]}:{v[3]}\n'.encode()for v in ordered)),
       range_commitment=sha(b''.join(f'{h}:{a}:{b}\n'.encode()for h,a,b,_ in ranges)),
       whole_record_lower_bound=lower,selected_bytes=whole,selected_payload_bytes=sum(v[6][1]for v in ordered),
       requests=len(ranges),adjacent_merges=len(ordered)-len(ranges))
    return cat,rows,ordered,ranges,receipt

def read_range(x,cat,cache,online):
    h,a,b,what=x
    meta=cat[f'{h}-hop/audio/qa_train.npz']
    key=sha((meta['id']+'/'+str(a)+'/'+str(b-a)).encode())
    loc=cache/key
    if not loc.exists():
        need(online)
        for attempt in range(5):
            try:
                time.sleep(.15)
                raw=ar.section(meta,a,b-a)
                need(raw is not None and len(raw)==b-a)
                tmp=loc.with_suffix('.new');tmp.write_bytes(raw);tmp.rename(loc)
                break
            except (OSError,TimeoutError,ValueError)as e:
                if getattr(e,'code',0)in (401,403,404):raise
                time.sleep(2**attempt)
    raw=loc.read_bytes();need(len(raw)==b-a)
    return {j:ar.unpack(raw,a,entry)for j,entry in what}
def numeric(b):
    y=np.load(io.BytesIO(b),allow_pickle=False,max_header_size=1024)
    need(y.ndim==2 and y.shape[1]==20 and y.size>0 and y.dtype.str=='<f8'and np.isfinite(y).all())
    return len(y)
def run(source,pins,catalogue,templates,baseline,dest,mode):
    cat,rows,ordered,ranges,receipt=prepare(source,pins,catalogue,templates,baseline)
    need(mode in ('plan','run','check'))
    if mode=='plan':return receipt
    cache=ROOT/'cover_ranges'
    if mode=='run':cache.mkdir(mode=0o700,exist_ok=True)
    got={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4)as pool:
        jobs=[pool.submit(read_range,r,cat,cache,mode=='run')for r in ranges]
        for j in concurrent.futures.as_completed(jobs):
            got.update(j.result())
    need(len(got)==len(ordered))
    more=[(m[-1],got[i])for i,m in enumerate(ordered)]
    need(len(set(form(q)for q,b in more))==len(more))
    for tag,items in [('old',rows),('additional',more)]:
        lens=[numeric(b)for _,b in items]
        receipt[tag+'_frames']=[min(lens),float(np.median(lens)),max(lens)]
    combined=rows+more
    need(len({form(q)for q,_ in combined})==521)
    items={'train_questions.jsonl':b''.join(dump(q)for q,_ in combined),'train.npz':archive(combined)}
    receipt['files']={k:dict(sha256=sha(b),bytes=len(b))for k,b in items.items()}
    if mode=='run':
        need(not dest.exists())
        dest.mkdir(mode=0o700)
        for k,b in items.items():write(dest/k,b)
    else:
        for k,b in items.items():need((dest/k).read_bytes()==b)
    return receipt
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==8)
    print(json.dumps(run(*map(Path,sys.argv[1:7]),sys.argv[7]),sort_keys=True,indent=2))
