"""Archive completed original bytes only; no target import or numerical work."""
import hashlib,json,os,resource,signal,stat,sys,time,zipfile
from pathlib import Path

ROOT=Path('/home/qian-qi/wsp0b80-development177-safe-ray-proposal-v1')
DEST=ROOT/'Hepta_Original177_Safe_Ray_20261222_0b80.private.zip'
PROTOCOL_SHA='acd5d6de473000fa4369e0487ddaa5ecca446ef8c269191eb416a3e57976c4cb'
MANIFEST_SHA='35824d320cc9f9bae259a73525514e789f3f4c454076384b72d4a5b5c1778a4d'

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def fixed(path,expected):
    need(path.parent.resolve()==path.parent and path.name not in ('','.','..'),'fixed parent')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size==expected['bytes']<=4<<20,'bounded exact extent')
        with os.fdopen(fd,'rb',closefd=False) as f:b=f.read(s.st_size+1)
        e=os.fstat(fd)
        need(all(getattr(s,k)==getattr(e,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable fd')
        need(pin(b)==expected,'fixed bytes SHA');return b
    finally:os.close(fd)

def main():
    start=time.monotonic();os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    need(os.getpriority(os.PRIO_PROCESS,0)>=15,'nice15');signal.alarm(15)
    raw=sys.stdin.buffer.read((64<<10)+1);need(len(raw)<=64<<10,'bounded saved receipt input')
    receipts=json.loads(raw);need(set(receipts)=={'ORIGINAL_REQUEST.json','ORIGINAL_START.json','ORIGINAL_STATUS.json','ORIGINAL_LOG.json'},'exact saved H receipt set')
    sources=fixed(ROOT/'PROTOCOL_FROZEN.json',dict(bytes=7647,sha256=PROTOCOL_SHA))
    protocol=json.loads(sources)
    manifest_raw=fixed(ROOT/'proposal_once/OUTPUT_MANIFEST.json',dict(bytes=23936,sha256=MANIFEST_SHA))
    manifest=json.loads(manifest_raw);need(len(manifest)<256,'bounded completed output set')
    members={'source/PROTOCOL_FROZEN.json':sources,'proposal_once/OUTPUT_MANIFEST.json':manifest_raw}
    for name,ref in protocol['sources'].items():
        need(Path(name).name==name,'source basename');members['source/'+name]=fixed(ROOT/name,ref)
    for ref in protocol['metadata_inputs'].values():
        path=Path(ref['path'])
        if path.parent==ROOT:
            members['source/'+path.name]=fixed(path,{k:ref[k] for k in ('bytes','sha256')})
    for row in manifest:
        name=row['name'];need(Path(name).name==name and 'proposal_once/'+name not in members,'unique output basename')
        members['proposal_once/'+name]=fixed(ROOT/'proposal_once'/name,{k:row[k] for k in ('bytes','sha256')})
    need(sum(len(b) for n,b in members.items() if n.startswith('proposal_once/'))==842124,'complete output extent')
    need({p.name for p in (ROOT/'proposal_once').iterdir()}=={Path(n).name for n in members if n.startswith('proposal_once/')},'complete physical output set')
    for name,text in receipts.items():
        need(type(text) is str,'saved receipt text');members['receipts/'+name]=text.encode()
    need(sum(map(len,members.values()))<=2<<20 and len(members)<300,'complete archive source cap')
    with zipfile.ZipFile(DEST,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,b in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,22,0,0,0));info.external_attr=0o600<<16
            z.writestr(info,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    need(DEST.stat().st_size<=2<<20,'compressed output cap')
    with zipfile.ZipFile(DEST) as z:
        need(set(z.namelist())==set(members) and z.testzip() is None,'all ZIP members and CRC')
        for name,b in members.items():need(z.read(name)==b,'all archive members original byte equality')
    fd=os.open(DEST,os.O_RDONLY|os.O_NOFOLLOW);os.fsync(fd);os.close(fd)
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    result={'complete':True,'path':str(DEST),**pin(DEST.read_bytes()),'members':len(members),
            'original_bytes':sum(map(len,members.values())),'all_member_bytes_equal':True,
            'new_scientific_execution':0,'CPU_after_fsync':time.process_time(),'wall_after_fsync':time.monotonic()-start}
    print(json.dumps(result),flush=True)
    need(time.process_time()<10 and time.monotonic()-start<15,'archive terminal resource gate')

if __name__=='__main__':main()
