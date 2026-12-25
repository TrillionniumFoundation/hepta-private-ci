"""Read-only current training and small checkpoint inspection; no model import."""
import base64
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import subprocess
import time

ROOT = Path('/home/alex/.local/state/heptatrader/neuron-learning/laya-resident-reset-1791349390533')
BASE = Path('/home/alex/.local/share/heptatrader/laya-runtime/base/e4e9ddf21a7b1903b7acffd8814ad4307bf63a67')
CANDIDATE = ROOT / 'candidates/c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286/artifact'

def identity(s):
    return dict(device=s.st_dev, inode=s.st_ino, size=s.st_size, mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns)

def read_file(path, limit=131072, include_bytes=False):
    record = {'path': str(path)}
    try:
        with path.open('rb') as f:
            before = os.fstat(f.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
                raise ValueError('not regular or above bound')
            raw = f.read(limit + 1)
            after = os.fstat(f.fileno())
        record.update(identity=identity(before), stable_descriptor=identity(before)==identity(after), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        if not record['stable_descriptor']:
            raise ValueError('source changed during read')
        if include_bytes:
            record['base64'] = base64.b64encode(raw).decode('ascii')
        else:
            record['json'] = json.loads(raw)
    except Exception as e:
        record['error'] = type(e).__name__ + ': ' + str(e)
    return record

started = time.monotonic()
out = {'schema':'hepta.wsp.pocket4.current_readonly.v1','observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'atomic_across_files':False}
out['files'] = [read_file(p) for p in [ROOT/'control/status.json', ROOT/'input/status.json', CANDIDATE/'candidate.json', BASE/'base-manifest.json']]
out['adapter'] = read_file(CANDIDATE/'adapter.safetensors', include_bytes=True)
if 'base64' in out['adapter']:
    raw = base64.b64decode(out['adapter']['base64'])
    n = struct.unpack('<Q', raw[:8])[0]
    h = json.loads(raw[8:8+n])
    tensors=[]
    for name, spec in h.items():
        if name=='__metadata__': continue
        a,b=spec['data_offsets']; data=raw[8+n+a:8+n+b]
        count=math.prod(spec['shape']); dtype=spec['dtype']
        if dtype=='F32': values=[x[0] for x in struct.iter_unpack('<f',data)]
        elif dtype=='F16': values=[x[0] for x in struct.iter_unpack('<e',data)]
        else: values=[]
        finite=all(math.isfinite(x) for x in values)
        tensors.append(dict(name=name,shape=spec['shape'],dtype=dtype,count=count,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),decoded=len(values),finite=finite,min=min(values) if values else None,max=max(values) if values else None,l2=math.sqrt(math.fsum(x*x for x in values)) if values and finite else None))
    out['adapter']['tensors']=tensors
    out['adapter']['tensor_elements']=sum(x['count'] for x in tensors)
try:
    with (BASE/'model.safetensors').open('rb') as f:
        before=os.fstat(f.fileno()); headlen=struct.unpack('<Q',f.read(8))[0]
        if not 0 < headlen <= 1048576: raise ValueError('header bound')
        header=f.read(headlen); directory=json.loads(header)
        temp=directory['temperature']; a,b=temp['data_offsets']; f.seek(8+headlen+a); temp_raw=f.read(b-a)
        after=os.fstat(f.fileno())
    out['base_header']={'identity':identity(before),'stable_descriptor':identity(before)==identity(after),'header_bytes':headlen,'header_sha256':hashlib.sha256(header).hexdigest(),'tensors':len([x for x in directory if x!='__metadata__']),'tensor_elements':sum(math.prod(v['shape']) for k,v in directory.items() if k!='__metadata__'),'temperature':{'spec':temp,'hex':temp_raw.hex(),'values':list(struct.unpack('<3f',temp_raw))},'whole_base_sha_recomputed':False}
except Exception as e: out['base_header']={'error':type(e).__name__+': '+str(e)}
out['processes']=[]
for p in Path('/proc').iterdir():
    if not p.name.isdigit(): continue
    try:
        if p.stat().st_uid != os.getuid(): continue
        args=(p/'cmdline').read_bytes().split(b'\0')
        decoded=[x.decode('utf8','replace') for x in args if x]
        modules=[x for x in decoded[1:] if (x.startswith('historical_training.') or x.startswith('laya_cell.')) and len(x)<160]
        if modules:
            out['processes'].append({'pid':int(p.name),'executable':Path(decoded[0]).name,'modules':modules,'start_ticks':(p/'stat').read_text().rsplit(')',1)[1].split()[19]})
    except (OSError,ValueError,IndexError): pass
out['process_matching_scope']='same-UID, explicit historical_training.* and laya_cell.* arguments; instantaneous'
out['memory_pressure']=Path('/proc/pressure/memory').read_text()
out['memory_kib']={line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith(('MemAvailable:','MemTotal:','SwapFree:','SwapTotal:'))}
try:
    p=subprocess.run(['systemctl','--user','list-units','--all','--no-pager','--no-legend','--plain','heptatrader*'],capture_output=True,text=True,timeout=8)
    out['units']={'returncode':p.returncode,'stdout':p.stdout[:16000],'stderr':p.stderr[:1000]}
except Exception as e: out['units']={'error':type(e).__name__+': '+str(e)}
out['wall_seconds']=time.monotonic()-started
out['model_forwards']=0
out['gradient_updates']=0
out['checkpoint_writes']=0
print(json.dumps(out,sort_keys=True,allow_nan=False))
