"""Two checked HIA v8 operations, built from fixed input-independent manifests."""
import sys, tempfile, os, json, ctypes as ct, hashlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent),str(D.parent/'action_native')]
from stem import recurrent
from probe import prepare,sha,ensure

def pack(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()

def make(name):
    params={'edge':['a','r','u','s','v'],'match':['base','lex','time','penalty']}[name]
    ops=[]
    def op(code,*args,value=None):
        out='w'+str(len(ops))
        typ='bool' if code.startswith(('compare.','bool.')) else 'u32'
        ops.append(dict(op=code,args=list(args),attrs={} if value is None else dict(value=value),
                        out=[dict(name=out,type=typ)]))
        return out
    def c(v):return op('const',value=v)
    if name=='edge':
        ok=op('bool.and',op('compare.eq','a','u'),op('compare.eq','r','s'))
        result=op('select',ok,'v',c(0))
    else:
        # Within the typed profile, lex<=4, time<=1024, penalty<=512.
        total=op('int.add.checked','base',op('int.mul.checked',c(96),'lex'))
        total=op('int.add.checked',total,op('int.shr.checked','time',c(3)))
        result=op('int.sub.checked',total,'penalty')
    args=[dict(name=p,type='u32') for p in params]
    block=dict(id='entry',params=args,ops=ops,term=dict(op='ret',values=[result]))
    fn=dict(name=name,params=args,returns=['u32'],effects=['trap'],entry='entry',blocks=[block])
    return dict(schema='hepta.hia.program.v8',module='relation_'+name,functions=[fn])

# A presentation event followed by a silent reference stream.
def temporal():
    x=np.zeros((2,65,1))
    x[0,0,0]=1.
    f,calls=recurrent(x,'hia',.28)
    g,_=recurrent(x,'f64',.28)
    def read(z,pick):
        delta=z[0]-z[1]
        a=delta@np.asarray(pick)
        assert np.isfinite(a).all() and a.max()>0
        return np.rint(1024*np.clip(a/a.max(),0,1)).astype(int).tolist()
    return dict(both=read(f,[1,.2,2]),theta=read(f,[0,0,1]),fast=read(f,[1,.2,0]),
                max_abs=float(np.max(np.abs(f-g))),calls=calls)

class Native:
    def __init__(self,deps,tmp):
        p,n=prepare(deps)
        self.meta={}
        self.images=[]
        self.calls={'edge':0,'match':0}
        for key in self.calls:
            src=(D/(key+'.json')).read_bytes()
            assert src==pack(make(key))+b'\n'
            core=p.verify_program(src)
            obj=n.emit_program_machine(core)
            so=tmp/(key+'.so')
            n.compile_program_machine(obj,program=core,output=so,linker='ld')
            lib=ct.CDLL(str(so))
            self.images.append(lib)
            fn=getattr(lib,key)
            fn.restype=ct.c_uint32
            fn.argtypes=[ct.c_uint32]*len(make(key)['functions'][0]['params'])
            setattr(self,'_'+key,fn)
            self.meta[key]=dict(src=sha(src),obj=sha(obj.object_bytes),elf=sha(so.read_bytes()))
    def edge(self,a,r,u,s,v):
        assert min(a,r,u,s,v)>0 and max(a,r,u,s,v)<2**32
        w=self._edge(a,r,u,s,v)
        assert w==(v if a==u and r==s else 0)
        self.calls['edge']+=1
        return w
    def match(self,base,lex,d,pen):
        assert 1024<=base<=65535 and 0<=lex<=4 and 0<=d<=1024 and 0<=pen<=512
        w=self._match(base,lex,d,pen)
        assert w==base+96*lex+(d>>3)-pen
        self.calls['match']+=1
        return w

if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    for k in ['edge','match']:
        s=pack(make(k))+b'\n'
        f=D/(k+'.json')
        if f.exists():assert f.read_bytes()==s
        else:
            with f.open('xb') as stream:stream.write(s)
    with tempfile.TemporaryDirectory() as t:
        n=Native(Path(sys.argv[1]).resolve(),Path(t))
        for a in [1,2,7,2**32-1]:
            for r in [1,2,3]:
                for u in [1,2,7,2**32-1]:
                    for s in [1,2,3]:
                        for v in [1,2,2**32-1]:n.edge(a,r,u,s,v)
        for b in [1024,2048,65535]:
            for x in range(5):
                for d in range(1025):
                    for p in [0,1,64,512]:n.match(b,x,d,p)
        print(json.dumps(dict(meta=n.meta,calls=n.calls,temporal=temporal()),sort_keys=True,indent=1))
