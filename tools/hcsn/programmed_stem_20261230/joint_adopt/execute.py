"""Recover the fixed basis, directly write a candidate matrix, then use its measured page."""
from pathlib import Path
import ctypes as ct
import importlib.util
import json,os,sys,struct,subprocess
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/'joint_role'),str(E/'action_native')]
from design import *
from stage import B,init,independent,identity,weights,Q,PAGE
sys.path[:0]=[str(D),str(E/'action_native')]
from native import source
from probe import prepare
def load_module():
    spec=importlib.util.spec_from_file_location('bank_export',E/'joint_export/model.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
model=load_module()
FIELD=slice(70328,70816)
INIT=(0,)*8

class Gate:
    def __init__(self,work,build):
        _,n=prepare((work/'deps').resolve())
        from hepta import hia_agent_assembly
        core=hia_agent_assembly.assemble_program((D/'choose.hepta').read_text())
        obj=n.emit_program_machine(core)
        self.info=[core.sha256,sha(obj.object_bytes)]
        assert self.info==['a0d2557ff349813f2ff97089a565a977eb3f0da8da631077c7fc622327b718c2',
                           'ab85af0f721cba0997509298c0c722e74eaf0577797edb8d6a316bc39a7afaf8']
        lib=build/'choose.so'
        n.compile_program_machine(obj,program=core,output=lib,linker='ld')
        self.fn=ct.CDLL(str(lib.resolve())).choose
        self.fn.argtypes=[ct.c_uint64]*7
        self.fn.restype=ct.c_uint64
        assert self.fn(0,1,0,0,0,2,1)==1 and self.fn(0,1,1,0,0,2,1)==2
        assert self.fn(0,1,0,1,0,2,0)==2 and self.fn(5000001,1,0,0,0,0,1)==99
    def choose(self,a,b,fee,lost,cap,x,y):
        assert all(type(z) is int and z>=0 for z in [a,b,fee,lost,cap,x,y])
        out=self.fn(a,b,fee,lost,cap,x,y)
        assert out!=99 and out==(y if b>a+fee and lost<=cap else x)
        return out

def new(path,buf):
    if path.exists():
        assert path.is_file() and not path.is_symlink() and path.read_bytes()==buf
        return
    with path.open('xb') as fp:
        fp.write(buf)
        fp.flush()
        os.fsync(fp.fileno())
    path.chmod(0o444)
def record(path,obj):
    new(path,encoded(obj)+b'\n')

def measure(work,folder,mode):
    mode=tuple(mode)
    assert len(mode)==8 and mode[0] in (0,1) and set(mode)<=set(range(3))
    obj,checks=model.load('ten_linked')
    b=obj[1][34].ravel()
    assert not b[70816:].any()
    control=bytearray(np.packbits(b[FIELD],bitorder='little').tobytes())
    assert len(control)==61 and sha(control)=='d046d387b4754ca79009be45e20ba848813351af5a2b7aff8cb00eaa02583e86'
    struct.pack_into('<I',control,4,1000000 if mode[0] else 16*Q)
    for i,value in enumerate(mode[1:]):
        control[18+7*i]=value
    b[FIELD]=np.unpackbits(np.frombuffer(control,'u1'),bitorder='little')
    physical,scores=model.project(obj,None,34)
    matrix=sha(physical)
    new(folder/(matrix+'.f32'),physical.tobytes())
    f=np.fromfile(folder/(matrix+'.f32'),'<f4').reshape(2560,2560)
    assert np.array_equal(physical.view('u4'),f.view('u4'))
    v=(scores>0).astype('u1').ravel()
    assert np.array_equal(v,b) and abs(scores).min()>.9
    new(folder/(matrix+'.u8'),v.tobytes())
    # The consumer receives the recovered symbols, not the change request.
    v=np.fromfile(folder/(matrix+'.u8'),'u1')
    raw=np.packbits(v[FIELD],bitorder='little').tobytes()
    assert raw==control
    magic,scale,duration,limit=struct.unpack('<4sIHH',raw[:12])
    assert (magic,duration,limit)==(b'JRC1',512,999)
    cfg=dict(scale=scale,duration=duration,limit=limit,heads=[list(k) for k in struct.iter_unpack('<BBbbbbb',raw[12:])])
    assert (int(scale==1000000),*(r[-1] for r in cfg['heads']))==mode
    ref=json.loads((E/'joint_patch/CIRCUIT.json').read_bytes())['linked']['changes']
    pins={INIT:0,(1,)+(0,)*7:1,(1,)*8:2}
    if mode in pins:
        pin=ref[pins[mode]]
        assert (pin['matrix'],pin['page'],pin['view'])==(matrix,sha(v),cfg)
    info=dict(mode=mode,page=sha(v),code=sha(raw),matrix=matrix,image=sha(obj[1]),low=float(abs(scores).min()))
    # Restore older loader's exact context for the only fields consumed by that reader.
    folded=np.fromfile(work/'binding/chain34.u8','u1')
    assert sha(folded)==PAGE
    for start,end in [(35840,44336),(50336,56296)]:
        assert np.array_equal(folded[start:end],v[start:end])
        folded[start:end]=v[start:end]
    head,w=weights(folded.reshape(2560,28))
    packet=dict(control=cfg,page=info['page'],labels=head.ids.tolist(),**{k:a.ravel().tolist() for k,a in w.items()})
    return info,packet,identity(w).hex()
def delta(folder,x,y):
    def fetch(obj,suffix,dt):return np.fromfile(folder/(obj['matrix']+suffix),dt)
    a,b=[fetch(v,'.u8','u1') for v in (x,y)]
    assert sha(a)==x['page'] and sha(b)==y['page']
    flips=np.flatnonzero(a!=b)
    assert not len(flips) or min(flips)>=70328 and max(flips)<70816
    p,q=[fetch(v,'.f32','<u4').reshape(2560,2560) for v in (x,y)]
    assert sha(p)==x['matrix'] and sha(q)==y['matrix']
    diff=p!=q
    touched=diff.any(axis=0)
    # Check forward replacement and reverse patch independently of the logical bit counts.
    save=p[:,touched].copy()
    p[:,touched]=q[:,touched]
    assert sha(p)==y['matrix']
    p[:,touched]=save
    assert sha(p)==x['matrix']
    return dict(bits=flips.tolist(),columns=int(touched.sum()),scalars=int(diff.sum()))

def predict(mode,j,row):
    a,d=[v//16384 for v in row['series']]
    n=1<<j
    primary=64*(n*(2*a+(n-1)*d)//2 if j%2 else a+(n-1)*d)
    e=row['offset'] if j==row['break_role'] else 0
    tap=-primary if row['tap'] and j==row['break_role'] else primary
    routed=primary+e
    other=primary+int(row['paired'])*e
    mismatch=bool(mode[j+1] and (routed!=tap or other!=tap))
    if mismatch:
        if mode[j+1]==1:return (0,2,0,1000000,True)
        routed=other=tap
    loss=abs(routed-other)*1000000//(1000000 if mode[0] else 16*Q)
    return routed,2 if loss else answer(routed),1000000-loss,loss,mismatch

def consume(binary,edition,cases):
    info,packet,manifest=edition
    trace=bytearray()
    out=[]
    for n in range(0,len(cases),512):
        batch=cases[n:n+512]
        queries=[request(k) for k in batch]
        msg=encoded(dict(packet,cases=queries))
        data=json.loads(subprocess.check_output([str(binary.resolve())],input=msg,cwd=binary.parent))
        assert data['calls']==len(data['results'])==len(batch) and data['manifest']==manifest
        assert len(set(data['heads']))==len(set(data['definitions']))==7
        for case,row,(mask,stem,records) in zip(batch,queries,data['results']):
            assert mask==3 and int(stem,16) and len(records)==7
            for j,v in enumerate(records):
                drive,y,confidence,ood,evidence,checkpoint,semantic,op,result,cost,rejected=v
                observed=(drive,y,confidence,ood,rejected)
                expected=predict(info['mode'],j,row)
                if expected!=observed:raise AssertionError((n,j,case,expected,observed))
                assert all(int(k,16) for k in [evidence,checkpoint,semantic,op,result]) and cost>=0
                if case[1]=='clean':assert y==answer(target(j,case[2],case[3]))
                trace.extend([y,int(rejected)])
            out.append(records[case[0]][1])
    assert len(out)==len(cases)
    return out,dict(trace=sha(trace),calls=len(out),roles=7*len(out),selected=sha(bytes(out)))
