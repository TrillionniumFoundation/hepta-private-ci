"""Root-only bounded metadata observation; no sampler, codec or model call."""
import time
START=time.monotonic()
import argparse,hashlib,json,os,resource,signal,stat,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
import route_contract as C

def expire(*unused):os._exit(124)
signal.signal(signal.SIGALRM,expire);signal.setitimer(signal.ITIMER_REAL,max(.000001,START+30-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
out=Path(a.output)
if out!=C.REMOTE/'CURRENT_ENVIRONMENT.original.json' or out.exists() or not out.parent.is_dir():raise ValueError('Fixed create-only observation')
if sys.version_info[:2]!=(3,12) or sys.executable!=C.PYTHON:raise ValueError('Selected actual Python')
binary=Path(sys.executable).resolve(strict=True);s=binary.stat();h=hashlib.sha256();n=0
if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>64<<20:raise ValueError('Bounded actual binary')
with binary.open('rb') as f:
 while True:
  raw=f.read(1<<20)
  if not raw:break
  n+=len(raw);h.update(raw)
if binary.stat()!=s or n!=s.st_size:raise ValueError('Stable complete interpreter EOF')
import numpy as np
value={'selected_python_path':sys.executable,'resolved_binary_path':str(binary),
    'resolved_binary':{'bytes':n,'sha256':h.hexdigest()},'python_version':sys.version,
    'numpy_version':np.__version__,'numpy_module_path':str(Path(np.__file__).resolve()),
    'old_whole_inventory_equality_asserted':False,
    'installed_environment_is_root_admission_not_new_preparation':True}
raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
try:
 at=0
 while at<len(raw):
  k=os.write(fd,raw[at:]);
  if k<=0:raise OSError('Write progress')
  at+=k
 os.fsync(fd)
finally:os.close(fd)
fd=os.open(out.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
try:os.fsync(fd)
finally:os.close(fd)
if out.read_bytes()!=raw:raise ValueError('Complete observer original readback')
print(json.dumps({'passed':True,'path':str(out),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
                  'model_sampler_codec_calls':0}),flush=True)
os._exit(0)
