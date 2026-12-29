"""Future one-shot metadata qualification on the same owned T4. No ML imports.

This source does not authorize or submit itself. The existing UNKNOWN cloud
job must first reach a formally reconciled state; no runtime is replaced.
"""
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time

SOURCES=('__init__.py','audio_utils.py','models/auto/feature_extraction_auto.py',
 'models/embedding_gemma2/modeling_embedding_gemma2.py',
 'models/embedding_gemma2/processing_embedding_gemma2.py',
 'models/embedding_gemma2/video_processing_embedding_gemma2.py',
 'models/gemma4/feature_extraction_gemma4.py','processing_utils.py',
 'video_processing_utils.py','video_utils.py')
VERSIONS={'torch':'2.14.1+cu130','torchvision':'0.29.1+cu130','transformers':'5.24.1',
 'numpy':'2.4.6','safetensors':'0.8.0','accelerate':'1.16.0','pillow':'13.0.0'}
PYTHON_IDENTITY={'executable':'/usr/bin/python3','path':'/usr/bin/python3.13','bytes':6536120,
 'sha256':'dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f',
 'version':'3.13.18'}

def main():
    os.umask(0o077)
    for kind,soft,hard in ((resource.RLIMIT_CPU,20,25),(resource.RLIMIT_AS,768<<20,768<<20),
                           (resource.RLIMIT_FSIZE,8<<20,8<<20),(resource.RLIMIT_NOFILE,64,64)):
        a,b=resource.getrlimit(kind);bound=hard if b==resource.RLIM_INFINITY else min(b,hard)
        resource.setrlimit(kind,(min(soft,bound),bound))
    start=time.monotonic();errors=[];sources={};originals={};packages={}
    def check():
        if time.monotonic()-start>=45:raise TimeoutError('Metadata work boundary')
    def read(p,cap):
        check();p=Path(p)
        if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('Nonsymlink source')
        with p.open('rb') as f:
            a=os.fstat(f.fileno());raw=f.read(cap+1);b=os.fstat(f.fileno())
        fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or len(raw)!=a.st_size or len(raw)>cap or any(getattr(a,k)!=getattr(b,k) for k in fields):
            raise ValueError('Whole stable bounded source')
        return raw,{'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    report={'schema':'ndu.gpu-encoder.environment-qualification.v1','passed':False,
      'approval':'observation-only-root-lock-still-required','observed_only':True,
      'python':None,'versions':{},'all_distributions':packages,'transformers_sources':sources,
      'source_originals':originals,'errors':errors,'model_imports':0,'model_loads':0,
      'model_weight_bytes_read':0,'target_reads':0,'media_reads':0,'network_calls_from_probe':0}
    try:
        _raw,python=read(Path(sys.executable).resolve(),16<<20)
        report['python']={**python,'executable':sys.executable,'version':platform.python_version()}
        if report['python']!=PYTHON_IDENTITY:
            raise ValueError('Observed invocation/resolved binary differs; preserve original, revise source separately')
        for dist in metadata.distributions():
            check();name=dist.metadata['Name'].lower().replace('_','-').replace('.','-')
            if name in packages:raise ValueError('Duplicate normalized distribution')
            packages[name]=dist.version
        report['versions']={k:metadata.version(k) for k in VERSIONS}
        tf=Path(metadata.distribution('transformers').locate_file('transformers'))
        for name in SOURCES:
            raw,pin=read(tf/name,1<<20);sources[name]={k:pin[k] for k in ('bytes','sha256')}
            originals[name]=raw.decode('utf8')
        if platform.python_version()!='3.13.18' or report['versions']!=VERSIONS:
            raise ValueError('New GPU version plan differs; preserve observation and revise source separately')
        report['passed']=True
    except BaseException as exc:errors.append({'type':type(exc).__name__,'message':str(exc)})
    raw=(json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if len(raw)>4<<20:raise ValueError('Full environment artifact exceeds declared bound')
    path=Path('GPU_ENVIRONMENT_QUALIFICATION.json')
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=raw:raise OSError('Full observation readback')
    print(json.dumps({'passed':report['passed'],'complete_source_files':len(sources),
        'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'model_loads':0}),flush=True)
    if not report['passed']:raise SystemExit(2)

if __name__=='__main__':main()
