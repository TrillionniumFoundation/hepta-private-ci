"""Archive completed original five-arm evidence; zero new science."""
from pathlib import Path
import hashlib,json,os,resource,signal,stat,sys,time,zipfile
ROOT=Path('/tmp/wsp601614-bp4-pair-fresh128-20261218-v1')
PROTOCOL='c10cc650012f76e430616e2de360b1eea0c11d52ab9a8ad4141fce657330ddaf'
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def write(path,obj):
    with path.open('xb') as f:f.write((json.dumps(obj,sort_keys=True,indent=2)+'\n').encode());f.flush();os.fsync(f.fileno())
def main():
    start=time.monotonic();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(60,60));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_FSIZE,(268435456,268435456))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def timeout(*_):raise TimeoutError('archive wall90s')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(90)
    if sha(ROOT/'PROTOCOL_FROZEN.json')!=PROTOCOL:raise ValueError('original protocol')
    execution=json.loads((ROOT/'EXECUTION_RECEIPT.json').read_bytes())
    if execution['protocol_sha256']!=PROTOCOL or not execution['no_retry']:raise ValueError('completed original supervisor receipt')
    source=ROOT/'ARCHIVE_EXPORT_SOURCE.py'
    with source.open('xb') as f:f.write(Path(__file__).read_bytes());f.flush();os.fsync(f.fileno())
    write(ROOT/'ARCHIVE_EXPORT_CLAIM.json',{'pid':os.getpid(),'protocol_sha256':PROTOCOL,'original_science_returncode':execution['returncode'],'Actor':0,'DP':0,'solver':0,'training':0,'entropy':0,'automatic_retry':False})
    files=[]
    for p in sorted(ROOT.rglob('*')):
        if p.is_dir():continue
        s=p.lstat()
        if not stat.S_ISREG(s.st_mode):raise ValueError('regular archive source only')
        rel=str(p.relative_to(ROOT));d=sha(p);end=p.stat()
        if (s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(end.st_ino,end.st_size,end.st_mtime_ns,end.st_ctime_ns):raise ValueError('source changed during archive read')
        files.append({'path':rel,'bytes':s.st_size,'sha256':d})
    write(ROOT/'ALL_EVIDENCE_MANIFEST.json',{'schema':'five-endpoint-fresh128-all-evidence-v1','protocol_sha256':PROTOCOL,'files':files,'manifest_excludes_itself':True,'original_science_returncode':execution['returncode'],'new_science':False})
    critical=[x for x in files if not x['path'].startswith(('run/worlds/','run/progress/','run/world_scratch/'))]
    outputs={}
    for label,items in [('critical',critical),('complete',files)]:
        dest=Path(str(ROOT)+'.'+label+'.private.zip')
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for item in items:z.write(ROOT/item['path'],item['path'])
            z.write(ROOT/'ALL_EVIDENCE_MANIFEST.json','ALL_EVIDENCE_MANIFEST.json')
        with zipfile.ZipFile(dest) as z:
            if z.testzip() is not None:raise ValueError('archive CRC')
            for item in items:
                raw=z.read(item['path'])
                if len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:raise ValueError('archive content identity')
        outputs[label]={'path':str(dest),'bytes':dest.stat().st_size,'sha256':sha(dest),'original_files':len(items),'manifest_included':True}
        print(json.dumps({'stage':label,**outputs[label]}),flush=True)
    receipt={'schema':'five-endpoint-fresh128-archive-receipt-v1','status':'COMPLETE','outputs':outputs,'wall_seconds':time.monotonic()-start,'CPU_seconds':time.process_time()-cpu,'Actor':0,'DP':0,'solver':0,'backward':0,'entropy':0,'new_worlds':0}
    write(ROOT/'ARCHIVE_EXPORT_RECEIPT.json',receipt);signal.alarm(0);print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()
