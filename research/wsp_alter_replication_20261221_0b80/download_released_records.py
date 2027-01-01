"""Bounded retrieval of the fixed public Table II records; never runs an evaluator."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import time
import urllib.request

def main(manifest):
    resource.setrlimit(resource.RLIMIT_CPU,(20,25))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024*1024,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.nice(15);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.alarm(120)
    start,cpu=time.monotonic(),time.process_time()
    root=Path('/tmp/wsp0b80-alter-table2-release-v1')
    if shutil.disk_usage(root.parent).free<512*1024*1024:raise RuntimeError('DISK_LOW')
    root.mkdir(mode=0o700)
    with (root/'MANIFEST_FROZEN.json').open('x') as out:
        json.dump(manifest,out,sort_keys=True);out.write('\n');out.flush();os.fsync(out.fileno())
    if not len(manifest['files'])<64 or sum(x['size'] for x in manifest['files'])!=manifest['total_bytes']:
        raise ValueError('MANIFEST')
    for item in manifest['files']:
        parts=Path(item['path']).parts
        if item['type']!='file' or any(p in ('..','.') for p in parts) or Path(item['path']).is_absolute():
            raise ValueError('PATH')
        (root/item['path']).parent.mkdir(parents=True,exist_ok=True)
    def fetch(item):
        url='https://huggingface.co/datasets/lzrbit/ALTER/resolve/'+manifest['revision']+'/'+item['path']
        expected=item['size'];n=0;sha=hashlib.sha256();git=hashlib.sha1(b'blob '+str(expected).encode()+b'\0')
        temporary=root/(item['path']+'.partial')
        with urllib.request.urlopen(url,timeout=12) as response,temporary.open('xb') as out:
            while True:
                block=response.read(min(65536,expected+1-n))
                if not block:break
                n+=len(block)
                if n>expected:raise ValueError('FILE_SIZE_CAP:'+item['path'])
                sha.update(block);git.update(block);out.write(block)
            out.flush();os.fsync(out.fileno())
        if n!=expected:raise ValueError('SHORT_READ:'+item['path'])
        if 'lfs' in item:
            if sha.hexdigest()!=item['lfs']['oid']:raise ValueError('LFS_IDENTITY')
        elif git.hexdigest()!=item['oid']:raise ValueError('GIT_BLOB_IDENTITY:'+item['path'])
        os.rename(temporary,root/item['path'])
        return dict(path=item['path'],bytes=n,sha256=sha.hexdigest(),git_blob=git.hexdigest())
    results=[];errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(fetch,item):item for item in manifest['files']}
        for future in concurrent.futures.as_completed(futures):
            item=futures[future]
            try:results.append(future.result())
            except BaseException as error:errors.append(dict(path=item['path'],error_type=type(error).__name__,error=str(error)))
    result=dict(event=manifest['event'],status='PASS' if not errors else 'FAILED',files=sorted(results,key=lambda x:x['path']),
                errors=errors,total_bytes=sum(x['bytes'] for x in results),cpu_seconds=time.process_time()-cpu,
                wall_seconds=time.monotonic()-start,scientific_evaluations=0,model_forwards=0,training_steps=0)
    with (root/'DOWNLOAD_RESULT.json').open('x') as out:
        json.dump(result,out,sort_keys=True);out.write('\n');out.flush();os.fsync(out.fileno())
    summary={k:v for k,v in result.items() if k!='files'};summary['file_count']=len(results)
    print(json.dumps(summary,sort_keys=True))
    if errors:raise SystemExit(1)

