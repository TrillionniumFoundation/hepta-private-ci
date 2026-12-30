"""Author archive projection. No request, seed or physical selection is
made by the CLI. Explicit owner call only after the protocol is fixed.
"""
from pathlib import Path
import sys,os,json,time,io
import concurrent.futures
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fifth_frame import banks,bounds,arrange,ar,pin,CATS,sha,need
from fifth_draw import draw_bound,encode,once
from pilot_project import archive
from cover521 import numeric
def transfer(req,source,cache,online):
    h,a,b,keys=req
    target=cache/sha(encode((h,a,b)))
    if not target.exists():
        need(online)
        for attempt in range(5):
            try:
                time.sleep(.4)
                raw=ar.section(source[f'{h}-hop/audio/qa_test.npz'],a,b-a)
                need(raw is not None and len(raw)==b-a)
                temp=target.with_suffix('.part');temp.write_bytes(raw);temp.rename(target)
                break
            except (OSError,ValueError,TimeoutError)as e:
                if getattr(e,'code',0)in(401,403,404,429):raise
                time.sleep(2**attempt)
    raw=target.read_bytes()
    need(len(raw)==b-a)
    return {(h,j):ar.unpack(raw,a,m)for j,m in keys}
def project(meta,prev,third,four,owner,public,protocol_sha,mode):
    need(mode in ('plan','run','check'))
    protocol=json.loads(pin(HERE/'fifth_protocol.json',protocol_sha))
    for filename,digest in protocol['scripts'].items():pin(HERE/filename,digest)
    source,meta=banks(meta,prev,third,four)
    if mode=='plan':
        from fifth_frame import inventory
        return inventory(source)
    keys=owner/'physical_rank.json'
    if mode=='run':owner.mkdir(mode=0o700,exist_ok=True)
    else:need(keys.is_file())
    tape=draw_bound(keys,['MetaQA-fifth-schedule-v1',protocol_sha,CATS],bounds(source))
    order,requests=arrange(source,tape)
    rec=dict(protocol=protocol_sha,order=sha(encode(order)),count=len(order),
             chosen_ranges=len(requests),payload_bytes=sum(b-a for h,a,b,_ in requests),
             official_indices=3360,prior_official_intersection=0)
    planned=encode(rec);log=owner/'identity.json'
    if mode=='run':need(once(log,lambda:planned)==planned)
    else:need(log.read_bytes()==planned)
    cache=owner/'pieces'
    if mode=='run':cache.mkdir(mode=0o700,exist_ok=True)
    selected={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
        for v in pool.map(lambda obj:transfer(obj,meta,cache,mode=='run'),requests):selected.update(v)
    need(set(selected)==set(order))
    for b in selected.values():numeric(b)
    raw=archive([(None,selected[k])for k in order])
    rec.update(test=sha(raw),bytes=len(raw))
    if mode=='run':
        public.mkdir(mode=0o700,exist_ok=True)
        need(once(public/'test.npz',lambda:raw)==raw)
        need(once(owner/'projection.json',lambda:encode(rec))==encode(rec))
    else:
        need(pin(public/'test.npz',rec['test'])==raw)
        need((owner/'projection.json').read_bytes()==encode(rec))
    return rec,order
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==9 and sys.argv[-1]=='plan')
    print(json.dumps(project(*map(Path,sys.argv[1:7]),*sys.argv[7:]),sort_keys=True))
