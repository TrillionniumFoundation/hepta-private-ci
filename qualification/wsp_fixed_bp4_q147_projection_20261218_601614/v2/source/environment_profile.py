"""Numerical identity only; no model inputs, Actor, random draws or updates."""
from pathlib import Path
import argparse,ctypes,hashlib,json,os,sys
THREAD_KEYS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')
for key in THREAD_KEYS:os.environ[key]='1'
import numpy as np
import scipy,scipy.optimize
from original import numeric_profile

def identity(path):
    p=Path(path).resolve();h=hashlib.sha256();size=0
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b);size+=len(b)
    return {'path':str(p),'bytes':size,'sha256':h.hexdigest()}

def collect(with_torch=False):
    torch=None
    if with_torch:
        import torch
        torch.set_num_threads(1)
        if torch.get_num_interop_threads()!=1:torch.set_num_interop_threads(1)
        torch.set_default_dtype(torch.float64);torch.use_deterministic_algorithms(True)
    p=numeric_profile(np)
    fe=ctypes.CDLL(None).fegetround;fe.argtypes=[];fe.restype=ctypes.c_int
    if fe()!=0 or sys.float_info.mant_dig!=53:raise ValueError('binary64 round-to-nearest')
    p.update({'scipy':scipy.__version__,'fegetround':0,'python_executable':identity(sys.executable),
              'python_invocation':str(Path(sys.executable).absolute()),
              'float_radix':sys.float_info.radix,'float_mant_dig':sys.float_info.mant_dig})
    system={}
    for line in Path('/proc/self/maps').read_text().splitlines():
        path=line.split()[-1]
        if path.startswith('/') and Path(path).name in ('libc.so.6','libm.so.6'):
            system[Path(path).name]=identity(path)
    if set(system)!={'libc.so.6','libm.so.6'}:raise ValueError('complete libc/libm identity')
    p['system_numeric_images']=system
    if torch is not None:
        d=Path(torch.__file__).resolve().parent
        names=[Path(torch._C.__file__),d/'lib/libtorch_cpu.so',d/'lib/libc10.so']
        p['torch']={'version':torch.__version__,'threads':torch.get_num_threads(),
            'interop_threads':torch.get_num_interop_threads(),'default_dtype':str(torch.get_default_dtype()),
            'deterministic_algorithms':torch.are_deterministic_algorithms_enabled(),
            'cuda_used':False,'images':{f.name:identity(f) for f in names}}
    return p

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--with-torch',action='store_true');args=a.parse_args()
    print(json.dumps(collect(args.with_torch),sort_keys=True),flush=True)
