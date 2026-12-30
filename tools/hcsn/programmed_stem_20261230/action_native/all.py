"""Materialize the actual HIA program as ELF twice before running the independent C enumerator."""
from pathlib import Path
import sys,json,ctypes as ct,os,subprocess,tempfile,time
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from probe import sha,ensure,prepare
I=D.parent/'action_integer'
sys.path.insert(0,str(I))
import split
from reader import descriptors
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
class Stats(ct.Structure):
    _fields_=[(k,ct.c_uint64) for k in ['items','sum','sum2']]+[(k,ct.c_uint32) for k in ['low','high']]
    def __init__(self):super().__init__(0,0,0,0xffffffff,0)
    def collect(self):
        return {k:int(getattr(self,k)) for k,_ in self._fields_}

def bind(deps,tmp):
    p,n=prepare(deps)
    parts=split.produce()
    refs=json.loads((I/'CHECK.json').read_bytes())
    receipt={}
    fn={}
    images=[]
    for key in ['',*split.PARTS]:
        def encoded(s):return parts[key+s].encode() if key else (I/(s+'.json')).read_bytes()
        tests=encoded('workload')
        cases=json.loads(tests)['cases']
        for variant in ['base','shared']:
            objname=key+variant
            src=encoded(variant)
            refs_by_name=refs['split_files'] if key else refs['files']
            ensure(sha(src)==refs_by_name[objname] and sha(tests)==refs_by_name[key+'workload'])
            core=p.verify_program(src)
            obj=n.emit_program_machine(core)
            so=tmp/(objname+'.so')
            n.compile_program_machine(obj,program=core,output=so,linker='ld')
            core2=p.verify_program(src)
            obj2=n.emit_program_machine(core2)
            so2=tmp/(objname+'2.so')
            n.compile_program_machine(obj2,program=core2,output=so2,linker='ld')
            ensure(core.sha256==core2.sha256 and obj.object_bytes==obj2.object_bytes and so.read_bytes()==so2.read_bytes())
            ensure(sha(obj.object_bytes)==obj.sha256)
            handle=ct.CDLL(str(so))
            images.append(handle)
            run=handle.score
            run.argtypes=[ct.c_uint32]*(5 if key else 4)
            run.restype=ct.c_uint32
            fn[objname]=run
            for case in cases:
                ensure(case['function']=='score' and case['expected']['status']=='returned')
                ensure(run(*case['arguments'])==case['expected']['values'][0])
            receipt[objname]=dict(source=sha(src),workload=sha(tests),cases=len(cases),
               object=obj.sha256,elf=sha(so.read_bytes()),core=core.sha256,
               code_sha=sha(obj.text_bytes),code_size=len(obj.text_bytes),implementation=obj.implementation_sha256)
    ensure(len(receipt)==18)
    obj=tmp/'audit.so'
    subprocess.run(['cc','-O3','-std=c11','-Wall','-Werror','-fPIC','-shared',str(D/'enumerate.c'),'-o',str(obj)],check=True)
    lib=ct.CDLL(str(obj))
    P=ct.c_void_p
    W=ct.POINTER(ct.c_int32)
    R=ct.POINTER(Stats)
    U=ct.c_uint32
    lib.web.argtypes=[P]*4+[U,U,W,R]
    lib.mobile.argtypes=[P,P,U,W,ct.c_int,ct.c_int,R]
    lib.android_part.argtypes=[P,P,U,ct.c_int,W,R]
    return images,fn,lib,receipt

def worker(f,lib,block):
    m=descriptors()
    def coeff(k):return (ct.c_int32*len(m[k]['weights']))(*m[k]['weights'])
    def two(key):return f[key+'base'],f[key+'shared']
    t=Stats()
    if block[0]=='w':
        k=int(block[1])
        tag=m[k]['tag']
        ensure(split.contract(split.PARTS[k])[1]==tag)
        rc=lib.web(*two(''),*two(split.PARTS[k]),k,tag,coeff(k),ct.byref(t))
        count=2**17*64
    elif block[0]=='p':
        right=int(block[1])
        name='xy'[right]
        rc=lib.android_part(*two(name),split.contract(name)[1],right,coeff(6),ct.byref(t))
        count=32*(4*93 if right else 101*101)
    else:
        b,e=map(int,block[1:].split('-'))
        rc=lib.mobile(*two(''),m[6]['tag'],coeff(6),b,e,ct.byref(t))
        count=(e-b)*101*101*4*93
    ensure(rc==0 and t.items==count)
    return t.collect()
def run(deps,path,full):
    if not path.exists():path.mkdir()
    ensure(path.is_dir() and not path.is_symlink())
    os.nice(9)
    with tempfile.TemporaryDirectory(dir=path) as tm:
        os.environ['TMPDIR']=tempfile.tempdir=tm
        images,f,lib,receipts=bind(deps,Path(tm))
        fingerprint=sha(pack([receipts]+[sha((D/k).read_bytes()) for k in ('probe.py','DEPENDENCIES.json','enumerate.c','all.py')]))
        def save(tag,data):
            file=path/(tag+'.json')
            b=pack(data)+b'\n'
            if file.exists():ensure(file.read_bytes()==b)
            else:
                tmp=Path(tm)/(tag+'.json')
                tmp.write_bytes(b)
                os.link(tmp,file)
        save('compiler',dict(profile=fingerprint,receipts=receipts))
        blocks=['p0','p1','w0','m0-1']
        if full:blocks=['p0','p1']+['w'+str(i) for i in range(6)]+[f'm{j}-{j+32}' for j in range(0,1024,32)]
        completed={}
        for block in blocks:
            file=path/(block+'.json')
            if file.exists():
                record=json.loads(file.read_bytes())
                ensure(record['profile']==fingerprint and record['block']==block)
                completed[block]=record['result']
                continue
            start=time.monotonic()
            x=worker(f,lib,block)
            save(block,dict(profile=fingerprint,block=block,result=x))
            print(block,x['items'],round(time.monotonic()-start,4),flush=True)
            completed[block]=x
        save('complete',dict(profile=fingerprint,blocks=completed))
        print('passed',fingerprint,len(completed),flush=True)
if __name__=='__main__':
    deps,out,mode=sys.argv[1:]
    ensure(mode in ('pilot','all'))
    run(Path(deps).resolve(),Path(out).resolve(),mode=='all')
