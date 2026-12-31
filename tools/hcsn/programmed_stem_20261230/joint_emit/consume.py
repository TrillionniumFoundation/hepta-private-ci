"""Consumer for a finite editable HIA library. No authoring labels or completion text."""
from pathlib import Path
import ctypes as ct,hashlib,json,struct,sys,zlib
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/'joint_books'),str(E/'action_native')]
from control import Bound,check,digest,step
from probe import prepare
F=np.float32
START=4864 # bytes on the QBF1 page, excludes its complete legacy object
MAGIC=b'EPC1'
MAX=4096
FORM=struct.Struct('<4sHHH')
ALLOW=json.loads((D/'ALLOW.json').read_bytes())

class State:
    def __init__(self,c):
        self.c=c
        self.size=0
        self.b=self.a=np.full(8,.5,'f4')

    def push(self,value):
        c=self.c
        ids=np.unpackbits(np.array([value],'u1'),bitorder='little')
        self.b,self.a=step(c.x[ids],c.dt[ids],self.b,self.a)
        self.size+=1

    def suffix(self):
        c=self.c
        z=(self.a-c.eq[0])/(c.eq[1]-c.eq[0])
        v=bytearray(8)
        for j in range(min(8,self.size)):
            bit=z>.5
            v[7-j]=int(np.packbits(bit,bitorder='little')[0])
            z=(z-(1-c.r)*bit.astype('f4'))/c.r
        check(z.dtype==F,'precision')
        return bytes(v)

    def address(self,role):return bytes((role,self.size%5))+self.suffix()

def relabel(c,name):
    raw=name.lower().encode('utf8')
    check(0<len(raw)<=8 and b'\0' not in raw,'alias')
    state=State(c)
    for v in raw:state.push(v)
    return state.suffix()

def unpack(packed):
    raw=packed[START:]
    magic,size,m,n=FORM.unpack_from(raw)
    check(magic==MAGIC and 0<size<=len(raw)-FORM.size and m<=64 and n<=1600,'envelope')
    check(not any(raw[FORM.size+size:]),'padding')
    dec=zlib.decompressobj()
    data=dec.decompress(raw[FORM.size:FORM.size+size],9*m+11*n+1)
    check(len(data)==9*m+11*n and dec.eof and not dec.unconsumed_tail and not dec.unused_data,'data')
    dictionary=dict(struct.iter_unpack('<8sB',data[:9*m]))
    rows=np.frombuffer(data,'u1',offset=9*m).reshape(11,n).T
    index={row[:10].tobytes():i for i,row in enumerate(rows)}
    check(len(dictionary)==m and len(index)==n and set(dictionary.values())==set(rows[:,0].tolist()),'addresses')
    check(rows[:,1].max()<5 and rows[:,10].max()<128,'tokens')
    weight=np.full((128,n),-1,dtype='<i2')
    weight[rows[:,10],np.arange(n)]=127
    return dictionary,index,weight

class Emitter:
    def __init__(self,page34,page37,pins):
        for value,k in [(page34,'34'),(page37,'37')]:
            check(len(value)==71680 and digest(value)==pins[k] and max(value)==1,'page '+k)
        code=np.packbits(np.frombuffer(page34,'u1'),bitorder='little').tobytes()
        self.c=Bound(code[4092:4480],code[-52:])
        self.dictionary,self.index,self.W=unpack(np.packbits(np.frombuffer(page37,'u1'),bitorder='little').tobytes())
        check(digest(self.W.tobytes())==pins['weight'],'weight')

    def role(self,name):
        role=self.dictionary.get(relabel(self.c,name))
        check(role is not None,'unknown')
        return role

    def generate(self,name,raw_shift=False):
        role=self.role(name)
        state=State(self.c)
        out=bytearray()
        gap=1000
        for t in range(256):
            key=(bytes((role,t%5))+bytes(out[-8:]).rjust(8,b'\0') if raw_shift else state.address(role))
            index=self.index.get(key)
            check(index is not None,'history')
            y=self.W[:,index]
            label=int(np.argmax(y))
            margin=int(y[label])-int(np.partition(y,-2)[-2])
            check(margin>0,'tie')
            gap=min(gap,margin)
            if label==0:return bytes(out),gap
            out.append(label)
            if not raw_shift:state.push(label)
        raise ValueError('missing stop')

def native(work,folder,reader):
    # The independent compiler gate only admits six pre-reviewed, pure integer functions.
    _,machine=prepare((work/'deps').resolve())
    from hepta import hia_agent_assembly as asm
    functions={}
    proof={}
    for key,role in sorted(reader.dictionary.items()):
        alias=key.lstrip(b'\0').decode('utf-8')
        data,gap=reader.generate(alias)
        check((data,gap)==reader.generate(alias,True),'shift')
        pin=ALLOW[role]
        check([len(data),digest(data)]==pin[:2],'source')
        if role in functions:continue
        ir=asm.assemble_program(data.decode('ascii'))
        obj=machine.emit_program_machine(ir)
        check([ir.sha256,digest(obj.object_bytes)]==pin[2:],'native')
        path=folder/(str(role)+'.so')
        machine.compile_program_machine(obj,program=ir,output=path,linker='ld')
        func=ct.CDLL(str(path.resolve())).apply
        func.argtypes=[ct.c_uint64,ct.c_uint64]
        func.restype=ct.c_uint64
        functions[role]=func
        proof[role]=dict(bytes=len(data),source=digest(data),ir=ir.sha256,object=digest(obj.object_bytes),gap=gap)
    return functions,proof
