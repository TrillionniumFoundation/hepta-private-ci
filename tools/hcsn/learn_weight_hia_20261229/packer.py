"""Q48-native materialization, scalar IEEE-754 checks and interpreter/native cross-tests."""
import ctypes as C
from hashlib import sha256
import math
from pathlib import Path
import random
import struct
import subprocess
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_weight_hia_20261229'
TR=HERE.parent/'learn_transfer_20261229'
REF=HERE.parents[2]/'research/hcsn_learn_transfer_20261229/RESULT.json'
sys.path.insert(0,str(TR))
from transport import HIA,LANES,Q,FLAGS,check,sha,np

PLAN='0fecefc748ded10f0d3ad8f3c9b7c44af01aaa729fe547c13ed8a80493a021aa'
PARENT='d6d5f90029d6ffdd876cf2ddaaaf5f3becf1074bf13142dfa78101e63320ca44'
PROGRAM='704e2b616bff4ee2703ec7559ef4257d5e60fed185f4386038ecd453cd8720e8'
BASE=1<<24
B=1<<61
GRID=2*B
BIAS=1<<64
ERROR=1<<32


def split(x):
    hi,lo=divmod(BIAS+x,BASE)
    return lo,hi


def exact(x):
    if x==0:return 0
    n=abs(x)
    pos=n.bit_length()-1
    if pos<=23:
        m=n<<(23-pos)
    else:
        d=1<<(pos-23)
        m,tail=divmod(n,d)
        if tail*2>d or (tail*2==d and m%2==1):m+=1
    return ((pos+64)<<23)+m+((1<<31) if x<0 else 0)


def evidence(native,program):
    from hepta.hia_program_runtime import execute_program
    rng=random.Random(622448)
    tests=[]
    for i in range(63):
        for x in ((1<<i)-1,1<<i,(1<<i)+1):
            if x<=GRID:
                tests.extend([x,-x])
    ties=0
    for i in range(24,62):
        drop=i-23
        for m in ((1<<23),(1<<23)+1,(1<<24)-1):
            x=(m<<drop)+(1<<(drop-1))
            tests.extend([x,-x])
            ties+=2
    tests.extend([0,B,-B,GRID,-GRID])
    valid=len(tests)
    pairs=[]
    for x in tests:
        a=max(-B,min(B,x))
        pairs.append((a,x-a))
    pairs.extend((rng.randint(-B,B),rng.randint(-B,B)) for _ in range(4096))
    digest=sha256()
    runs=ticks=0
    def probe(words,want,vm):
        nonlocal runs,ticks
        got=native(*words)
        check(got==want,'packing')
        if vm:
            result=execute_program(program,'pack_weight',list(words),max_steps=1024,max_heap_bytes=0,max_call_depth=1)
            check(result['status']=='returned' and result['values']==[want],'interpreter')
            runs+=1
            ticks+=result['steps']
        digest.update(struct.pack('<5Q',*words,got))
    for j,(x,y) in enumerate(pairs):
        probe((*split(x),*split(y)),exact(x+y),j<valid or j%32==0)
    invalid=[(BASE,1<<40),(0,0),(0,BIAS-1),split(B+1),split(-B-1)]
    for pair in invalid:
        for v in [(*pair,*split(0)),(*split(0),*pair)]:probe(v,ERROR,True)
    return dict(accepted=len(pairs),ties=ties,invalid=len(invalid)*2,vm_runs=runs,vm_steps=ticks,
                transcript=digest.hexdigest())


def state_masses(beta):
    check(beta.shape==(3,LANES,8) and np.max(abs(beta).sum(axis=-1))<.250000001,'cap')
    values=np.rint(np.abs(beta)*Q).astype('<u8')
    weights=np.ones((3,LANES,12),dtype='<u8')
    weights[:,:,:8]=np.maximum(1,values)
    weights[:,:,-1]=Q-weights[:,:,:-1].sum(axis=-1)
    signs=np.zeros((3,LANES,12),'i1')
    signs[:,:,:8]=np.sign(beta).astype('i1')
    check(np.min(weights)>0 and np.all(weights.sum(axis=-1)==Q),'mass')
    return weights,signs


class Native:
    def __init__(self,repo,folder):
        from tools.hcsn.analytic_q42_20261229.evaluate import build
        from hepta.hia_program import verify_program
        from hepta.hia_agent_assembly import assemble_program
        check(sha((HERE/'pack.hepta').read_bytes())==PROGRAM,'program')
        self.api=HIA(repo,folder)
        self.owner,self.artifact=build(HERE/'pack.hepta',folder/'pack.so')
        self.program=verify_program(assemble_program((HERE/'pack.hepta').read_bytes()))
        check(self.program.sha256==self.artifact['core_sha256'],'verified source')
        self.word=self.owner.pack_weight
        self.word.argtypes=[C.c_uint64]*4
        self.word.restype=C.c_uint64
        location=folder/'bridge.so'
        subprocess.run(['g++',*FLAGS,'-shared','-fPIC',str(HERE/'bridge.cpp'),str(TR/'transport.cpp'),
                        str(TR.parent/'learn_sizes_20261229/roll.cpp'),'-o',str(location)],check=True)
        self.bridge=C.CDLL(str(location))
        self.generate=self.bridge.materialize
        self.generate.restype=C.c_int
        self.generate.argtypes=[C.c_void_p,C.c_void_p,C.c_int,C.c_int]+[C.c_void_p]*7
        self.proof=self.bridge.proof
        self.proof.restype=C.c_double
        self.proof.argtypes=[C.c_void_p]*3+[C.c_int]*2

    def materialize(self,U,D,fixed,extra,signs):
        n=len(U)
        check(U.shape==D.shape==(n,12) and fixed.shape==(LANES,12) and
              extra.shape==signs.shape==(3,LANES,12),'shapes')
        for a,dtype in [(U,'<i8'),(D,'<i8'),(fixed,'<u8'),(extra,'<u8'),(signs,'i1')]:
            check(a.dtype==np.dtype(dtype) and a.flags.c_contiguous,'storage')
        allocation=np.full(3*LANES*(n+1)+32,0xacacacac,dtype='<u4')
        output=allocation[16:-16].reshape(3,LANES,n+1)
        fixedgrid=np.empty((3,LANES,n),dtype='<i8')
        status=self.generate(self.api.dot,self.word,n,LANES,U.ctypes.data,D.ctypes.data,fixed.ctypes.data,
                             extra.ctypes.data,signs.ctypes.data,output.ctypes.data,fixedgrid.ctypes.data)
        check(status==0,'native product status '+str(status))
        check(np.all(allocation[:16]==0xacacacac) and np.all(allocation[-16:]==0xacacacac),'allocation')
        return output.view('<f4'),fixedgrid
