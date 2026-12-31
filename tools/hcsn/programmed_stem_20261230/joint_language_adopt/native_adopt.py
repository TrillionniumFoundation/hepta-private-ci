"""HIA v9, integer COL1 adaptation and KN8 conditional audit. No corpus access."""
from hashlib import sha256
from pathlib import Path
import ctypes as ct
import struct
import sys
import numpy as np
D=Path(__file__).resolve().parent
Q=1<<44
ROW=np.dtype([('order','u1'),('history','<u8'),('column','u1'),('value','<u4')])
sha=lambda x:sha256(x).hexdigest()


def checked(rows,targets):
    if not len(rows) or rows.dtype!=ROW:
        raise ValueError('empty image')
    k=rows['order']
    h=rows['history']
    c=rows['column']
    v=rows['value']
    valid=((k[1:]>k[:-1]) | ((k[1:]==k[:-1]) & ((h[1:]>h[:-1]) | ((h[1:]==h[:-1])&(c[1:]>c[:-1])))))
    if k[-1]>8 or not valid.all() or not v.min() or v.max()>targets:
        raise ValueError('noncanonical columns')
    for i in range(9):
        active=k==i
        if i<8 and (h[active]>=(1<<(8*i))).any():
            raise ValueError('overlong history')
        if int(v[active].sum())!=targets-max(0,i-1)*(targets//64):
            raise ValueError('invalid mass')
    return b'COL1'+rows.tobytes()


def unpack(words):
    z=np.frombuffer(words,dtype='<u8').reshape(-1,2)
    z=z[z[:,1]>0]
    out=np.empty(len(z),ROW)
    out['history']=z[:,0]
    out['value']=z[:,1]>>16
    out['order']=(z[:,1]>>8)&15
    out['column']=z[:,1]&255
    return out


def sorted_rows(x):
    return x[np.lexsort((x['column'],x['history'],x['order']))]


def frame(raw,program):
    assert raw[:4]==b'COL1' and (len(raw)-4)%14==0
    n=(len(raw)-4)//14
    if not 0<n<=210000:
        raise ValueError('native capacity')
    data=raw[4:].ljust(2940000,b'\0')
    return program+b'KN81'+data[:980000],data[980000:1960000],data[1960000:]+struct.pack('<Q',n)


class Native:
    def __init__(self,work,out,prog):
        root=D.parent/'action_native'
        assert sha((root/'probe.py').read_bytes())=='368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a'
        assert sha((root/'DEPENDENCIES.json').read_bytes())=='d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad'
        sys.path.insert(0,str(root))
        import probe
        _,native=probe.prepare((work/'deps').resolve())
        from hepta import hia_agent_assembly as assembly
        src=(D/'edit.hepta').read_bytes()
        core=assembly.assemble_program(src.decode())
        names={'observe':3,'reduce':2,'predict':5}
        exports=tuple((k,1<<20) for k in names)
        obj=native.emit_program_machine(core,foreign_buffer_exports=exports)
        target=out/'edit.so'
        native.compile_program_machine(obj,program=core,output=target,linker='ld')
        self.identity=dict(source=sha(src),core=core.sha256,object_bytes=len(obj.object_bytes),
                           object=sha(obj.object_bytes),elf=sha(target.read_bytes()))
        self.program=prog
        self.lib=ct.CDLL(str(target.resolve()))
        for name,count in names.items():
            f=getattr(self.lib,name)
            f.argtypes=[ct.c_void_p,ct.c_size_t]*count
            f.restype=ct.c_uint64

    def call(self,name,size,*args):
        out=ct.create_string_buffer(size)
        pairs=[v for a in args for v in (a,len(a))]
        status=getattr(self.lib,name)(*pairs,out,size)
        if status:
            if status!=1 or any(out.raw):
                raise RuntimeError('unexpected failure or partial output')
            raise ValueError('rejected')
        return out.raw

    def observe(self,stream):
        r=np.frombuffer(stream,'u1').astype('<u8').tobytes()
        table=self.call('observe',1<<20,self.program,r)
        return checked(sorted_rows(unpack(table)),len(stream)-1)

    def combine(self,a,b,targets):
        # No values are added on the host. Chunks never divide a key group.
        rows=[np.frombuffer(z,ROW,offset=4) for z in (a,b)]
        raw=np.concatenate(rows)
        tag=np.empty(len(raw),'<u8')
        tag[:len(rows[0])]=0
        tag[len(rows[0]):]=1<<12
        words=np.empty((len(raw),2),'<u8')
        h=words[:,0]=raw['history']
        words[:,1]=(raw['value'].astype('<u8')<<16)|tag|(raw['order'].astype('<u8')<<8)|raw['column']
        order=np.lexsort((tag,raw['column'],h,raw['order']))
        words=words[order]
        blocks=[]
        i=0
        while i<len(words):
            j=min(i+65536,len(words))
            if j<len(words) and words[j,0]==words[j-1,0] and (words[j,1]&4095)==(words[j-1,1]&4095):
                j-=1
            packet=words[i:j].tobytes()
            blocks.append(unpack(self.call('reduce',len(packet),packet)))
            i=j
        return checked(np.concatenate(blocks),targets)

    def predict(self,head,n,x):
        assert 1<=len(n)<=448 and n[0]==1
        packet=struct.pack('<Q',2)+np.column_stack([n,x]).astype('<u8').tobytes()
        out=self.call('predict',2072*len(n),*head,packet)
        return np.frombuffer(out,'<u8').reshape(-1,259)
