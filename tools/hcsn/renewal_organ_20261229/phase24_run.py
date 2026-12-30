"""Check the complete HIA v9 integer phase trajectory before passing to any task head."""
from pathlib import Path
from hashlib import sha256
from struct import pack,unpack,iter_unpack
from tempfile import TemporaryDirectory
import base64,ctypes as ct,json,sys,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase24_build import ELF,ROOT
from history_phase_bank import bank,plan,rnd,advance,Q,P,A,need,network
RAW='bfd62bc6ad99807ff62d55b9a70c89a301f663dc99a433dd80fdbc190f8d0a54'
SCALED='1bc5d9a5e1271be9c4022aa30d6786832dad4986c7bc941d0ebda29bd78bc879'
def sha(b):return sha256(b).hexdigest()
def weights():
    f=ROOT/'history_phase_bank.json'
    w=json.loads(f.read_bytes())
    need([w[k] for k in ('Q','P','A')]==[Q,P,A] and w['coefficients']==plan()
           and w['bank_inputs']==bank() and w['feedback_per_channel']==[1,-1] and w['bank_denominator']==128)
    a=sum(w['coefficients'],[])+sum(w['bank_inputs'],[])+w['feedback_per_channel']
    need(len(a)==88 and all(type(t)==int for t in a))
    return pack('<88q',*a)
class Phase:
    def __init__(self,path):
        elf=path.read_bytes()
        if path.suffix=='.b64':elf=base64.b64decode(elf,validate=True)
        need(sha(elf)==ELF)
        with TemporaryDirectory() as tmp:
            obj=Path(tmp)/'phase24.so'
            obj.write_bytes(elf)
            self.lib=ct.CDLL(str(obj))
        self.fn=self.lib.phase24
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.weights=weights()
        self.off=self.weights[:-16]+bytes(16)
    def run(self,seq,feedback=True,paint=0):
        need(len(seq)==8 and all(len(row)==2 and all(type(v)==int and -Q<=v<=Q for v in row) for row in seq))
        data=pack('<16q',*(v for row in seq for v in row))
        w=self.weights if feedback else self.off
        dest=bytearray([paint])*6144
        view=(ct.c_ubyte*len(dest)).from_buffer(dest)
        need(self.fn(data,len(data),w,len(w),ct.addressof(view),len(dest))==0)
        return bytes(dest)
def trace(seq,feedback):
    params=plan()
    prev=[(0,P,0,0)]*24
    rows=[]
    for x,y in seq:
        now=[]
        for i,(u,v,b)in enumerate(bank()):
            diff=prev[i][2]-prev[i-1][2] if feedback else 0
            d=rnd(u*x+v*y+b*Q+diff,128)
            pq,m=advance(prev[i][:2],d,params)
            now.append(pq+m)
        rows.extend(now)
        prev=now
    return b''.join(pack('<4q',*v)for v in rows)
def vectors():
    yield [(0,0)]*8
    corner=[(Q,Q),(-Q,Q),(-Q,-Q),(Q,-Q)]
    for a in range(4):
        for b in range(4):yield [corner[(a+j*b)%4]for j in range(8)]
    for mask in range(256):
        yield [(Q if mask>>k&1 else -Q,Q if mask>>(7-k)&1 else -Q)for k in range(8)]
    for e in (-Q,-Q+1,-65,-64,-63,-1,0,1,63,64,65,Q-1,Q):
        yield [(e,-e)]*8
def digits(raw):
    data=raw.read_bytes()
    need(len(data)==3498*16 and sha(data)==RAW and max(data)<=100)
    signed=b''.join(pack('<i',((v-50)*Q+25)//50) for v in data)
    need(sha(signed)==SCALED)
    for i in range(0,len(signed),64):
        yield list(iter_unpack('<ii',signed[i:i+64]))
def check(kernel,rows,special):
    total=ticks=0
    receipt=sha256()
    message=sha256()
    forward=0.
    for seq in rows:
        for enabled in ((True,False) if special else (True,)):
            tic=time.monotonic()
            actual=kernel.run(seq,enabled)
            forward+=time.monotonic()-tic
            expected=trace(seq,enabled)
            need(actual==expected)
            if special:
                need(actual==kernel.run(seq,enabled,85))
                m=network(seq,plan(),True,enabled)
                need([e[2:] for e in iter_unpack('<4q',actual)]==sum(m,[]))
            receipt.update(actual)
            message.update(b''.join(pack('<2i',x,y) for _,_,x,y in iter_unpack('<4q',actual)))
            total+=1
            ticks+=len(actual)//32
    return dict(sequences=total,channels=ticks,integers=4*ticks,trace64=receipt.hexdigest(),
                messages32=message.hexdigest(),forward_seconds=forward)
def run(elf,raw=None):
    start=time.monotonic()
    p=Phase(elf)
    tests=check(p,vectors(),True)
    result=dict(source=sha(Path(__file__).read_bytes()),elf=ELF,assembly=sha((ROOT/'phase24.hepta').read_bytes()),
                weight_sha=sha(p.weights),special=tests,gpu=False)
    if raw:
        result.update(raw=RAW,scaled=SCALED,pendigits=check(p,digits(raw),False))
    result['seconds']=time.monotonic()-start
    return result
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
