"""Bounded, read-only metadata recovery for exactly two existing requests."""
import hashlib, json, os, re, stat, time
from pathlib import Path
REGISTRY=Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs')
OUTPUT=Path('/home/qian-qi/work/ndu-cloud-current-readonly-qiqian-29c21622-20261227-v1/metadata_recovery')
KEYS=tuple('ndu-cloud-current-readonly-qiqian-'+p+'-29c21622-20261227-v1' for p in ('colab','kaggle'))
def save(name,obj,raw=False):
    data=obj if raw else (json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
    with (OUTPUT/name).open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    return dict(path=str(OUTPUT/name),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def keys(v):
    stack=[(v,0)];found=set();n=0
    while stack:
        v,d=stack.pop();n+=1
        if n>10000 or d>32:raise ValueError('metadata graph bound')
        if isinstance(v,dict):
            if v.get('idempotency_key') in KEYS:found.add(v['idempotency_key'])
            stack.extend((w,d+1) for w in v.values())
        elif isinstance(v,list):stack.extend((w,d+1) for w in v)
    return sorted(found)
def main():
    start=time.monotonic();OUTPUT.mkdir(mode=0o700,parents=True,exist_ok=False)
    save('ENVIRONMENT_BEFORE.json',dict(job_id=os.environ.get('HEPTA_RUNTIME_JOB_ID'),new_cloud_calls=0))
    r=dict(schema='repo-audit.two-cloud-request-metadata-recovery.v1',registry=str(REGISTRY),exact_keys=KEYS,id_time_window_ms=[1798356351874,1798356463514],entries_seen=0,candidates=[],json_files_read=0,bytes_read=0,matches=[],errors=[],limited_by=None,no_absence_claim=True,new_cloud_calls=0)
    try:
        with os.scandir(REGISTRY) as entries:
            for e in entries:
                r['entries_seen']+=1
                if r['entries_seen']>32768:r['limited_by']='entry_cap';break
                if time.monotonic()-start>20:r['limited_by']='deadline';break
                if not re.fullmatch(r'[0-9a-f]{11,16}(?:-[0-9a-f]+){2,}',e.name):continue
                if not 1798356351874<=int(e.name.split('-')[0],16)<=1798356463514 or not e.is_dir(follow_symlinks=False):continue
                if len(r['candidates'])>=128:r['limited_by']='candidate_cap';break
                r['candidates'].append(e.name)
                with os.scandir(e.path) as members:
                    for m in members:
                        if time.monotonic()-start>20:r['limited_by']='deadline';break
                        name=m.name.lower()
                        if not name.endswith('.json') or any(s in name for s in ('environment','stdin','token','password','secret','credential','auth')) or not m.is_file(follow_symlinks=False):continue
                        if r['json_files_read']>=512:r['limited_by']='file_cap';break
                        fd=os.open(m.path,os.O_RDONLY|os.O_NOFOLLOW)
                        try:
                            a=os.fstat(fd)
                            if not stat.S_ISREG(a.st_mode) or a.st_size>262144:continue
                            if r['bytes_read']+a.st_size>4194304:r['limited_by']='byte_cap';break
                            with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(262145)
                            b=os.fstat(fd)
                        finally:os.close(fd)
                        r['json_files_read']+=1;r['bytes_read']+=len(raw)
                        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns) or len(raw)!=a.st_size:
                            r['errors'].append(dict(path=m.path,error='changed'));continue
                        try:found=keys(json.loads(raw))
                        except (ValueError,TypeError,RecursionError) as ex:r['errors'].append(dict(path=m.path,error=type(ex).__name__));continue
                        if found:r['matches'].append(dict(job_directory=e.name,original_path=m.path,matched_keys=found,retained=save('MATCH_%03d.original.json'%len(r['matches']),raw,True)))
                if r['limited_by']:break
    except OSError as ex:r['errors'].append(dict(type=type(ex).__name__,errno=ex.errno))
    r['wall_seconds']=time.monotonic()-start
    print(json.dumps(dict(result=save('RESULT.json',r),matches=len(r['matches']),limited_by=r['limited_by'],new_cloud_calls=0)),flush=True)
if __name__=='__main__':main()
