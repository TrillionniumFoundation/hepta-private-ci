from pathlib import Path
import sys
HERE2=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE2.parent/'gate'))
from cover import *
def library(folder,check=True):
    f=Path(folder)/'dual.so'
    cmd=['g++','-std=c++17','-fPIC','-shared','-O3',str(HERE2/'dual.cpp'),'-o',str(f)]
    if check:cmd[1:1]=['-fsanitize=undefined','-fno-sanitize-recover=all']
    subprocess.run(cmd,check=True)
    lib=ctypes.CDLL(str(f))
    vec=lambda shape:np.ctypeslib.ndpointer(dtype=np.int64,shape=shape,flags='C_CONTIGUOUS')
    lib.joint.argtypes=[vec((240,13)),vec((7,)),ctypes.c_int,vec((79,3)),ctypes.c_int64,ctypes.c_int,vec((6,)),vec((319,2)),ctypes.c_int]
    lib.joint.restype=None
    return lib
def run(lib,data,fit,mode,radius,window,bands=None,protect=False):
    count=np.zeros(7,'i8')
    sample=np.zeros(6,'i8')
    if bands is None:bands=np.zeros((319,2),dtype="i8")
    lib.joint(data,count,mode,fit,radius,window,sample,bands,int(protect))
    if not count[-1]:assert 2*count[1:6].sum()==1+count[0]
    return count.tolist(),sample/K
